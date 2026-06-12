from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/carbon"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = "dev-secret-change-in-production"
    cors_origins: list[str] = Field(
        default=[
            "http://localhost:5173",
            "http://localhost:3000",
            "http://localhost:8080",
            "http://127.0.0.1:8080",
            "https://mirzamudabbir-dev.github.io",
            "https://arbitercloud.pages.dev",
        ]
    )
    # Comma-separated extra origins; set CORS_EXTRA_ORIGINS in .env for production domains
    cors_extra_origins: str = ""
    app_env: str = "development"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def all_cors_origins(self) -> list[str]:
        extra = [o.strip() for o in self.cors_extra_origins.split(",") if o.strip()]
        return self.cors_origins + extra

    jwt_secret_key: str = "dev-jwt-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480  # 8 hours
    refresh_token_expire_days: int = 30

    s3_endpoint: str = "http://localhost:9000"
    s3_bucket: str = "reports"
    s3_access_key: str = "minio"
    s3_secret_key: str = "minio123"

    sentry_dsn: str = ""
    otel_exporter_otlp_endpoint: str = ""
    otel_service_name: str = "carbon-platform"

    arbiter_invite_only: bool = True
    app_base_url: str = "http://localhost:5173"

    gmail_from: str = "contact.arbitersystems@gmail.com"
    gmail_app_password: str = ""
    admin_notify_email: str = "contact.arbitersystems@gmail.com"

    # Fernet key for encrypting ExternalAccountLink credentials (§IND-7).
    # Production MUST override with `Fernet.generate_key()` output.
    external_credential_key: str = "5KxQwVYqM3rN8tJZc7uA1bF6dG2hL9pE0sW4xC3nT7Y="

    # Razorpay billing (§IND-9, step 21). Empty in dev — RazorpayBillingAdapter
    # raises BillingWebhookError on use until these are configured.
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    razorpay_plan_id_pro: str = ""
