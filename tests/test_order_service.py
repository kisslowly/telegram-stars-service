import pytest
from pydantic import ValidationError

from app.schemas.order import MAX_STARS, MIN_STARS, OrderCreate
from app.services.order_service import OrderService


def test_calculate_price_is_linear():
    from decimal import Decimal
    assert OrderService.calculate_price(100) == Decimal("100.00")
    assert OrderService.calculate_price(2500) == Decimal("2500.00")


def test_order_create_rejects_amount_below_minimum():
    with pytest.raises(ValidationError):
        OrderCreate(telegram_id=1, stars_amount=MIN_STARS - 1)


def test_order_create_rejects_amount_above_maximum():
    with pytest.raises(ValidationError):
        OrderCreate(telegram_id=1, stars_amount=MAX_STARS + 1)


def test_order_create_accepts_valid_amount():
    order = OrderCreate(telegram_id=123456, stars_amount=500)
    assert order.stars_amount == 500


def test_invoice_payload_is_unique_per_call():
    p1 = OrderService._generate_invoice_payload()
    p2 = OrderService._generate_invoice_payload()
    assert p1 != p2
    assert p1.startswith("stars_")
