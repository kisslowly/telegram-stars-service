from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.core.security import create_access_token, create_refresh_token, decode_token, verify_password
from app.repositories.user_repository import UserRepository  # noqa: F401 (reserved for future use)
from app.schemas.admin import AdminLoginRequest, TokenPair
from sqlalchemy import select

from app.models.admin import Admin

router = APIRouter(prefix="/admin", tags=["auth"])


@router.post("/login", response_model=TokenPair)
async def admin_login(payload: AdminLoginRequest, session: AsyncSession = Depends(get_session)) -> TokenPair:
    result = await session.execute(select(Admin).where(Admin.telegram_id == payload.telegram_id))
    admin = result.scalar_one_or_none()

    if not admin or not admin.password_hash or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверные учётные данные")

    claims = {"role": admin.role.value}
    return TokenPair(
        access_token=create_access_token(str(admin.id), extra_claims=claims),
        refresh_token=create_refresh_token(str(admin.id)),
    )


@router.post("/refresh", response_model=TokenPair)
async def refresh_token(refresh_token: str) -> TokenPair:
    payload = decode_token(refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный тип токена")

    return TokenPair(
        access_token=create_access_token(payload["sub"]),
        refresh_token=create_refresh_token(payload["sub"]),
    )
