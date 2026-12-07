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


def test_testing_config_requires_explicit_test_database_url(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://localhost/app_db")
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    with pytest.raises(ConfigError) as error:
        get_config("testing")
    assert "TEST_DATABASE_URL" in str(error.value)


def test_testing_config_accepts_isolated_test_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://localhost/app_db")
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql+psycopg://localhost/test_db")
    config = get_config("testing")
    assert config.SQLALCHEMY_DATABASE_URI == "postgresql+psycopg://localhost/test_db"


def test_testing_config_normalizes_postgresql_scheme(monkeypatch):
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql://localhost/test_db")
    config = get_config("testing")
    assert config.SQLALCHEMY_DATABASE_URI == "postgresql+psycopg://localhost/test_db"


@pytest.mark.parametrize(
    "database_url",
    [
        "not-a-url",
        "sqlite:///test.db",
        "postgresql://@",
        "postgresql://:5432/test_db",
        "postgresql://user:secret@localhost:invalid/test_db",
        "postgresql://user:secret@localhost:65536/test_db",
    ],
)
def test_testing_config_rejects_invalid_or_non_postgresql_url(monkeypatch, database_url):
    monkeypatch.setenv("TEST_DATABASE_URL", database_url)
    with pytest.raises(ConfigError) as error:
        get_config("testing")
    assert "TEST_DATABASE_URL" in str(error.value)
    assert database_url not in str(error.value)
    assert "secret" not in str(error.value)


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
