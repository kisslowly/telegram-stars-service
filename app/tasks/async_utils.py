import asyncio
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T")


def run_async(coro_func: Callable[..., Awaitable[T]], *args, **kwargs) -> T:
    """
    Выполняет асинхронную корутину внутри синхронного Celery-воркера.
    Каждый вызов создаёт собственный event loop, чтобы избежать
    конфликтов между задачами, выполняемыми в разных worker-процессах.
    """
    return asyncio.run(coro_func(*args, **kwargs))
