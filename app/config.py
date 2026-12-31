"""Environment-based settings shared by the app and Alembic."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv


# Load local development settings from .env, if present. Real environment
# variables still take precedence over values in that file.
load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Employee Management API")
    log_level: str = os.getenv("LOG_LEVEL", "INFO").upper()
    database_url: str = os.getenv("DATABASE_URL", "")


settings = Settings()
