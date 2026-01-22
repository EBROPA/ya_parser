import asyncio
import re
import json
from urllib.parse import quote
from playwright.async_api import async_playwright, Page, Browser
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from .models import Organization

console = Console()


class YandexMapsScraper:
    """Парсер организаций с Яндекс Карт"""

    BASE_URL = "https://yandex.ru/maps"

    def __init__(self, headless: bool = True, slow_mo: int = 100):
        self.headless = headless
        self.slow_mo = slow_mo
        self.browser: Browser | None = None
        self.page: Page | None = None

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def start(self):
        """Запуск браузера"""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=self.headless,
            slow_mo=self.slow_mo,
        )
        self.context = await self.browser.new_context(
            viewport={"width": 1920, "height": 1080},
            locale="ru-RU",
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        self.page = await self.context.new_page()

    async def close(self):
        """Закрытие браузера"""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()

    async def search(self, query: str, city: str, max_items: int = 100) -> list[Organization]:
        """
        Поиск организаций по запросу и городу

        Args:
            query: Поисковый запрос (например, "стоматология")
            city: Город (например, "Москва")
            max_items: Максимальное количество результатов

        Returns:
            Список организаций
        """
        search_query = f"{query} {city}"
        url = f"{self.BASE_URL}/?text={quote(search_query)}"

        console.print(f"[bold blue]Поиск:[/] {search_query}")
        console.print(f"[dim]URL: {url}[/]")

        await self.page.goto(url, wait_until="networkidle")
        await asyncio.sleep(2)

        # Ждём появления результатов
        try:
            await self.page.wait_for_selector(
                "div.search-business-snippet-view",
                timeout=15000
            )
        except Exception:
            console.print("[yellow]Результаты не найдены или изменилась структура страницы[/]")
            return []

        organizations = []
        processed_urls = set()

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task(f"Собираю данные (0/{max_items})...", total=None)

            while len(organizations) < max_items:
                # Получаем все карточки на странице
                cards = await self.page.query_selector_all("div.search-business-snippet-view")

                if not cards:
                    break

                new_found = False
                for card in cards:
                    if len(organizations) >= max_items:
                        break

                    try:
                        # Получаем URL организации
                        link = await card.query_selector("a.search-business-snippet-view__link")
                        href = await link.get_attribute("href") if link else None

                        if href and href not in processed_urls:
                            processed_urls.add(href)
                            new_found = True

                            # Парсим карточку
                            org = await self._parse_card(card, city, href)
                            if org:
                                organizations.append(org)
                                progress.update(
                                    task,
                                    description=f"Собираю данные ({len(organizations)}/{max_items})..."
                                )
                    except Exception as e:
                        console.print(f"[red]Ошибка парсинга карточки: {e}[/]")
                        continue

                # Скроллим для подгрузки новых результатов
                if new_found and len(organizations) < max_items:
                    await self._scroll_results()
                    await asyncio.sleep(1)
                else:
                    # Если новых не найдено, пробуем ещё раз скроллить
                    await self._scroll_results()
                    await asyncio.sleep(2)

                    # Проверяем, появились ли новые карточки
                    new_cards = await self.page.query_selector_all("div.search-business-snippet-view")
                    if len(new_cards) <= len(processed_urls):
                        break

        console.print(f"[bold green]Найдено организаций: {len(organizations)}[/]")
        return organizations

    async def _scroll_results(self):
        """Скроллинг списка результатов для подгрузки"""
        scroll_container = await self.page.query_selector("div.scroll__container")
        if scroll_container:
            await scroll_container.evaluate("el => el.scrollBy(0, 1000)")
        else:
            await self.page.mouse.wheel(0, 1000)

    async def _parse_card(self, card, city: str, href: str) -> Organization | None:
        """Парсинг карточки организации из списка"""
        try:
            # Название
            name_el = await card.query_selector("div.search-business-snippet-view__title")
            name = await name_el.inner_text() if name_el else "Без названия"
            name = name.strip()

            # Адрес
            address_el = await card.query_selector("div.search-business-snippet-view__address")
            address = await address_el.inner_text() if address_el else ""
            address = address.strip()

            # Рейтинг
            rating = None
            rating_el = await card.query_selector("div.business-rating-badge-view__rating-text")
            if rating_el:
                rating_text = await rating_el.inner_text()
                try:
                    rating = float(rating_text.replace(",", "."))
                except ValueError:
                    pass

            # Количество отзывов
            reviews_count = 0
            reviews_el = await card.query_selector("div.business-rating-badge-view__rating-count")
            if reviews_el:
                reviews_text = await reviews_el.inner_text()
                # Извлекаем число из текста типа "(123)"
                numbers = re.findall(r"\d+", reviews_text)
                if numbers:
                    reviews_count = int(numbers[0])

            # Категории
            categories = []
            category_el = await card.query_selector("div.search-business-snippet-view__categories")
            if category_el:
                cat_text = await category_el.inner_text()
                categories = [c.strip() for c in cat_text.split("·") if c.strip()]

            # Телефон (если виден в списке)
            phones = []

            # Часы работы (если видны в списке)
            working_hours = {}
            hours_el = await card.query_selector("div.search-business-snippet-view__open-hours")
            if hours_el:
                hours_text = await hours_el.inner_text()
                working_hours["info"] = hours_text.strip()

            # Формируем URL
            full_url = f"https://yandex.ru{href}" if href.startswith("/") else href

            return Organization(
                name=name,
                address=address,
                city=city,
                phones=phones,
                rating=rating,
                reviews_count=reviews_count,
                categories=categories,
                working_hours=working_hours,
                yandex_url=full_url,
            )

        except Exception as e:
            console.print(f"[red]Ошибка при парсинге: {e}[/]")
            return None

    async def get_details(self, org: Organization) -> Organization:
        """
        Получение детальной информации об организации
        (открывает страницу организации)
        """
        if not org.yandex_url:
            return org

        try:
            await self.page.goto(org.yandex_url, wait_until="networkidle")
            await asyncio.sleep(1)

            # Телефоны
            phone_elements = await self.page.query_selector_all("a.business-contacts-view__phone-number")
            for phone_el in phone_elements:
                phone = await phone_el.inner_text()
                if phone and phone not in org.phones:
                    org.phones.append(phone.strip())

            # Сайт
            website_el = await self.page.query_selector("a.business-urls-view__link")
            if website_el:
                org.website = await website_el.get_attribute("href")

            # Координаты из URL
            current_url = self.page.url
            coords_match = re.search(r"ll=(-?\d+\.?\d*),(-?\d+\.?\d*)", current_url)
            if coords_match:
                org.longitude = float(coords_match.group(1))
                org.latitude = float(coords_match.group(2))

            # Часы работы (детальные)
            hours_items = await self.page.query_selector_all("div.business-working-status-view__interval")
            for item in hours_items:
                text = await item.inner_text()
                parts = text.split("\n")
                if len(parts) >= 2:
                    day = parts[0].strip()
                    hours = parts[1].strip()
                    org.working_hours[day] = hours

        except Exception as e:
            console.print(f"[yellow]Не удалось получить детали для {org.name}: {e}[/]")

        return org

    async def search_with_details(
        self,
        query: str,
        city: str,
        max_items: int = 100,
        get_details: bool = False
    ) -> list[Organization]:
        """
        Поиск с опциональным получением детальной информации
        """
        orgs = await self.search(query, city, max_items)

        if get_details and orgs:
            console.print("[bold blue]Получаю детальную информацию...[/]")
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task("Обрабатываю...", total=len(orgs))

                for i, org in enumerate(orgs):
                    orgs[i] = await self.get_details(org)
                    progress.update(task, advance=1, description=f"Обрабатываю {i+1}/{len(orgs)}...")
                    await asyncio.sleep(0.5)  # Задержка между запросами

        return orgs
