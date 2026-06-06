#!/usr/bin/env sh
set -eu

python - <<'PY'
import asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from app.core.config import settings


async def wait_for_database() -> None:
    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    last_error = None
    for attempt in range(1, 31):
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            await engine.dispose()
            print("Database is ready.")
            return
        except Exception as exc:
            last_error = exc
            print(f"Waiting for database ({attempt}/30): {exc}")
            await asyncio.sleep(2)
    await engine.dispose()
    raise SystemExit(f"Database was not ready after 60s: {last_error}")


asyncio.run(wait_for_database())
PY

if [ "${SKIP_MIGRATIONS:-false}" != "true" ]; then
  alembic upgrade head

  if [ "${SEED_DEMO_DATA:-false}" = "true" ]; then
    python scripts/seed_demo_data.py
  fi
fi

exec "$@"
