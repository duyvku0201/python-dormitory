import pytest

from app import create_app
from app.config import ConfigError, get_config


def test_health_returns_json_without_database_access(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_unknown_route_uses_json_error_envelope(client):
    response = client.get("/api/v1/not-a-route")
    assert response.status_code == 404
    assert response.get_json() == {
        "error": {"code": "not_found", "message": "Resource not found", "details": {}}
    }


def test_unexpected_error_is_generic_and_has_request_id(app):
    @app.get("/api/v1/failure")
    def failure():
        raise RuntimeError("secret SQL and traceback detail")

    response = app.test_client().get("/api/v1/failure")
    payload = response.get_json()
    assert response.status_code == 500
    assert payload["error"]["code"] == "internal_error"
    assert payload["error"]["message"] == "An unexpected error occurred"
    assert payload["error"]["details"]["request_id"]
    assert "secret" not in response.get_data(as_text=True)
    assert "traceback" not in response.get_data(as_text=True).lower()


def test_testing_config_never_uses_database_url_environment(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://production-secret")
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    config = get_config("testing")
    assert config.SQLALCHEMY_DATABASE_URI != "postgresql://production-secret"
    assert config.SQLALCHEMY_DATABASE_URI.startswith("postgresql+psycopg://")


def test_testing_config_accepts_isolated_test_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://production-secret")
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql+psycopg://localhost/test_db")
    config = get_config("testing")
    assert config.SQLALCHEMY_DATABASE_URI == "postgresql+psycopg://localhost/test_db"


def test_development_config_defaults_to_local_postgresql_without_supabase(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    app = create_app("development")
    assert app.config["SQLALCHEMY_DATABASE_URI"].startswith("postgresql+psycopg://localhost/")
    response = app.test_client().get("/api/v1/health")
    assert response.status_code == 200


def test_production_config_requires_secret_without_echoing_it(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ConfigError) as error:
        get_config("production")
    assert "SECRET_KEY" in str(error.value)
    assert "production-secret" not in str(error.value)
