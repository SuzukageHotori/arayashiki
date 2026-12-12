from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    music_max_audio_mb: int = Field(default=256, gt=0)
    asmr_max_audio_mb: int = Field(default=256, gt=0)
    cookie_secure: bool = False
    mongo_uri: str
    mongo_database: str = "arayashiki"
    s3_endpoint: str
    s3_access_key: str
    s3_secret_key: str
    s3_bucket: str = "journal-media"
    r2_account_id: str = ""
    r2_bucket: str = ""
    r2_access_key: str = ""
    r2_secret_key: str = ""


@lru_cache
def settings() -> Settings:
    return Settings()
