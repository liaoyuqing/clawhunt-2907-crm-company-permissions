"""Runtime configuration.

Every value is read from an environment variable; nothing is hard-coded and no
secret is stored in the repository. Defaults are safe for local tests only.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_DATABASE_URL = "sqlite+pysqlite:///:memory:"


@dataclass(frozen=True)
class Settings:
    database_url: str = DEFAULT_DATABASE_URL
    seed_demo: bool = False


def _flag(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def load_settings(env: dict[str, str] | None = None) -> Settings:
    """Read settings from the process environment (or an explicit mapping)."""
    source = os.environ if env is None else env
    return Settings(
        database_url=source.get("CRM_DATABASE_URL", DEFAULT_DATABASE_URL),
        seed_demo=_flag(source.get("CRM_SEED_DEMO", "0")),
    )
