from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    AUTH_TOKEN: str = "dev-token-change-me"
    BYTES_TTL_DAYS: int = 7
    UPLOAD_DIR: str = "/app/uploads"

    # Hardcoded devices — replace with dynamic registration in the future
    DEVICES: list[str] = ["laptop-1", "raspi-1"]

    model_config = {"env_file": ".env"}


settings = Settings()
