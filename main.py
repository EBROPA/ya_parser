#!/usr/bin/env python3
"""
Яндекс Карты Парсер - CLI инструмент для парсинга организаций

Использование:
    python main.py --query "стоматология" --city "Москва" --output results.xlsx
    python main.py -q "автосервис" -c "Санкт-Петербург" -o auto.csv --max 50
"""

import asyncio
from pathlib import Path
from datetime import datetime

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from src.scraper import YandexMapsScraper
from src.exporter import Exporter

app = typer.Typer(
    name="ya_parser",
    help="Парсер организаций с Яндекс Карт",
    add_completion=False,
)
console = Console()


def generate_filename(query: str, city: str, extension: str = "xlsx") -> str:
    """Генерация имени файла"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_query = "".join(c if c.isalnum() else "_" for c in query)
    safe_city = "".join(c if c.isalnum() else "_" for c in city)
    return f"{safe_query}_{safe_city}_{timestamp}.{extension}"


async def run_parser(
    query: str,
    city: str,
    output: str | None,
    max_items: int,
    details: bool,
    headless: bool,
):
    """Основная логика парсинга"""

    console.print(Panel.fit(
        f"[bold]Яндекс Карты Парсер[/]\n"
        f"Запрос: [cyan]{query}[/]\n"
        f"Город: [cyan]{city}[/]\n"
        f"Макс. результатов: [cyan]{max_items}[/]",
        border_style="blue"
    ))

    async with YandexMapsScraper(headless=headless) as scraper:
        organizations = await scraper.search_with_details(
            query=query,
            city=city,
            max_items=max_items,
            get_details=details,
        )

    if not organizations:
        console.print("[yellow]Организации не найдены[/]")
        raise typer.Exit(1)

    # Показываем превью
    console.print()
    table = Table(title=f"Найдено: {len(organizations)} организаций")
    table.add_column("№", style="dim", width=4)
    table.add_column("Название", style="cyan", max_width=35)
    table.add_column("Адрес", max_width=40)
    table.add_column("Рейтинг", justify="center", width=8)
    table.add_column("Отзывов", justify="center", width=8)

    for i, org in enumerate(organizations[:10], 1):
        rating_str = f"{org.rating:.1f}" if org.rating else "-"
        table.add_row(
            str(i),
            org.name[:35],
            org.address[:40] if org.address else "-",
            rating_str,
            str(org.reviews_count),
        )

    if len(organizations) > 10:
        table.add_row("...", "...", "...", "...", "...")

    console.print(table)
    console.print()

    # Экспорт
    if output:
        output_path = Path(output)
    else:
        output_path = Path(generate_filename(query, city))

    Exporter.auto_export(organizations, output_path)

    console.print(f"\n[bold green]Готово![/] Данные сохранены в: {output_path.absolute()}")


@app.command()
def parse(
    query: str = typer.Option(
        ...,
        "--query", "-q",
        help="Поисковый запрос (ниша), например: стоматология, автосервис, ресторан"
    ),
    city: str = typer.Option(
        ...,
        "--city", "-c",
        help="Город для поиска, например: Москва, Санкт-Петербург"
    ),
    output: str = typer.Option(
        None,
        "--output", "-o",
        help="Путь к файлу результата (.csv, .xlsx, .json). По умолчанию: автогенерация"
    ),
    max_items: int = typer.Option(
        100,
        "--max", "-m",
        help="Максимальное количество организаций для парсинга"
    ),
    details: bool = typer.Option(
        False,
        "--details", "-d",
        help="Получать детальную информацию (телефоны, сайт). Медленнее, но больше данных"
    ),
    headless: bool = typer.Option(
        True,
        "--headless/--no-headless",
        help="Запуск браузера в фоновом режиме"
    ),
):
    """
    Парсинг организаций с Яндекс Карт по запросу и городу.

    Примеры:

        python main.py -q "стоматология" -c "Москва"

        python main.py -q "автосервис" -c "Казань" -o авто.xlsx -m 200

        python main.py -q "кафе" -c "Сочи" --details --no-headless
    """
    try:
        asyncio.run(run_parser(query, city, output, max_items, details, headless))
    except KeyboardInterrupt:
        console.print("\n[yellow]Прервано пользователем[/]")
        raise typer.Exit(130)
    except Exception as e:
        console.print(f"\n[red]Ошибка: {e}[/]")
        raise typer.Exit(1)


@app.command()
def install():
    """Установка браузера Playwright (выполнить один раз)"""
    import subprocess
    console.print("[bold]Установка браузера Chromium для Playwright...[/]")
    result = subprocess.run(
        ["playwright", "install", "chromium"],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        console.print("[green]Браузер успешно установлен![/]")
    else:
        console.print(f"[red]Ошибка установки: {result.stderr}[/]")
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
