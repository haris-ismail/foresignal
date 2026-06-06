"""QA health checks for Foresignal credentials and external integrations.

The script is intentionally non-destructive. Online checks only read account
metadata or perform tiny health calls. Secret values are never printed.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Awaitable, Callable
from urllib.parse import urlparse, urlsplit, urlunsplit

import httpx

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.config import settings  # noqa: E402


Status = str


@dataclass
class CheckResult:
    name: str
    status: Status
    detail: str


def _is_missing(value: str | None) -> bool:
    return value is None or value.strip() == ""


def _looks_placeholder(value: str | None) -> bool:
    if _is_missing(value):
        return True
    normalized = value.lower().strip()
    placeholder_markers = (
        "your-",
        "change-this",
        "change-me",
        "xxxx",
        "xxxxxxxx",
        "<",
        ">",
    )
    return any(marker in normalized for marker in placeholder_markers)


def _env_check(name: str, fields: list[str], required: bool = True) -> CheckResult:
    missing = []
    placeholders = []

    for field in fields:
        value = getattr(settings, field, "")
        if _is_missing(str(value)):
            missing.append(field)
        elif _looks_placeholder(str(value)):
            placeholders.append(field)

    if missing and required:
        return CheckResult(name, "FAIL", f"Missing required env vars: {', '.join(missing)}")
    if missing:
        return CheckResult(name, "SKIP", f"Optional env vars not set: {', '.join(missing)}")
    if placeholders:
        return CheckResult(
            name,
            "WARN",
            f"Env vars look like placeholders or masked values: {', '.join(placeholders)}",
        )
    return CheckResult(name, "PASS", "Environment variables are present")


def _skip_offline(name: str) -> CheckResult:
    return CheckResult(name, "SKIP", "Run with --online to perform live credential check")


def _docker_host_port(env_name: str, default: int) -> int:
    try:
        return int(os.getenv(env_name, str(default)))
    except ValueError:
        return default


def _service_url_fallback(
    url: str,
    *,
    service_host: str,
    host_port_env: str,
    default_host_port: int,
) -> str | None:
    """Return a host-runnable URL for Docker Compose service hostnames.

    The application uses service names such as `postgres` and `redis` inside
    Docker. When this QA script is run from the developer's terminal, those
    names do not resolve, so we fall back to the compose host ports.
    """
    parsed = urlsplit(url)
    if parsed.hostname != service_host:
        return None

    host_port = _docker_host_port(host_port_env, default_host_port)
    userinfo = ""
    if parsed.username:
        userinfo = parsed.username
        if parsed.password:
            userinfo += f":{parsed.password}"
        userinfo += "@"
    netloc = f"{userinfo}127.0.0.1:{host_port}"
    return urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))


async def _http_check(
    name: str,
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    json_body: dict | None = None,
    timeout: float,
    ok_codes: set[int] | None = None,
    auth_success_codes: set[int] | None = None,
) -> CheckResult:
    ok_codes = ok_codes or {200}
    auth_success_codes = auth_success_codes or set()

    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            response = await client.request(method, url, headers=headers, json=json_body)
    except Exception as exc:
        return CheckResult(name, "FAIL", f"Request failed: {type(exc).__name__}: {exc}")

    if response.status_code in ok_codes:
        return CheckResult(name, "PASS", f"Credential accepted ({response.status_code})")
    if response.status_code in auth_success_codes:
        return CheckResult(
            name,
            "WARN",
            f"Authentication likely succeeded, but endpoint returned {response.status_code}",
        )
    if response.status_code in {401, 403, 498}:
        return CheckResult(name, "FAIL", f"Credential rejected ({response.status_code})")
    return CheckResult(name, "WARN", f"Unexpected response status {response.status_code}")


async def check_database(timeout: float, online: bool) -> CheckResult:
    env_result = _env_check("PostgreSQL config", ["DATABASE_URL"])
    if env_result.status == "FAIL":
        return env_result
    if not online:
        return _skip_offline("PostgreSQL connectivity")

    dsn_candidates = [settings.DATABASE_URL]
    fallback_url = _service_url_fallback(
        settings.DATABASE_URL,
        service_host="postgres",
        host_port_env="POSTGRES_HOST_PORT",
        default_host_port=55432,
    )
    if fallback_url:
        dsn_candidates.append(fallback_url)

    last_error: Exception | None = None
    for index, candidate in enumerate(dsn_candidates):
        import asyncpg

        try:
            dsn = candidate.replace("postgresql+asyncpg://", "postgresql://", 1)
            connection = await asyncpg.connect(dsn=dsn, timeout=timeout)
            try:
                value = await connection.fetchval("SELECT 1")
            finally:
                await connection.close()
            if value == 1:
                detail = "SELECT 1 succeeded"
                if index > 0:
                    detail += " via Docker host port fallback"
                return CheckResult("PostgreSQL connectivity", "PASS", detail)
            return CheckResult("PostgreSQL connectivity", "FAIL", "SELECT 1 returned unexpected value")
        except Exception as exc:
            last_error = exc
            continue

    assert last_error is not None
    return CheckResult("PostgreSQL connectivity", "FAIL", f"{type(last_error).__name__}: {last_error}")


async def check_redis(timeout: float, online: bool) -> CheckResult:
    env_result = _env_check("Redis config", ["REDIS_URL"])
    if env_result.status == "FAIL":
        return env_result
    if not online:
        return _skip_offline("Redis connectivity")

    import redis.asyncio as redis

    url_candidates = [settings.REDIS_URL]
    fallback_url = _service_url_fallback(
        settings.REDIS_URL,
        service_host="redis",
        host_port_env="REDIS_HOST_PORT",
        default_host_port=6380,
    )
    if fallback_url:
        url_candidates.append(fallback_url)

    last_error: Exception | None = None
    for index, candidate in enumerate(url_candidates):
        client = redis.from_url(candidate, socket_connect_timeout=timeout)
        try:
            ok = await client.ping()
        except Exception as exc:
            last_error = exc
            continue
        finally:
            await client.aclose()
        if ok:
            detail = "PING succeeded"
            if index > 0:
                detail += " via Docker host port fallback"
            return CheckResult("Redis connectivity", "PASS", detail)
        return CheckResult("Redis connectivity", "FAIL", "PING returned false")

    assert last_error is not None
    return CheckResult("Redis connectivity", "FAIL", f"{type(last_error).__name__}: {last_error}")


async def check_anthropic(timeout: float, online: bool) -> CheckResult:
    env_result = _env_check("Claude config", ["ANTHROPIC_API_KEY", "ANTHROPIC_MODEL"])
    if env_result.status != "PASS":
        return env_result
    if not online:
        return _skip_offline("Claude API")

    try:
        from anthropic import AsyncAnthropic

        client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY, timeout=timeout)
        response = await client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=8,
            temperature=0,
            messages=[{"role": "user", "content": "Reply with OK only."}],
        )
        text = "".join(
            block.text
            for block in response.content
            if getattr(block, "type", None) == "text"
        )
        if text.strip():
            return CheckResult("Claude API", "PASS", "Tiny completion succeeded")
        return CheckResult("Claude API", "FAIL", "Completion returned empty text")
    except Exception as exc:
        return CheckResult("Claude API", "FAIL", f"{type(exc).__name__}: {exc}")


async def check_reddit(timeout: float, online: bool) -> CheckResult:
    env_result = _env_check(
        "Reddit config",
        ["REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT"],
        required=False,
    )
    if env_result.status != "PASS":
        return env_result
    if not online:
        return _skip_offline("Reddit API")

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                "https://www.reddit.com/api/v1/access_token",
                auth=(settings.REDDIT_CLIENT_ID, settings.REDDIT_CLIENT_SECRET),
                data={"grant_type": "client_credentials"},
                headers={"User-Agent": settings.REDDIT_USER_AGENT},
            )
    except Exception as exc:
        return CheckResult("Reddit API", "FAIL", f"{type(exc).__name__}: {exc}")

    if response.status_code == 200 and response.json().get("access_token"):
        return CheckResult("Reddit API", "PASS", "OAuth client credentials grant succeeded")
    if response.status_code in {401, 403}:
        return CheckResult("Reddit API", "FAIL", f"Credential rejected ({response.status_code})")
    return CheckResult("Reddit API", "WARN", f"Unexpected response status {response.status_code}")


async def check_neo4j(timeout: float, online: bool) -> CheckResult:
    env_result = _env_check("Neo4j config", ["NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD"])
    if env_result.status != "PASS":
        return env_result
    if not online:
        return _skip_offline("Neo4j connectivity")

    try:
        from neo4j import GraphDatabase
    except ModuleNotFoundError:
        return CheckResult("Neo4j connectivity", "SKIP", "Install neo4j Python package to validate auth")

    try:
        driver = GraphDatabase.driver(
            settings.NEO4J_URI,
            auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD),
            connection_timeout=timeout,
        )
        try:
            driver.verify_connectivity()
        finally:
            driver.close()
        return CheckResult("Neo4j connectivity", "PASS", "Driver connectivity/auth succeeded")
    except Exception as exc:
        parsed = urlparse(settings.NEO4J_URI)
        if parsed.hostname in {"localhost", "127.0.0.1"}:
            return CheckResult(
                "Neo4j connectivity",
                "SKIP",
                "Optional Neo4j service is not running locally; warm-intro graph remains Coming Soon",
            )
        return CheckResult("Neo4j connectivity", "FAIL", f"{type(exc).__name__}: {exc}")


async def check_temporal(timeout: float, online: bool) -> CheckResult:
    env_result = _env_check("Temporal config", ["TEMPORAL_ADDRESS", "TEMPORAL_NAMESPACE"], required=True)
    if env_result.status == "FAIL":
        return env_result
    if not online:
        return _skip_offline("Temporal connectivity")

    parsed = settings.TEMPORAL_ADDRESS
    host, _, port_text = parsed.partition(":")
    port = int(port_text or "7233")

    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout)
        writer.close()
        await writer.wait_closed()
    except (OSError, asyncio.TimeoutError) as exc:
        if host in {"localhost", "127.0.0.1"}:
            return CheckResult(
                "Temporal connectivity",
                "SKIP",
                "Optional Temporal service is not running locally; Celery fallback remains active",
            )
        return CheckResult("Temporal connectivity", "FAIL", f"TCP connection failed: {exc}")

    if settings.TEMPORAL_API_KEY and host in {"localhost", "127.0.0.1"}:
        return CheckResult(
            "Temporal connectivity",
            "WARN",
            "TCP connection succeeded; API key cannot be validated against localhost",
        )
    return CheckResult("Temporal connectivity", "PASS", "TCP connection succeeded")


async def check_apify(timeout: float, online: bool) -> CheckResult:
    env_result = _env_check("Apify config", ["APIFY_API_TOKEN"])
    if env_result.status != "PASS":
        return env_result
    if not online:
        return _skip_offline("Apify API")

    return await _http_check(
        "Apify API",
        "GET",
        "https://api.apify.com/v2/users/me",
        headers={"Authorization": f"Bearer {settings.APIFY_API_TOKEN}"},
        timeout=timeout,
    )


async def check_cohere(timeout: float, online: bool) -> CheckResult:
    env_result = _env_check("Cohere config", ["COHERE_API_KEY"])
    if env_result.status != "PASS":
        return env_result
    if not online:
        return _skip_offline("Cohere API")

    return await _http_check(
        "Cohere API",
        "POST",
        "https://api.cohere.com/v1/check-api-key",
        headers={"Authorization": f"Bearer {settings.COHERE_API_KEY}"},
        timeout=timeout,
    )


async def check_calendly(_: float, online: bool) -> CheckResult:
    env_result = _env_check(
        "Calendly config",
        ["CALENDLY_CLIENT_ID", "CALENDLY_CLIENT_SECRET", "CALENDLY_WEBHOOK_SIGNING_KEY"],
    )
    if env_result.status != "PASS":
        return env_result
    if online:
        return CheckResult(
            "Calendly API",
            "SKIP",
            "Client ID/secret require OAuth authorization-code flow or a PAT for live API validation",
        )
    return _skip_offline("Calendly API")


async def check_langsmith(timeout: float, online: bool) -> CheckResult:
    env_result = _env_check("LangSmith config", ["LANGCHAIN_API_KEY"], required=False)
    if env_result.status != "PASS":
        return env_result
    if not online:
        return _skip_offline("LangSmith API")

    return await _http_check(
        "LangSmith API",
        "GET",
        "https://api.smith.langchain.com/api/v1/sessions?limit=1",
        headers={"x-api-key": settings.LANGCHAIN_API_KEY},
        timeout=timeout,
    )


async def check_mem0(timeout: float, online: bool) -> CheckResult:
    env_result = _env_check("Mem0 config", ["MEM0_API_KEY"])
    if env_result.status != "PASS":
        return env_result
    if not online:
        return _skip_offline("Mem0 API")

    return await _http_check(
        "Mem0 API",
        "POST",
        "https://api.mem0.ai/v2/memories/",
        headers={"Authorization": f"Token {settings.MEM0_API_KEY}"},
        json_body={"filters": {"user_id": "foresignal_qa_healthcheck"}, "page": 1, "page_size": 1},
        timeout=timeout,
        auth_success_codes={400, 422},
    )


async def check_braintrust(timeout: float, online: bool) -> CheckResult:
    env_result = _env_check("Braintrust config", ["BRAINTRUST_API_KEY"], required=False)
    if env_result.status != "PASS":
        return env_result
    if not online:
        return _skip_offline("Braintrust API")

    return await _http_check(
        "Braintrust API",
        "GET",
        "https://api.braintrust.dev/v1/project",
        headers={"Authorization": f"Bearer {settings.BRAINTRUST_API_KEY}"},
        timeout=timeout,
    )


async def check_urls(timeout: float, online: bool) -> list[CheckResult]:
    results = [_env_check("App URL config", ["FRONTEND_URL", "API_URL"])]
    if not online:
        results.append(_skip_offline("Backend health endpoint"))
        return results

    parsed = urlparse(settings.API_URL)
    if not parsed.scheme or not parsed.netloc:
        results.append(CheckResult("Backend health endpoint", "FAIL", "API_URL is not a valid URL"))
        return results

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(f"{settings.API_URL.rstrip('/')}/health")
    except Exception as exc:
        results.append(CheckResult("Backend health endpoint", "WARN", f"Backend not reachable: {exc}"))
        return results

    if response.status_code == 200:
        results.append(CheckResult("Backend health endpoint", "PASS", "Backend /health returned 200"))
    else:
        results.append(CheckResult("Backend health endpoint", "WARN", f"Backend returned {response.status_code}"))
    return results


def _print_table(results: list[CheckResult]) -> None:
    width = max(len(result.name) for result in results)
    for result in results:
        print(f"{result.status:<5} {result.name:<{width}} {result.detail}")


async def main() -> int:
    parser = argparse.ArgumentParser(description="Run Foresignal QA integration checks.")
    parser.add_argument("--online", action="store_true", help="Perform live external connectivity checks.")
    parser.add_argument("--json", action="store_true", help="Print JSON output instead of a table.")
    parser.add_argument("--timeout", type=float, default=10.0, help="Network timeout in seconds.")
    args = parser.parse_args()

    checks: list[Callable[[float, bool], Awaitable[CheckResult]]] = [
        check_database,
        check_redis,
        check_anthropic,
        check_reddit,
        check_neo4j,
        check_temporal,
        check_apify,
        check_cohere,
        check_calendly,
        check_langsmith,
        check_mem0,
        check_braintrust,
    ]

    results: list[CheckResult] = []
    for check in checks:
        check_name = check.__name__.replace("check_", "").replace("_", " ")
        try:
            result = await asyncio.wait_for(
                check(args.timeout, args.online),
                timeout=args.timeout + 2,
            )
        except asyncio.TimeoutError:
            result = CheckResult(check_name, "FAIL", f"Check exceeded {args.timeout + 2:.0f}s timeout")
        results.append(result)

    try:
        url_results = await asyncio.wait_for(
            check_urls(args.timeout, args.online),
            timeout=args.timeout + 2,
        )
    except asyncio.TimeoutError:
        url_results = [
            CheckResult("App URL config", "FAIL", f"Check exceeded {args.timeout + 2:.0f}s timeout")
        ]
    results.extend(url_results)

    if args.json:
        print(json.dumps([asdict(result) for result in results], indent=2))
    else:
        _print_table(results)

    return 1 if any(result.status == "FAIL" for result in results) else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
