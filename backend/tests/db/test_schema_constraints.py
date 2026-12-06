"""Database metadata contracts for the initial PostgreSQL schema."""

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKeyConstraint, Numeric, SmallInteger
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.models import Base


EXPECTED_TABLES = {
    "user_accounts",
    "students",
    "zones",
    "floors",
    "rooms",
    "stay_periods",
    "electricity_tariffs",
    "applications",
    "contracts",
    "contract_transfers",
    "room_stays",
    "invoices",
    "meter_readings",
    "payment_events",
    "financial_adjustments",
    "bill_residents",
    "registration_restrictions",
    "incidents",
    "incident_events",
    "announcements",
    "announcement_reads",
    "entity_versions",
    "audit_events",
}


def test_schema_contains_all_erd_tables():
    assert set(Base.metadata.tables) == EXPECTED_TABLES


def test_contract_transfer_requests_have_dedicated_persistence():
    table = Base.metadata.tables["contract_transfers"]
    checks = [str(item.sqltext) for item in table.constraints if isinstance(item, CheckConstraint)]
    assert any("PENDING" in check and "APPROVED" in check and "REJECTED" in check for check in checks)
    assert any(
        {column.name for column in index.columns} == {"contract_id"}
        and index.unique
        and index.dialect_options["postgresql"].get("where") is not None
        for index in table.indexes
    )


def test_contract_transfer_foreign_keys_are_declared_once_per_column():
    table = Base.metadata.tables["contract_transfers"]

    for column_name in ("contract_id", "from_room_id", "to_room_id"):
        matching = [
            constraint
            for constraint in table.foreign_key_constraints
            if {column.name for column in constraint.columns} == {column_name}
        ]
        assert len(matching) == 1


def test_primary_keys_are_postgresql_uuids_and_foreign_keys_restrict_deletes():
    for table in Base.metadata.tables.values():
        primary_key = next(iter(table.primary_key.columns))
        assert isinstance(primary_key.type, UUID)
        for constraint in table.constraints:
            if isinstance(constraint, ForeignKeyConstraint):
                assert all(foreign_key.ondelete == "RESTRICT" for foreign_key in constraint.elements)


def test_room_capacity_and_active_application_constraints_are_database_enforced():
    rooms = Base.metadata.tables["rooms"]
    capacity_checks = [str(item.sqltext) for item in rooms.constraints if isinstance(item, CheckConstraint)]
    assert any("capacity" in check and "4" in check and "6" in check and "8" in check for check in capacity_checks)

    applications = Base.metadata.tables["applications"]
    active_application_indexes = [index for index in applications.indexes if index.unique]
    assert any(
        {column.name for column in index.columns} == {"student_id", "stay_period_id"}
        and index.dialect_options["postgresql"].get("where") is not None
        for index in active_application_indexes
    )


def test_billing_constraints_cover_owner_payment_meter_and_electricity_uniqueness():
    invoices = Base.metadata.tables["invoices"]
    invoice_checks = [str(item.sqltext) for item in invoices.constraints if isinstance(item, CheckConstraint)]
    assert any("student_id" in check and "room_id" in check for check in invoice_checks)
    assert any("ELECTRICITY" in check and "student_id" in check for check in invoice_checks)
    assert any("paid_at" in check and "status" in check for check in invoice_checks)
    assert any(
        {column.name for column in constraint.columns} == {"room_id", "billing_month", "type"}
        for constraint in invoices.constraints
        if hasattr(constraint, "columns") and constraint.__class__.__name__ == "UniqueConstraint"
    )

    readings = Base.metadata.tables["meter_readings"]
    reading_checks = [str(item.sqltext) for item in readings.constraints if isinstance(item, CheckConstraint)]
    assert any("end_kwh" in check and "start_kwh" in check for check in reading_checks)


def test_version_and_money_history_types_match_design():
    versions = Base.metadata.tables["entity_versions"]
    assert isinstance(versions.c.snapshot_json.type, JSONB)
    assert isinstance(versions.c.snapshot_schema_version.type, SmallInteger)
    assert any(
        {column.name for column in constraint.columns} == {"entity_type", "entity_id", "version_no"}
        for constraint in versions.constraints
        if hasattr(constraint, "columns") and constraint.__class__.__name__ == "UniqueConstraint"
    )

    for table in Base.metadata.tables.values():
        for column in table.columns:
            if column.name.endswith("_at") or column.name in {"created_at", "updated_at", "occurred_at", "read_at"}:
                if isinstance(column.type, DateTime):
                    assert column.type.timezone
            if isinstance(column.type, Numeric):
                assert (column.type.precision, column.type.scale) == (12, 2)


def test_meter_readings_use_bigint_and_history_actors_reference_accounts():
    readings = Base.metadata.tables["meter_readings"]
    assert isinstance(readings.c.start_kwh.type, BigInteger)
    assert isinstance(readings.c.end_kwh.type, BigInteger)

    for table_name in ("entity_versions", "audit_events"):
        table = Base.metadata.tables[table_name]
        actor_foreign_keys = [
            foreign_key
            for constraint in table.constraints
            if isinstance(constraint, ForeignKeyConstraint)
            for foreign_key in constraint.elements
            if foreign_key.parent.name == "actor_id"
        ]
        assert len(actor_foreign_keys) == 1
        assert actor_foreign_keys[0].target_fullname == "user_accounts.id"


def test_room_and_application_filter_indexes_match_query_paths():
    rooms = Base.metadata.tables["rooms"]
    assert any(
        {column.name for column in index.columns} == {"operational_status"}
        for index in rooms.indexes
    )
    applications = Base.metadata.tables["applications"]
    assert any(
        {column.name for column in index.columns} == {"stay_period_id", "status"}
        for index in applications.indexes
    )


def test_student_identifiers_are_unique_and_versioned_entities_have_positive_versions():
    students = Base.metadata.tables["students"]
    unique_columns = {
        tuple(column.name for column in constraint.columns)
        for constraint in students.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    }
    assert {("student_code",), ("cccd",), ("user_id",)} <= unique_columns

    for table_name in ("students", "rooms", "applications", "contracts", "invoices"):
        table = Base.metadata.tables[table_name]
        assert "version_id" in table.c
        assert table.c.version_id.nullable is False


def test_soft_delete_metadata_is_consistent_on_reusable_entities():
    expected = "is_deleted = false"
    for table_name in ("user_accounts", "students", "zones", "floors", "rooms"):
        table = Base.metadata.tables[table_name]
        checks = [str(item.sqltext) for item in table.constraints if isinstance(item, CheckConstraint)]
        assert any(
            expected in check and "deleted_at" in check and "deleted_by" in check
            for check in checks
        )
