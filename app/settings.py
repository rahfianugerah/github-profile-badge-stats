"""Settings, read once from the environment and an optional .env file."""

import os
import re
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

TOKEN_NAME = re.compile(r"^PAT_(\d+)$", re.IGNORECASE)
PLACEHOLDER = "__fill__"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", env_ignore_empty=True, extra="allow")

    cache_seconds: int | None = Field(default=None, ge=0)
    allowed_usernames: str = ""

    @property
    def tokens(self) -> list[tuple[str, str]]:
        """(name, token) for every PAT_<n>, ordered by n; the process environment wins over .env."""
        found = {str(key).upper(): str(value) for key, value in (self.model_extra or {}).items()}
        found.update((key.upper(), value) for key, value in os.environ.items())
        numbered = [
            (int(match[1]), key, value)
            for key, value in found.items()
            if (match := TOKEN_NAME.match(key)) and value.strip() and value.strip() != PLACEHOLDER
        ]
        return [(key, value.strip()) for _, key, value in sorted(numbered)]

    @property
    def allowed(self) -> frozenset[str]:
        return frozenset(name.strip().lower() for name in self.allowed_usernames.split(",") if name.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
