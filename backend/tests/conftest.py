"""Shared pytest app and client fixtures."""

from pathlib import Path

import pytest

import app as app_module
from app import create_app


@pytest.fixture(autouse=True)
def disable_local_dotenv(monkeypatch):
    monkeypatch.setattr(app_module, "ENV_FILE", Path(__file__).with_name("missing.env"))


@pytest.fixture
def app():
    return create_app("testing")


@pytest.fixture
def client(app):
    return app.test_client()
