import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator
from pydantic.config import ConfigDict

from app.models.order import OrderStatus

MIN_STARS = 50
MAX_STARS = 1_000_000


class OrderCreate(BaseModel):
    """
    Создание заказа.
    Параметры `stars_amount` строго валидируется: целое, >= MIN_STARS, <= MAX_STARS.
    `extra = "forbid"` — защита от Mass Assignment: клиент не может передать
    скрытые поля (например, status, price, user_id).
    """
    model_config = ConfigDict(extra="forbid")

    telegram_id: int = Field(..., description="Telegram ID пользователя, инициировавшего заказ")
    stars_amount: int = Field(..., ge=MIN_STARS, le=MAX_STARS, description="Количество Stars к покупке")

    @field_validator("stars_amount")
    @classmethod
    def validate_stars_amount(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("Количество Stars должно быть положительным")
        return v


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    uuid: uuid.UUID
    stars_amount: int
    price: Decimal  # Decimal вместо float — защита от потери точности
    currency: str
    status: OrderStatus
    created_at: datetime
    updated_at: datetime


class OrderListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[OrderRead]
    total: int
    page: int
    page_size: int
