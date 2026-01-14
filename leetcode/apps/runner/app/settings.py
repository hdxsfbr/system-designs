from functools import lru_cache
from socket import gethostname
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    redis_url: str
    database_url: str
    runner_concurrency: int = 2
    runner_id: str = Field(default_factory=gethostname)

    model_config = SettingsConfigDict(env_prefix="", env_file=None, extra="ignore")


@lru_cache()
def get_settings() -> Settings:
    return Settings()
