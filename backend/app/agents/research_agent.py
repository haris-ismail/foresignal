"""Research agent node: enriches prospect and company data from signal content."""

import logging
import re
from datetime import datetime, timedelta

from app.agents.state import ForesignalState
from app.integrations.apify_client import get_apify_client, is_configured as apify_is_configured

logger = logging.getLogger(__name__)

# Rate limiting for Apify calls (per hour, in-memory)
_apify_call_count = 0
_apify_window_start = datetime.now()
MAX_APIFY_CALLS_PER_HOUR = 50  # Conservative limit

# Known B2B SaaS companies and categories for enrichment
KNOWN_TECH_CATEGORIES = {
    "crm": ["salesforce", "hubspot", "pipedrive", "zoho", "freshsales", "close"],
    "project_management": ["jira", "asana", "monday", "trello", "clickup", "linear", "notion"],
    "communication": ["slack", "teams", "discord", "zoom", "meet"],
    "analytics": ["mixpanel", "amplitude", "segment", "heap", "posthog", "google analytics"],
    "marketing": ["marketo", "mailchimp", "sendgrid", "klaviyo", "braze", "intercom"],
    "devops": ["datadog", "pagerduty", "grafana", "prometheus", "new relic", "splunk"],
    "cloud": ["aws", "azure", "gcp", "google cloud", "digitalocean", "vercel", "netlify"],
    "security": ["crowdstrike", "okta", "auth0", "snyk", "sonarqube"],
    "data": ["snowflake", "databricks", "bigquery", "redshift", "dbt", "fivetran", "airbyte"],
    "hr": ["workday", "bamboohr", "gusto", "rippling", "deel"],
}

# Industry keywords
INDUSTRY_SIGNALS = {
    "saas": ["saas", "subscription", "mrr", "arr", "churn", "recurring revenue"],
    "fintech": ["fintech", "banking", "payments", "lending", "insurance", "financial"],
    "healthcare": ["healthcare", "health tech", "ehr", "hipaa", "clinical", "patient"],
    "ecommerce": ["ecommerce", "e-commerce", "shopify", "store", "retail", "inventory"],
    "edtech": ["edtech", "learning", "lms", "course", "students", "education"],
    "cybersecurity": ["cybersecurity", "security", "vulnerability", "penetration", "soc"],
    "ai_ml": ["machine learning", "ml", "ai", "deep learning", "llm", "gpt", "model training"],
}

# Company size signals
COMPANY_SIZE_SIGNALS = {
    "startup": ["startup", "early stage", "seed", "pre-seed", "small team", "bootstrapped",
                 "just started", "founding team", "co-founder"],
    "smb": ["small business", "smb", "50 employees", "growing team", "series a", "series b"],
    "mid_market": ["mid-market", "mid market", "500 employees", "series c", "scaling",
                   "enterprise features", "multiple teams"],
    "enterprise": ["enterprise", "fortune 500", "large organization", "10000", "global",
                   "multinational", "publicly traded"],
}


def _extract_tools_mentioned(content: str) -> dict[str, list[str]]:
    """Identify tools/products mentioned in content and categorize them."""
    content_lower = content.lower()
    mentioned = {}
    for category, tools in KNOWN_TECH_CATEGORIES.items():
        found = [tool for tool in tools if tool in content_lower]
        if found:
            mentioned[category] = found
    return mentioned


def _detect_industry(content: str) -> list[str]:
    """Detect likely industries from content."""
    content_lower = content.lower()
    industries = []
    for industry, keywords in INDUSTRY_SIGNALS.items():
        match_count = sum(1 for kw in keywords if kw in content_lower)
        if match_count >= 2:
            industries.append(industry)
        elif match_count == 1:
            # Single keyword match with lower confidence
            industries.append(f"{industry}:low")
    return industries


def _detect_company_size(content: str) -> str | None:
    """Detect likely company size from content signals."""
    content_lower = content.lower()
    scores = {}
    for size, signals in COMPANY_SIZE_SIGNALS.items():
        score = sum(1 for s in signals if s in content_lower)
        if score > 0:
            scores[size] = score
    if scores:
        return max(scores, key=scores.get)
    return None


def _extract_budget_signals(content: str) -> dict | None:
    """Extract any budget or pricing related signals."""
    content_lower = content.lower()
    budget_patterns = [
        r"\$[\d,]+(?:\.\d{2})?(?:\s*(?:per|/)\s*(?:month|year|mo|yr|annually|seat|user))?",
        r"(?:budget|spend|cost|price|pricing)[:\s]+\$?[\d,]+",
        r"(?:free tier|free plan|open source|self-hosted|on-prem)",
    ]

    mentions = []
    for pattern in budget_patterns:
        matches = re.findall(pattern, content_lower)
        mentions.extend(matches)

    if not mentions:
        return None

    return {
        "budget_mentions": mentions,
        "has_pricing_discussion": any(
            term in content_lower
            for term in ["pricing", "cost", "budget", "expensive", "affordable", "cheap"]
        ),
        "prefers_free": any(
            term in content_lower
            for term in ["free tier", "free plan", "open source", "self-hosted"]
        ),
    }


def _extract_team_size(content: str) -> int | None:
    """Try to extract team size from content."""
    patterns = [
        r"(?:team of|(\d+)\s*(?:person|people|dev|developer|engineer|member)s?\s*team)",
        r"(?:(\d+)\s*(?:person|people|dev|developer|engineer|member)s?)",
        r"(?:team\s*(?:of\s*)?(\d+))",
    ]
    for pattern in patterns:
        match = re.search(pattern, content.lower())
        if match:
            for group in match.groups():
                if group and group.isdigit():
                    size = int(group)
                    if 1 <= size <= 10000:
                        return size
    return None


def _can_make_apify_call() -> bool:
    """Check if we're within the hourly rate limit for Apify calls."""
    global _apify_call_count, _apify_window_start
    
    now = datetime.now()
    if now - _apify_window_start > timedelta(hours=1):
        # Reset window
        _apify_call_count = 0
        _apify_window_start = now
    
    return _apify_call_count < MAX_APIFY_CALLS_PER_HOUR


def _record_apify_call():
    """Record an Apify call for rate limiting."""
    global _apify_call_count
    _apify_call_count += 1


async def research_node(state: ForesignalState) -> dict:
    """Research agent: enriches prospect and company data from signal content.

    Extracts company name, role/title, tools mentioned, industry signals,
    and builds structured prospect_data and company_data dictionaries.
    
    For high-intent signals with missing data, triggers Apify enrichment
    if configured and within rate limits.
    """
    try:
        content = state.get("signal_content", "")
        platform = state.get("platform", "")
        platform_metadata = state.get("platform_metadata", {})
        author_handle = state.get("author_handle", "")

        # Use data already extracted by signal_agent if available
        extracted_roles = platform_metadata.get("extracted_roles", [])
        extracted_companies = platform_metadata.get("extracted_companies", [])

        # Enrich with additional research (rule-based)
        tools_mentioned = _extract_tools_mentioned(content)
        detected_industries = _detect_industry(content)
        company_size = _detect_company_size(content)
        budget_signals = _extract_budget_signals(content)
        team_size = _extract_team_size(content)

        # Build prospect data
        prospect_data = {
            "author_handle": author_handle,
            "platform": platform,
            "roles_mentioned": extracted_roles,
            "primary_role": extracted_roles[0] if extracted_roles else None,
            "account_karma": platform_metadata.get("author_karma"),
            "account_age_days": platform_metadata.get("account_age_days"),
            "post_count": platform_metadata.get("post_count"),
            "comment_count": platform_metadata.get("comment_count"),
            "is_verified": platform_metadata.get("is_verified", False),
            "team_size_mentioned": team_size,
        }

        # Build company data
        company_data = {
            "companies_mentioned": extracted_companies,
            "primary_company": extracted_companies[0] if extracted_companies else None,
            "tools_in_use": tools_mentioned,
            "detected_industries": detected_industries,
            "estimated_company_size": company_size,
            "budget_signals": budget_signals,
            "tech_stack_breadth": sum(len(v) for v in tools_mentioned.values()),
            "competitive_landscape": _build_competitive_landscape(tools_mentioned),
        }

        # ── Apify enrichment (optional, high-intent signals only) ─────────────
        # Trigger conditions:
        # 1. Apify is configured
        # 2. Within rate limits
        # 3. Missing company OR role data (signals needing enrichment)
        # Note: We don't have composite_score yet (scoring comes after research)
        # So we enrich signals that look promising based on rule-based extraction
        
        needs_enrichment = (
            apify_is_configured()
            and _can_make_apify_call()
            and (not company_data.get("primary_company") or not prospect_data.get("primary_role"))
            and author_handle  # Need handle for LinkedIn lookup
        )
        
        if needs_enrichment:
            client = get_apify_client()
            apify_errors = []
            
            # Try LinkedIn enrichment for missing role/company
            if not prospect_data.get("primary_role") or not company_data.get("primary_company"):
                try:
                    _record_apify_call()
                    linkedin_data = await client.enrich_linkedin_profile(author_handle)
                    
                    if linkedin_data and linkedin_data.get("items"):
                        profile = linkedin_data["items"][0] if linkedin_data["items"] else {}
                        
                        # Extract job title
                        if profile.get("title") and not prospect_data.get("primary_role"):
                            prospect_data["primary_role"] = profile["title"]
                            prospect_data["apify_enriched_role"] = True
                        
                        # Extract company
                        if profile.get("company") and not company_data.get("primary_company"):
                            company_data["primary_company"] = profile["company"]
                            company_data["apify_enriched_company"] = True
                            
                        # Add raw profile data for later use
                        prospect_data["linkedin_profile"] = {
                            "title": profile.get("title"),
                            "company": profile.get("company"),
                            "location": profile.get("location"),
                        }
                        
                        logger.info(
                            "LinkedIn enrichment successful for %s: role=%s, company=%s",
                            author_handle,
                            profile.get("title"),
                            profile.get("company"),
                        )
                except Exception as e:
                    # Soft fail: log warning but continue
                    logger.warning("LinkedIn enrichment failed for %s: %s", author_handle, str(e))
                    apify_errors.append(f"linkedin_enrichment: {str(e)}")
            
            # Try company site enrichment if we now have a company
            company_domain = None
            if company_data.get("primary_company"):
                # Try to guess domain from company name (simplified)
                company_name = company_data["primary_company"].lower().replace(" ", "")
                company_domain = f"{company_name}.com"  # Simplified assumption
            
            if company_domain and not company_data.get("company_description"):
                try:
                    _record_apify_call()
                    site_data = await client.enrich_company_site(company_domain)
                    
                    if site_data and site_data.get("items"):
                        page = site_data["items"][0] if site_data["items"] else {}
                        
                        if page.get("description"):
                            company_data["company_description"] = page["description"]
                            company_data["apify_enriched_description"] = True
                            
                        if page.get("text"):
                            # Extract tech stack from scraped text
                            tech_from_site = _extract_tools_mentioned(page["text"])
                            if tech_from_site:
                                # Merge with existing tools
                                for category, tools in tech_from_site.items():
                                    if category in company_data["tools_in_use"]:
                                        # Add unique tools
                                        existing = set(company_data["tools_in_use"][category])
                                        new_tools = [t for t in tools if t not in existing]
                                        company_data["tools_in_use"][category].extend(new_tools)
                                    else:
                                        company_data["tools_in_use"][category] = tools
                                
                                company_data["apify_enriched_tech_stack"] = True
                        
                        logger.info(
                            "Company site enrichment successful for %s",
                            company_domain,
                        )
                except Exception as e:
                    # Soft fail: log warning but continue
                    logger.warning("Company site enrichment failed for %s: %s", company_domain, str(e))
                    apify_errors.append(f"company_enrichment: {str(e)}")
            
            # Close Apify client to free connections
            await client.close()
            
            # Add enrichment metadata
            if apify_errors:
                company_data["apify_enrichment_errors"] = apify_errors
        
        return {
            "prospect_data": prospect_data,
            "company_data": company_data,
        }

    except Exception as e:
        logger.exception("Research agent node failed: %s", str(e))
        errors = list(state.get("errors", []))
        errors.append(f"research_node: {str(e)}")
        return {
            "prospect_data": {},
            "company_data": {},
            "errors": errors,
        }


def _build_competitive_landscape(tools_mentioned: dict[str, list[str]]) -> list[dict]:
    """Build a competitive landscape summary from tools mentioned."""
    landscape = []
    for category, tools in tools_mentioned.items():
        if len(tools) > 1:
            landscape.append({
                "category": category,
                "tools": tools,
                "signal": "comparing_options",
            })
        elif len(tools) == 1:
            landscape.append({
                "category": category,
                "tools": tools,
                "signal": "current_user",
            })
    return landscape
