from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    PORT: int = 4002
    ENV: str = "development"
    LOG_LEVEL: str = "info"

    DATABASE_URL: str
    DATABASE_POOL_SIZE: int = 10

    JWT_PUBLIC_KEY_PATH: Path = Path("./keys/jwt.pub")
    JWT_ISSUER: str = "identity-service"
    JWT_AUDIENCE: str = "platform"

    INTERNAL_HMAC_SECRET: str = Field(min_length=16)
    INTERNAL_API_KEY: str = Field(min_length=16)

    IDENTITY_SERVICE_URL: str
    NOTIFICATIONS_SERVICE_URL: str
    HTTP_TIMEOUT_SECONDS: float = 5.0
    HTTP_MAX_RETRIES: int = 2

    STRIPE_API_KEY: str
    STRIPE_WEBHOOK_SECRET: str

    @property
    def jwt_public_key_pem(self) -> bytes:
        return self.JWT_PUBLIC_KEY_PATH.read_bytes()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
