from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8-sig", extra="ignore")

    redis_url: str = "redis://localhost:6379"
    encryption_key: str = ""  # 64-символьный hex (32 байта AES-256)
    firebase_credentials_path: str = "firebase-credentials.json"
    demo_mode: bool = False
    app_secret_key: str = "dev-secret-change-in-production"
    debug: bool = False

    # TTL в секундах
    totp_session_ttl: int = 300       # 5 минут на ввод кода
    push_challenge_ttl: int = 120     # 2 минуты на подтверждение push
    otp_blacklist_ttl: int = 30       # окно защиты от replay-атак
    rate_limit_window: int = 60       # окно rate limiting
    rate_limit_max_attempts: int = 5  # макс попыток за окно


settings = Settings()
