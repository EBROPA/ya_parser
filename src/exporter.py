import json
from pathlib import Path
import pandas as pd
from rich.console import Console

from .models import Organization

console = Console()


class Exporter:
    """Экспорт данных в различные форматы"""

    @staticmethod
    def to_csv(organizations: list[Organization], filepath: str | Path) -> Path:
        """Экспорт в CSV"""
        filepath = Path(filepath)
        data = [org.to_flat_dict() for org in organizations]
        df = pd.DataFrame(data)
        df.to_csv(filepath, index=False, encoding="utf-8-sig")
        console.print(f"[green]Сохранено в CSV:[/] {filepath}")
        return filepath

    @staticmethod
    def to_excel(organizations: list[Organization], filepath: str | Path) -> Path:
        """Экспорт в Excel с форматированием"""
        filepath = Path(filepath)
        data = [org.to_flat_dict() for org in organizations]
        df = pd.DataFrame(data)

        with pd.ExcelWriter(filepath, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Организации")

            # Форматирование
            worksheet = writer.sheets["Организации"]

            # Ширина колонок
            column_widths = {
                "A": 40,  # Название
                "B": 50,  # Адрес
                "C": 15,  # Город
                "D": 25,  # Телефоны
                "E": 30,  # Сайт
                "F": 10,  # Рейтинг
                "G": 10,  # Отзывов
                "H": 40,  # Часы работы
                "I": 30,  # Категории
                "J": 12,  # Широта
                "K": 12,  # Долгота
                "L": 50,  # Ссылка
            }

            for col, width in column_widths.items():
                worksheet.column_dimensions[col].width = width

        console.print(f"[green]Сохранено в Excel:[/] {filepath}")
        return filepath

    @staticmethod
    def to_json(organizations: list[Organization], filepath: str | Path) -> Path:
        """Экспорт в JSON"""
        filepath = Path(filepath)
        data = [org.model_dump() for org in organizations]

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        console.print(f"[green]Сохранено в JSON:[/] {filepath}")
        return filepath

    @staticmethod
    def auto_export(
        organizations: list[Organization],
        filepath: str | Path
    ) -> Path:
        """Автоматический выбор формата по расширению файла"""
        filepath = Path(filepath)
        suffix = filepath.suffix.lower()

        if suffix == ".csv":
            return Exporter.to_csv(organizations, filepath)
        elif suffix in (".xlsx", ".xls"):
            return Exporter.to_excel(organizations, filepath)
        elif suffix == ".json":
            return Exporter.to_json(organizations, filepath)
        else:
            # По умолчанию CSV
            filepath = filepath.with_suffix(".csv")
            return Exporter.to_csv(organizations, filepath)
