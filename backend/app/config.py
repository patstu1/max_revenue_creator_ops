from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings


def _env_bool(v: Any) -> Any:
    """Coerce env string booleans; avoids bricking the stack on typos like 'truess'."""
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("true", "1", "yes", "on", "y"):
            return True
        if s in ("false", "0", "no", "off", "n", ""):
            return False
        if s.startswith("tru") and len(s) <= 6:
            return True
    return v


class Settings(BaseSettings):
    APP_ENV: str = "dev"
    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "creator_ops"
    POSTGRES_USER: str = "creator_ops"
    POSTGRES_PASSWORD: str = "creator_ops_secret"

    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379

    SECRET_KEY: str = "change-me-to-a-random-secret-key"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    BACKEND_CORS_ORIGINS: str = "http://localhost:3000"

    APP_NAME: str = "Creator Ops"
    DEBUG: bool = False
    ALLOW_SIMULATION_PUBLISH: bool = True
    LEGACY_DUAL_WRITE: bool = True
    WEBHOOK_VERIFY_STRICT: bool = False
    POSTBACK_SHARED_SECRET: str = ""
    WEBHOOK_TIMESTAMP_TOLERANCE_SECONDS: int = 300

    @field_validator(
        "ALLOW_SIMULATION_PUBLISH",
        "LEGACY_DUAL_WRITE",
        "WEBHOOK_VERIFY_STRICT",
        "DEBUG",
        "AUTOMATION_DEV_ROUTES_ENABLED",
        "REVENUE_LOOP_OWNED_CHANNEL_WEBHOOK_ENABLED",
        "REVENUE_LOOP_DYNAMIC_THRESHOLDS_ENABLED",
        "REVENUE_LOOP_STAGE_AUTO_PROMOTE_ENABLED",
        "REVENUE_LOOP_SKIP_OPENAI_ON_GLOBAL_LOSS",
        "REVENUE_LOOP_PUBLISHING_REQUIRE_REAL",
        "CANONICAL_ATTRIBUTION_READS_ENABLED",
        "CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES",
        "REVENUE_LOOP_PUBLISH_RETRY_ENABLED",
        "REVENUE_LOOP_LOW_CVR_KILLSWITCH_ENABLED",
        "REVENUE_LOOP_OFFER_ANGLE_ROTATION_ENABLED",
        mode="before",
    )
    @classmethod
    def _coerce_bool_fields(cls, v: Any) -> Any:
        return _env_bool(v)

    # Owned Distribution Engine (newsletter, web push, content hub)
    PUBLIC_API_BASE_URL: str = "http://localhost:8000"
    FRONTEND_PUBLIC_URL: str = "http://localhost:3000"
    RESEND_API_KEY: str = ""
    SENDGRID_API_KEY: str = ""
    EMAIL_FROM_DEFAULT: str = "newsletter@example.com"
    EMAIL_FROM_NAME: str = "Creator Ops"
    EMAIL_PROVIDER: str = "resend"
    VAPID_PUBLIC_KEY: str = ""
    VAPID_PRIVATE_KEY: str = ""
    VAPID_SUBJECT: str = "mailto:ops@example.com"

    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_SUCCESS_URL: str = "http://localhost:3000/success"
    STRIPE_CANCEL_URL: str = "http://localhost:3000/cancel"
    # Default amount for GET /track/redirect when amount_cents query param is omitted.
    STRIPE_CHECKOUT_DEFAULT_AMOUNT_CENTS: int = 1000
    # When true (or DEBUG=true), enables POST /api/automation/dev/* helpers. Never enable in production.
    AUTOMATION_DEV_ROUTES_ENABLED: bool = False

    # AI Ops Advisor (monitoring digest + optional OpenAI narrative + email/webhook)
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    BITLY_API_KEY: str = ""
    BITLY_API_URL: str = "https://api-ssl.bitly.com/v4"

    # Verified revenue loop (attribution + cost defaults)
    REVENUE_LOOP_CONTENT_GEN_COST_CENTS: int = 50
    REVENUE_LOOP_POSTING_COST_CENTS: int = 25
    REVENUE_LOOP_WINNER_MIN_PROFIT_CENTS: int = 1
    REVENUE_LOOP_WINNER_MIN_CLICKS: int = 5
    REVENUE_LOOP_WINNER_MIN_CONVERSIONS: int = 1
    # Seasoning (WARMING) buffer + viral scale clones (ACTIVE/SCALING)
    REVENUE_LOOP_SEASONING_DRAFT_BUFFER: int = 5
    REVENUE_LOOP_VIRAL_ATTRIBUTED_CLICKS: int = 50
    REVENUE_LOOP_VIRAL_SCALE_CLONES: int = 2
    REVENUE_LOOP_LOW_CVR_KILLSWITCH_ENABLED: bool = True
    REVENUE_LOOP_LOW_CVR_MIN_CLICKS: int = 40
    REVENUE_LOOP_LOW_CVR_MAX_CVR: float = 0.003
    REVENUE_LOOP_OFFER_ANGLE_ROTATION_ENABLED: bool = True
    REVENUE_LOOP_OFFER_ANGLE_LOOKBACK_DAYS: int = 21
    REVENUE_LOOP_OFFER_ANGLE_MIN_SAMPLES: int = 3
    # Outbound automation: hand ads-ready rows to external media buyer / Meta/TikTok tools.
    REVENUE_LOOP_ADS_READY_WEBHOOK_URL: str = ""
    # Owned channels (Zapier, Make, internal worker): conversion / intent signals.
    REVENUE_LOOP_OWNED_CHANNEL_WEBHOOK_URL: str = ""
    REVENUE_LOOP_OWNED_CHANNEL_WEBHOOK_ENABLED: bool = False
    REVENUE_LOOP_OWNED_HIGH_CLICK_THRESHOLD: int = 25
    # Dynamic winner thresholds vs rolling average clicks on posted items.
    REVENUE_LOOP_DYNAMIC_THRESHOLDS_ENABLED: bool = True
    REVENUE_LOOP_DYNAMIC_CLICKS_FRACTION: float = 0.35
    # Auto stage nudges (WARMING→ACTIVE, ACTIVE→SCALING) from loop profit + conversions.
    REVENUE_LOOP_STAGE_AUTO_PROMOTE_ENABLED: bool = False
    REVENUE_LOOP_STAGE_PROMOTE_MIN_PROFIT_CENTS: int = 500
    REVENUE_LOOP_STAGE_PROMOTE_MIN_CONVERSIONS: int = 1
    REVENUE_LOOP_STAGE_SCALE_PROFIT_MULTIPLIER: int = 3
    # Pause expensive OpenAI batch when the whole loop is underwater (optional).
    REVENUE_LOOP_SKIP_OPENAI_ON_GLOBAL_LOSS: bool = False
    REVENUE_LOOP_GLOBAL_LOSS_THRESHOLD_CENTS: int = -5000
    # Real publisher bridge (Phase 1): optional webhook for external IG/TikTok publisher worker.
    REVENUE_LOOP_PUBLISHER_WEBHOOK_URL: str = ""
    REVENUE_LOOP_PUBLISHER_WEBHOOK_SECRET: str = ""
    REVENUE_LOOP_PUBLISHING_REQUIRE_REAL: bool = False
    REVENUE_LOOP_PUBLISHING_TIMEOUT_SEC: float = 20.0
    REVENUE_LOOP_PUBLISH_RETRY_ENABLED: bool = True
    REVENUE_LOOP_PUBLISH_RETRY_MAX_ATTEMPTS: int = 3
    # Publisher bridge provider selection: stub|buffer
    REVENUE_LOOP_PUBLISHER_PROVIDER: str = "stub"
    BUFFER_API_BASE_URL: str = "https://api.bufferapp.com/1"
    BUFFER_ACCESS_TOKEN: str = ""
    BUFFER_INSTAGRAM_PROFILE_ID: str = ""
    BUFFER_TIKTOK_PROFILE_ID: str = ""
    # If set, POST /api/automation/webhooks/* require matching X-Automation-Webhook-Secret.
    AUTOMATION_ATTRIBUTION_WEBHOOK_SECRET: str = ""
    OPS_ADVISOR_NOTIFY_EMAIL: str = ""
    OPS_ALERT_WEBHOOK_URL: str = ""
    OPS_ADVISOR_USE_LLM: bool = True
    OPS_ADVISOR_DIGEST_MODE: str = "all"
    OPENAI_MAX_TOKENS: int = 1200
    OPS_LLM_CACHE_TTL_SECONDS: int = 3600

    # Rate limits (SlowAPI; set RATE_LIMIT_ENABLED=false to disable)
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_LOGIN: str = "20/minute"
    RATE_LIMIT_WEBHOOK_STRIPE: str = "300/minute"

    # Incident alerting (PagerDuty Events v2, Opsgenie, optional JSON webhook)
    ALERTING_ENABLED: bool = True
    PAGERDUTY_ROUTING_KEY: str = ""
    OPSGENIE_API_KEY: str = ""
    OPSGENIE_API_URL: str = "https://api.opsgenie.com/v2/alerts"
    INCIDENT_WEBHOOK_URL: str = ""

    # Content generation: optional human review before publish (risk / similarity heuristics).
    # Set CONTENT_HUMAN_REVIEW_ENABLED=false to always leave packages as "generated" and run automatically.
    CONTENT_HUMAN_REVIEW_ENABLED: bool = True
    CONTENT_REVIEW_RISK_THRESHOLD: float = 0.55
    CONTENT_REVIEW_SIMILARITY_THRESHOLD: float = 0.9

    # JSON Schema registry: log mismatches for canonical events (e.g. Stripe envelope).
    EVENT_SCHEMA_VALIDATION_ENABLED: bool = False

    # Celery queue segmentation / DLQ controls (Phase 4).
    CELERY_DEFAULT_QUEUE: str = "general"
    CELERY_QUEUE_GENERATION: str = "generation"
    CELERY_QUEUE_PUBLISHING: str = "publishing"
    CELERY_QUEUE_INTELLIGENCE: str = "intelligence"
    CELERY_QUEUE_CRITICAL_FINANCIAL_EVENTS: str = "critical_financial_events"
    CELERY_DLQ_ENABLED: bool = True
    CELERY_DLQ_KEY: str = "celery:dlq"
    CELERY_DLQ_MAXLEN: int = 2000
    CANONICAL_ATTRIBUTION_READS_ENABLED: bool = False
    CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES: bool = False

    @field_validator("APP_ENV", mode="before")
    @classmethod
    def _normalize_app_env(cls, v: Any) -> str:
        val = str(v or "dev").strip().lower()
        if val not in {"dev", "staging", "prod"}:
            return "dev"
        return val

    @property
    def async_database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def sync_database_url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def redis_url(self) -> str:
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/0"

    @property
    def celery_broker_url(self) -> str:
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/1"

    @property
    def celery_result_backend(self) -> str:
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/2"

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "prod"

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
