"""
Redis-клиент и утилита распределённых блокировок для идемпотентности.

ВАЖНО: все функции используют единый глобальный connection pool (`_pool`).
Клиенты, созданные через `get_redis()`, НЕ ДОЛЖНЫ вызывать `.aclose()`,
иначе будет закрыт весь пул и последующие операции с Redis упадут.
Соединения возвращаются в пул автоматически при сборке мусора.
"""
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import redis.asyncio as redis

from app.core.config import settings

_pool = redis.ConnectionPool.from_url(settings.REDIS_URL, decode_responses=True, max_connections=50)


def get_redis() -> redis.Redis:
    """Создаёт Redis-клиент из общего connection pool. Не закрывайте этот клиент!"""
    return redis.Redis(connection_pool=_pool)


class LockAcquisitionError(Exception):
    """Не удалось получить распределённую блокировку."""


@asynccontextmanager
async def distributed_lock(
    key: str,
    ttl_seconds: int = settings.IDEMPOTENCY_LOCK_TTL_SECONDS,
) -> AsyncGenerator[None, None]:
    """
    Распределённая блокировка на основе Redis SET NX PX + Lua-скрипт для
    безопасного снятия (снимает только владелец токена).
    Используется для идемпотентности финансовых операций
    (создание заказа, обработка webhook, начисление Stars).
    """
    client = get_redis()
    token = str(uuid.uuid4())
    lock_key = f"lock:{key}"

    acquired = await client.set(lock_key, token, nx=True, px=ttl_seconds * 1000)
    if not acquired:
        raise LockAcquisitionError(f"Не удалось получить блокировку для ключа: {key}")

    release_script = """
    if redis.call("get", KEYS[1]) == ARGV[1] then
        return redis.call("del", KEYS[1])
    else
        return 0
    end
    """
    try:
        yield
    finally:
        # Не закрываем клиент — он использует общий пул.
        # Закрытие (client.aclose()) приведёт к закрытию ВСЕГО пула.
        await client.eval(release_script, 1, lock_key, token)


async def is_duplicate_webhook(update_id: str, ttl_seconds: int = 3600) -> bool:
    """
    Дедупликация webhook-обновлений Telegram: если update_id уже встречался,
    возвращает True и обработчик должен пропустить повторную обработку.
    """
    client = get_redis()
    key = f"webhook:seen:{update_id}"
    was_set = await client.set(key, "1", nx=True, ex=ttl_seconds)
    return not was_set
