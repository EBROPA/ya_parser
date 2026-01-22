from pydantic import BaseModel, Field
from typing import Optional


class Organization(BaseModel):
    """Модель организации из Яндекс Карт"""

    name: str = Field(description="Название организации")
    address: str = Field(default="", description="Полный адрес")
    city: str = Field(default="", description="Город")

    phones: list[str] = Field(default_factory=list, description="Список телефонов")
    website: Optional[str] = Field(default=None, description="Сайт")

    rating: Optional[float] = Field(default=None, description="Рейтинг (1-5)")
    reviews_count: int = Field(default=0, description="Количество отзывов")

    working_hours: dict[str, str] = Field(default_factory=dict, description="Часы работы")
    categories: list[str] = Field(default_factory=list, description="Категории")

    latitude: Optional[float] = Field(default=None, description="Широта")
    longitude: Optional[float] = Field(default=None, description="Долгота")

    yandex_url: Optional[str] = Field(default=None, description="Ссылка на Яндекс Картах")

    def to_flat_dict(self) -> dict:
        """Преобразование в плоский словарь для экспорта"""
        return {
            "Название": self.name,
            "Адрес": self.address,
            "Город": self.city,
            "Телефоны": "; ".join(self.phones),
            "Сайт": self.website or "",
            "Рейтинг": self.rating or "",
            "Отзывов": self.reviews_count,
            "Часы работы": "; ".join(f"{k}: {v}" for k, v in self.working_hours.items()),
            "Категории": "; ".join(self.categories),
            "Широта": self.latitude or "",
            "Долгота": self.longitude or "",
            "Ссылка": self.yandex_url or "",
        }
