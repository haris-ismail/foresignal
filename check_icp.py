import asyncio
import sys
sys.path.insert(0, '/app')

from app.db.session import async_session_factory
from sqlalchemy import text

async def check():
    async with async_session_factory() as db:
        result = await db.execute(text("SELECT icp_config FROM organizations WHERE slug = 'acme-saas'"))
        row = result.fetchone()
        if row:
            print("ICP Config:")
            print(row[0])
            if 'subreddits' in str(row[0]):
                print("\n✅ subreddits field found!")
            else:
                print("\n❌ subreddits field NOT found")
        else:
            print("No org found")

asyncio.run(check())
