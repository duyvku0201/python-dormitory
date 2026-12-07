"""Shared pytest app and client fixtures."""

import os
from pathlib import Path
from uuid import uuid4

import pytest
from flask_migrate import upgrade
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

import app as app_module
from app import create_app
from app.extensions import db


@pytest.fixture(autouse=True)
def disable_local_dotenv(monkeypatch):
    monkeypatch.setattr(app_module, "ENV_FILE", Path(__file__).with_name("missing.env"))


@pytest.fixture
def app():
    return create_app("testing")


@pytest.fixture
def client(app):
    return app.test_client()


def _test_database_url():
    database_url = os.environ.get("TEST_DATABASE_URL")
    if not database_url:
        pytest.fail(
            "PostgreSQL integration fixtures require TEST_DATABASE_URL; "
            "DATABASE_URL is never used as a fallback.",
            pytrace=False,
        )

    try:
        url = make_url(database_url)
    except Exception:
        pytest.fail(
            "TEST_DATABASE_URL must be a valid PostgreSQL URL.",
            pytrace=False,
        )

    if url.drivername not in ("postgresql", "postgresql+psycopg"):
        pytest.fail(
            "TEST_DATABASE_URL must use PostgreSQL with the psycopg driver.",
            pytrace=False,
        )
    if url.database != "dormitory_test":
        pytest.fail(
            "TEST_DATABASE_URL must target the PostgreSQL database dormitory_test.",
            pytrace=False,
        )

    return url.set(drivername="postgresql+psycopg")


@pytest.fixture(scope="session")
def db_schema():
    """Create, migrate, and later remove one isolated schema for this test session."""
    test_url = _test_database_url()
    try:
        database_engine = create_engine(test_url, pool_pre_ping=True)
    except Exception:
        pytest.fail(
            "Could not initialize the PostgreSQL test connection; "
            "connection details are redacted.",
            pytrace=False,
        )
    schema = None
    schema_created = False

    try:
        try:
            with database_engine.connect() as connection:
                connected_database = connection.execute(
                    text("SELECT current_database()")
                ).scalar_one()
        except Exception:
            pytest.fail(
                "Could not connect to dormitory_test using TEST_DATABASE_URL; "
                "connection details are redacted.",
                pytrace=False,
            )

        if connected_database != "dormitory_test":
            pytest.fail(
                "TEST_DATABASE_URL connected to a database other than dormitory_test.",
                pytrace=False,
            )

        schema = f"pytest_{uuid4().hex}"
        quote = database_engine.dialect.identifier_preparer.quote
        try:
            with database_engine.begin() as connection:
                connection.exec_driver_sql(f"CREATE SCHEMA {quote(schema)}")
            schema_created = True
        except Exception:
            pytest.fail(
                "Could not create the isolated PostgreSQL test schema; "
                "connection details are redacted.",
                pytrace=False,
            )

        schema_patch = pytest.MonkeyPatch()
        migration_app = None
        try:
            schema_patch.setenv("TEST_DATABASE_SCHEMA", schema)
            schema_patch.setattr(
                app_module, "ENV_FILE", Path(__file__).with_name("missing.env")
            )
            migration_app = create_app("testing")
            migration_directory = Path(__file__).resolve().parents[1] / "migrations"
            with migration_app.app_context():
                upgrade(directory=str(migration_directory), revision="head")
        except Exception:
            pytest.fail(
                "Applying Alembic migrations to the isolated PostgreSQL test "
                "schema failed; connection details are redacted.",
                pytrace=False,
            )
        finally:
            try:
                if migration_app is not None:
                    with migration_app.app_context():
                        db.session.remove()
                        db.engine.dispose()
            finally:
                schema_patch.undo()

        yield schema
    finally:
        if schema_created:
            try:
                with database_engine.begin() as connection:
                    connection.exec_driver_sql(f"DROP SCHEMA {quote(schema)} CASCADE")
            except Exception:
                pytest.fail(
                    "Could not drop the isolated PostgreSQL test schema; "
                    "connection details are redacted.",
                    pytrace=False,
                )
        database_engine.dispose()


def _clear_db_schema(app, schema):
    with app.app_context():
        db.session.remove()
        engine = db.engine
        try:
            tables = [
                name
                for name in inspect(engine).get_table_names(schema=schema)
                if name != "alembic_version"
            ]
            if tables:
                quote = engine.dialect.identifier_preparer.quote
                qualified_tables = ", ".join(
                    f"{quote(schema)}.{quote(name)}" for name in tables
                )
                with engine.begin() as connection:
                    connection.exec_driver_sql(
                        f"TRUNCATE TABLE {qualified_tables}"
                    )
        except Exception:
            pytest.fail(
                "Could not clear data in the isolated PostgreSQL test schema; "
                "connection details are redacted.",
                pytrace=False,
            )


@pytest.fixture
def db_app(monkeypatch, db_schema, disable_local_dotenv):
    """Create an app bound to the session's isolated, migrated PostgreSQL schema."""
    monkeypatch.setenv("TEST_DATABASE_SCHEMA", db_schema)
    app = create_app("testing")
    ready = False
    try:
        _clear_db_schema(app, db_schema)
        ready = True
        yield app
    finally:
        try:
            if ready:
                _clear_db_schema(app, db_schema)
        finally:
            with app.app_context():
                db.session.remove()
                db.engine.dispose()


@pytest.fixture
def db_client(db_app):
    """Flask test client backed by the isolated PostgreSQL test schema."""
    return db_app.test_client()
