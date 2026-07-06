from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.order import OrderCreate, OrderListResponse, OrderRead
from app.services.order_service import OrderNotFoundError, OrderService

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
async def create_order(payload: OrderCreate, session: AsyncSession = Depends(get_session)) -> OrderRead:
    service = OrderService(session)
    try:
        order = await service.create_order(payload)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    return OrderRead.model_validate(order)


@router.get("/{order_uuid}", response_model=OrderRead)
async def get_order(order_uuid: str, session: AsyncSession = Depends(get_session)) -> OrderRead:
    service = OrderService(session)
    try:
        order = await service.get_order_by_uuid_or_raise(order_uuid)
    except OrderNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return OrderRead.model_validate(order)


@router.get("", response_model=OrderListResponse)
async def list_orders(
    telegram_id: int = Query(..., description="Telegram ID пользователя"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
) -> OrderListResponse:
    service = OrderService(session)
    orders, total = await service.list_user_orders(telegram_id, page, page_size)
    return OrderListResponse(
        items=[OrderRead.model_validate(o) for o in orders],
        total=total,
        page=page,
        page_size=page_size,
    )
