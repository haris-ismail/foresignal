from pathlib import Path

from pydantic_settings import BaseSettings
from pydantic import Field, field_validator

# Resolve the .env file at the project root (two levels up from this file)
_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://foresignal:foresignal@localhost:5432/foresignal"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Auth / JWT
    SECRET_KEY: str = Field(default="change-me-in-production", repr=False)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Azure OpenAI
    AI_PROVIDER: str = "auto"
    AZURE_OPENAI_API_KEY: str = Field(default="", repr=False)
    AZURE_OPENAI_ENDPOINT: str = ""
    AZURE_OPENAI_API_VERSION: str = "2024-02-01"
    AZURE_OPENAI_DEPLOYMENT: str = ""
    AZURE_OPENAI_EMBEDDING_DEPLOYMENT: str = ""

    # Anthropic Claude
    ANTHROPIC_API_KEY: str = Field(default="", repr=False)
    ANTHROPIC_MODEL: str = "claude-3-5-sonnet-latest"

    # Email
    # EMAIL_PROVIDER selects how outbound mail is delivered:
    #   "smtp"     -> SMTP_HOST/PORT (Mailpit in dev, real SMTP relay in prod)
    #   "sendgrid" -> SendGrid REST API
    #   "auto"     -> sendgrid when SENDGRID_API_KEY looks valid, else smtp
    EMAIL_PROVIDER: str = "auto"
    SMTP_HOST: str = "mailpit"
    SMTP_PORT: int = 1025
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = Field(default="", repr=False)
    SMTP_USE_TLS: bool = False
    SENDGRID_API_KEY: str = Field(default="", repr=False)
    SENDGRID_FROM_EMAIL: str = "noreply@foresignal.io"
    SENDGRID_FROM_NAME: str = "Foresignal"

    # Google OAuth
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = Field(default="", repr=False)
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/google/callback"

    # Reddit / AsyncPRAW
    REDDIT_CLIENT_ID: str = ""
    REDDIT_CLIENT_SECRET: str = Field(default="", repr=False)
    REDDIT_USER_AGENT: str = "foresignal:v1.0.0 (by /u/foresignal)"

    # Knowledge graph / memory
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USERNAME: str = "neo4j"
    NEO4J_PASSWORD: str = Field(default="", repr=False)
    MEM0_API_KEY: str = Field(default="", repr=False)

    # Workflow orchestration
    TEMPORAL_ADDRESS: str = "localhost:7233"
    TEMPORAL_NAMESPACE: str = "default"
    TEMPORAL_API_KEY: str = Field(default="", repr=False)

    # Signal enrichment
    APIFY_API_TOKEN: str = Field(default="", repr=False)
    COHERE_API_KEY: str = Field(default="", repr=False)

    # GitHub (optional; raises rate limit from 60/hr to 5000/hr)
    GITHUB_TOKEN: str = Field(default="", repr=False)

    # Scheduling
    CALENDLY_CLIENT_ID: str = ""
    CALENDLY_CLIENT_SECRET: str = Field(default="", repr=False)
    CALENDLY_WEBHOOK_SIGNING_KEY: str = Field(default="", repr=False)

    # Observability / evaluation
    LANGCHAIN_API_KEY: str = Field(default="", repr=False)
    LANGCHAIN_TRACING_V2: bool = False
    LANGCHAIN_PROJECT: str = "foresignal"
    BRAINTRUST_API_KEY: str = Field(default="", repr=False)
    BRAINTRUST_PROJECT: str = "foresignal"

    # URLs
    FRONTEND_URL: str = "http://localhost:3000"
    API_URL: str = "http://localhost:8000"

    # App
    APP_ENV: str = "development"
    DEBUG: bool = True
    ENABLE_API_DOCS: bool = True
    CORS_ORIGINS: list[str] = Field(default=["http://localhost:3000"])

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug(cls, value: object) -> object:
        if isinstance(value, str) and value.lower().strip() in {"release", "prod", "production"}:
            return False
        return value

    model_config = {
        "env_file": str(_ENV_FILE),
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
        "extra": "ignore",
    }


settings = Settings()
