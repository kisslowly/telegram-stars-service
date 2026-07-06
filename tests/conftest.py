import asyncio
import sys

import pytest


@pytest.fixture(scope="session")
def event_loop():
    """Создаёт event loop для сессии тестов.
    На Windows задаётся ProactorEventLoopPolicy по умолчанию,
    но pytest-asyncio может ожидать другую политику — задаём явно.
    """
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    yield loop
    loop.close()
