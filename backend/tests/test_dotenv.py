from app import create_app
import app


def test_app_loads_values_from_dotenv_before_reading_configuration(monkeypatch, tmp_path):
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_text(
        "DATABASE_URL=postgresql+psycopg://localhost/from_dotenv\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(app, "ENV_FILE", dotenv_path)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    application = create_app("development")

    assert application.config["SQLALCHEMY_DATABASE_URI"] == (
        "postgresql+psycopg://localhost/from_dotenv"
    )


def test_environment_variables_take_precedence_over_dotenv(monkeypatch, tmp_path):
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_text(
        "DATABASE_URL=postgresql+psycopg://localhost/from_dotenv\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(app, "ENV_FILE", dotenv_path)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://localhost/from_environment")

    application = create_app("development")

    assert application.config["SQLALCHEMY_DATABASE_URI"] == (
        "postgresql+psycopg://localhost/from_environment"
    )
