from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    APP_ENV: str = "development"
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    DEBUG: bool = False

    DATABASE_URL: str

    WORKER_INTERVAL_SECONDS: int = 10

    INTERNAL_API_KEY: str = "changeme-internal-key"

    TELEGRAM_BOT_TOKEN: str | None = None

    SOLANA_RPC_URL: str = "https://api.mainnet-beta.solana.com"
    SOLANA_RPC_TIMEOUT_SECONDS: float = 5.0

    REDIS_URL: str = "redis://localhost:6379/0"

    ENCRYPTION_MASTER_KEY: str = ""


settings = Settings()
