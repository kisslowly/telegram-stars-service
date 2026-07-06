from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.core.security import get_current_admin, require_role
from app.models.admin import AdminRole
from app.models.order import OrderStatus
from app.repositories.order_repository import OrderRepository
from app.schemas.admin import RetryRequest, StatisticsResponse
from app.schemas.order import OrderListResponse, OrderRead
from app.services.order_service import OrderNotFoundError, OrderService
from app.services.payment_service import PaymentService
from app.tasks.retry_tasks import task_retry_order

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(get_current_admin)])


@router.get("/orders", response_model=OrderListResponse)
async def admin_list_orders(
    status_filter: OrderStatus | None = Query(default=None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
) -> OrderListResponse:
    repo = OrderRepository(session)
    orders, total = await repo.list_admin(status_filter, page, page_size)
    return OrderListResponse(
        items=[OrderRead.model_validate(o) for o in orders], total=total, page=page, page_size=page_size
    )


@router.get("/payments")
async def admin_list_payments(session: AsyncSession = Depends(get_session)) -> dict:
    # Заказы со статусом PAID/COMPLETED уже несут данные платежа через relationship;
    # для отдельного полнотекстового реестра платежей стоит завести пагинированный
    # запрос к таблице payments напрямую по аналогии с OrderRepository.list_admin.
    repo = OrderRepository(session)
    orders, total = await repo.list_admin(OrderStatus.PAID, page=1, page_size=50)
    return {"items": [OrderRead.model_validate(o).model_dump(mode="json") for o in orders], "total": total}


@router.get("/users")
async def admin_list_users(session: AsyncSession = Depends(get_session)) -> dict:
    from sqlalchemy import select

    from app.models.user import User

    result = await session.execute(select(User).order_by(User.created_at.desc()).limit(100))
    users = result.scalars().all()
    return {
        "items": [
            {
                "id": u.id,
                "telegram_id": u.telegram_id,
                "username": u.username,
                "is_blocked": u.is_blocked,
                "created_at": u.created_at.isoformat(),
            }
            for u in users
        ]
    }


@router.post("/refund", dependencies=[Depends(require_role(AdminRole.SUPERADMIN, AdminRole.FINANCE))])
async def admin_refund(
    order_uuid: str,
    session: AsyncSession = Depends(get_session),
) -> dict:
    order_service = OrderService(session)
    try:
        order = await order_service.get_order_by_uuid_or_raise(order_uuid)
    except OrderNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    payment_service = PaymentService(session)
    await payment_service.refund(order.id, order.user.telegram_id)
    return {"ok": True, "order_uuid": order_uuid}


@router.post("/retry", dependencies=[Depends(require_role(AdminRole.SUPERADMIN, AdminRole.FINANCE))])
async def admin_retry(payload: RetryRequest, session: AsyncSession = Depends(get_session)) -> dict:
    order_service = OrderService(session)
    try:
        order = await order_service.get_order_by_uuid_or_raise(payload.order_uuid)
    except OrderNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    task_retry_order.delay(order.id)
    return {"ok": True, "order_id": order.id}


@router.get("/statistics", response_model=StatisticsResponse)
async def admin_statistics(session: AsyncSession = Depends(get_session)) -> StatisticsResponse:
    repo = OrderRepository(session)
    stats = await repo.get_statistics()
    return StatisticsResponse(**stats)
