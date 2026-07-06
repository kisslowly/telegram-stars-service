#!/usr/bin/env bash
set -e

echo "Ожидание готовности PostgreSQL..."
until python -c "
import asyncio, asyncpg, os, sys
async def check():
    try:
        conn = await asyncpg.connect(
            host=os.environ.get('POSTGRES_HOST', 'postgres'),
            port=int(os.environ.get('POSTGRES_PORT', 5432)),
            user=os.environ.get('POSTGRES_USER', 'stars_user'),
            password=os.environ.get('POSTGRES_PASSWORD', 'stars_password'),
            database=os.environ.get('POSTGRES_DB', 'stars_db'),
        )
        await conn.close()
    except Exception:
        sys.exit(1)
asyncio.run(check())
"; do
  sleep 1
done

echo "Применение миграций Alembic..."
alembic upgrade head

echo "Запуск: $@"
exec "$@"
