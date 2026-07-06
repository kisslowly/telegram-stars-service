from decimal import Decimal

from pydantic import BaseModel
from pydantic.config import ConfigDict


class AdminLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    telegram_id: int
    password: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RetryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_uuid: str


class StatisticsResponse(BaseModel):
    total_orders: int
    completed_orders: int
    failed_orders: int
    total_stars_sold: int
    total_revenue: Decimal  # Decimal вместо float — защита от потери точности
    currency: str = "XTR"
