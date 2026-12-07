"""Environment-specific application configuration."""

import os
import re
import secrets
from urllib.parse import urlparse


class ConfigError(ValueError):
    """Raised when required environment configuration is missing."""


class BaseConfig:
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JSON_SORT_KEYS = False


class DevelopmentConfig(BaseConfig):
    ENV_NAME = "development"

    def __init__(self) -> None:
        self.SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
        self.SQLALCHEMY_DATABASE_URI = os.environ.get(
            "DATABASE_URL", "postgresql+psycopg://localhost/dormitory_dev"
        )


class TestingConfig(BaseConfig):
    ENV_NAME = "testing"
    TESTING = True

    def __init__(self) -> None:
        self.SECRET_KEY = secrets.token_hex(32)
        database_url = os.environ.get("TEST_DATABASE_URL")
        if not database_url:
            raise ConfigError("Missing required environment setting: TEST_DATABASE_URL")

        try:
            parsed = urlparse(database_url)
            hostname = parsed.hostname
            parsed.port
        except ValueError:
            raise ConfigError(
                "TEST_DATABASE_URL must be a valid PostgreSQL URL using the psycopg driver"
            ) from None

        if parsed.scheme not in ("postgresql", "postgresql+psycopg") or not hostname:
            raise ConfigError(
                "TEST_DATABASE_URL must be a valid PostgreSQL URL using the psycopg driver"
            )

        if parsed.scheme == "postgresql":
            database_url = "postgresql+psycopg://" + database_url.split("://", 1)[1]
        self.SQLALCHEMY_DATABASE_URI = database_url

        schema = os.environ.get("TEST_DATABASE_SCHEMA")
        if schema is not None:
            if re.fullmatch(r"pytest_[0-9a-f]{32}", schema) is None:
                raise ConfigError("TEST_DATABASE_SCHEMA must be an isolated pytest schema name")
            self.SQLALCHEMY_ENGINE_OPTIONS = {
                "connect_args": {"options": f"-c search_path={schema}"}
            }


class ProductionConfig(BaseConfig):
    ENV_NAME = "production"

    def __init__(self) -> None:
        secret_key = os.environ.get("SECRET_KEY")
        database_url = os.environ.get("DATABASE_URL")
        missing = [
            name
            for name, value in (("SECRET_KEY", secret_key), ("DATABASE_URL", database_url))
            if not value
        ]
        if missing:
            raise ConfigError("Missing required environment setting(s): " + ", ".join(missing))
        self.SECRET_KEY = secret_key
        self.SQLALCHEMY_DATABASE_URI = database_url


def get_config(environment: str | None = None) -> BaseConfig:
    """Return config for the requested environment without exposing values."""
    selected = (environment or os.environ.get("APP_ENV") or "development").lower()
    configurations = {
        "development": DevelopmentConfig,
        "dev": DevelopmentConfig,
        "testing": TestingConfig,
        "test": TestingConfig,
        "production": ProductionConfig,
    }
    try:
        return configurations[selected]()
    except KeyError as error:
        raise ConfigError(f"Unsupported APP_ENV: {selected}") from error
