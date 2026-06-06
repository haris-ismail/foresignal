"""LLM provider adapter configured from environment variables."""

from app.core.config import settings


def _provider() -> str:
    configured = settings.AI_PROVIDER.lower().strip()
    if configured in {"anthropic", "claude"}:
        return "anthropic"
    if configured in {"azure_openai", "azure"}:
        return "azure_openai"
    if settings.ANTHROPIC_API_KEY:
        return "anthropic"
    if (
        settings.AZURE_OPENAI_API_KEY
        and settings.AZURE_OPENAI_ENDPOINT
        and settings.AZURE_OPENAI_DEPLOYMENT
    ):
        return "azure_openai"
    raise ValueError("No LLM provider configured. Set ANTHROPIC_API_KEY or Azure OpenAI settings.")


async def generate_text(
    *,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_tokens: int,
    json_mode: bool = False,
) -> str:
    """Generate text with the configured LLM provider."""
    provider = _provider()

    if provider == "anthropic":
        from anthropic import AsyncAnthropic

        client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        prompt = user_prompt
        if json_mode:
            prompt = f"{user_prompt}\n\nRespond with valid JSON only."

        response = await client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            system=system_prompt,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
            max_tokens=max_tokens,
        )

        return "".join(
            block.text
            for block in response.content
            if getattr(block, "type", None) == "text"
        ).strip()

    from openai import AsyncAzureOpenAI

    client = AsyncAzureOpenAI(
        api_key=settings.AZURE_OPENAI_API_KEY,
        api_version=settings.AZURE_OPENAI_API_VERSION,
        azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
    )
    kwargs = {}
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    response = await client.chat.completions.create(
        model=settings.AZURE_OPENAI_DEPLOYMENT,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
        **kwargs,
    )
    return (response.choices[0].message.content or "").strip()
