UPDATE organizations 
SET icp_config = icp_config || '{"subreddits": ["SaaS", "sales", "startups", "CRM", "salesforce", "HubSpot"], "keywords": ["looking for", "evaluating", "need help with", "recommendation", "CRM", "sales tool"]}'::jsonb
WHERE slug = 'acme-saas';

SELECT icp_config FROM organizations WHERE slug = 'acme-saas';
