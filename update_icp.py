import asyncio
import sys
sys.path.insert(0, '/app')

from app.db.session import async_session_factory
from sqlalchemy import text

async def update():
    async with async_session_factory() as db:
        # Update subreddits
        result = await db.execute(text("""
            UPDATE organizations 
            SET icp_config = jsonb_set(
                icp_config, 
                '{subreddits}', 
                '["SaaS", "sales", "startups", "CRM", "salesforce", "HubSpot"]'::jsonb
            )
            WHERE slug = 'acme-saas'
        """))
        
        # Update keywords
        result2 = await db.execute(text("""
            UPDATE organizations 
            SET icp_config = jsonb_set(
                icp_config, 
                '{keywords}', 
                '["looking for", "evaluating", "need help with", "recommendation", "CRM", "sales tool"]'::jsonb
            )
            WHERE slug = 'acme-saas'
        """))
        
        await db.commit()
        
        # Verify
        result3 = await db.execute(text("SELECT icp_config FROM organizations WHERE slug = 'acme-saas'"))
        row = result3.fetchone()
        if row:
            print("Updated ICP Config:")
            print(row[0])
            if 'subreddits' in str(row[0]) and 'keywords' in str(row[0]):
                print("\n✅ Both subreddits and keywords fields added!")
            else:
                print("\n❌ Missing fields")
        else:
            print("No org found")

asyncio.run(update())
