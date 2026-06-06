import asyncio
import sys
sys.path.insert(0, '/app')

from app.db.session import async_session_factory
from sqlalchemy import text

async def update():
    async with async_session_factory() as db:
        await db.execute(text('''UPDATE organizations SET icp_config = jsonb_set(icp_config, '{subreddits}', '[" SaaS\,