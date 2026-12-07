from uuid import uuid4

import pytest
from sqlalchemy import inspect, text

from app.extensions import db
from conftest import _clear_db_schema


def test_db_fixtures_use_isolated_migrated_postgres_schema(db_app, db_schema):
    with db_app.app_context():
        database, schema = db.session.execute(
            text("SELECT current_database(), current_schema()")
        ).one()
        tables = set(inspect(db.engine).get_table_names(schema=db_schema))

    assert database == "dormitory_test"
    assert schema == db_schema
    assert "contract_transfers" in tables


def test_clear_db_schema_does_not_truncate_external_foreign_key_dependents(
    db_app, db_schema
):
    with db_app.app_context():
        engine = db.engine
        quote = engine.dialect.identifier_preparer.quote
        external_schema = f"pytest_external_{uuid4().hex}"
        external_table = f"{quote(external_schema)}.{quote('dependent_rows')}"
        schema_created = False

        try:
            with engine.begin() as connection:
                connection.exec_driver_sql(
                    f"CREATE SCHEMA {quote(external_schema)}"
                )
            schema_created = True

            parent_id = uuid4()
            with engine.begin() as connection:
                connection.exec_driver_sql(
                    f"""
                    CREATE TABLE {external_table} (
                        id INTEGER PRIMARY KEY,
                        user_id UUID NOT NULL REFERENCES
                            {quote(db_schema)}.{quote('user_accounts')} (id)
                    )
                    """
                )
                connection.execute(
                    text(
                        f"""
                        INSERT INTO {quote(db_schema)}.user_accounts
                            (email_normalized, password_hash, role, status, id)
                        VALUES
                            (:email, :password_hash, :role, :status, :id)
                        """
                    ),
                    {
                        "email": f"{parent_id}@example.test",
                        "password_hash": "test",
                        "role": "STUDENT",
                        "status": "ACTIVE",
                        "id": parent_id,
                    },
                )
                connection.execute(
                    text(
                        f"INSERT INTO {external_table} (id, user_id) "
                        "VALUES (:id, :user_id)"
                    ),
                    {"id": 1, "user_id": parent_id},
                )

            cleanup_error = None
            try:
                _clear_db_schema(db_app, db_schema)
            except pytest.fail.Exception as error:
                cleanup_error = str(error)

            with engine.connect() as connection:
                dependent_count = connection.exec_driver_sql(
                    f"SELECT count(*) FROM {external_table}"
                ).scalar_one()
            assert dependent_count == 1
            assert cleanup_error is not None
            assert (
                "Could not clear data in the isolated PostgreSQL test schema"
                in cleanup_error
            )
        finally:
            if schema_created:
                with engine.begin() as connection:
                    connection.exec_driver_sql(
                        f"DROP SCHEMA {quote(external_schema)} CASCADE"
                    )
