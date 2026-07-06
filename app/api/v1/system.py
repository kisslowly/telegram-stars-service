from fastapi import APIRouter, Response, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Depends

from app.api.deps import get_session
from app.core.redis import get_redis

router = APIRouter(prefix="/health", tags=["system"])


@router.get("/live", status_code=status.HTTP_200_OK)
async def live_probe():
    """
    Liveness probe — проверяет, что процесс FastAPI жив.
    Kubernetes/Docker будут перезапускать контейнер при провале.
    """
    return {"status": "alive"}


@router.get("/ready")
async def ready_probe(response: Response):
    """
    Readiness probe — проверяет доступность внешних зависимостей
    (PostgreSQL, Redis). Kubernetes отключает трафик при провале.

    ВАЖНО: Redis-клиент НЕ вызывается с .aclose(), так как он использует
    общий connection pool — закрытие убьёт пул для всего приложения.
    """
    postgres_ok = False
    redis_ok = False

    # Проверяем PostgreSQL
    try:
        async with get_session() as session:
            await session.execute(text("SELECT 1"))
        postgres_ok = True
    except Exception:  # noqa: BLE001
        pass

    # Проверяем Redis (без закрытия клиента — см. app/core/redis.py)
    try:
        client = get_redis()
        await client.ping()
        # НЕ вызываем client.aclose() — он использует общий connection pool!
        redis_ok = True
    except Exception:  # noqa: BLE001
        pass

    if postgres_ok and redis_ok:
        return {
            "status": "ready",
            "checks": {"postgres": "up", "redis": "up"},
        }

    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "unhealthy",
        "checks": {
            "postgres": "up" if postgres_ok else "down",
            "redis": "up" if redis_ok else "down",
        },
    }
