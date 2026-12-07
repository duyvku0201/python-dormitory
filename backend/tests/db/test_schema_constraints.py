"""Metadata contracts and PostgreSQL behavior tests for schema constraints."""

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKeyConstraint, Numeric, SmallInteger
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.exc import IntegrityError

from app.models import Base
from app.extensions import db
from app.models.account import UserAccount
from app.models.application import Application
from app.models.facility import Floor, Room, Zone
from app.models.invoice import Invoice, MeterReading
from app.models.period import StayPeriod
from app.models.student import Student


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


def _account(role="MANAGER"):
    account = UserAccount(
        id=uuid.uuid4(),
        email_normalized=f"{uuid.uuid4()}@example.com",
        password_hash="hashed",
        role=role,
        status="ACTIVE",
        is_deleted=False,
    )
    db.session.add(account)
    db.session.flush()
    return account


def _student(account):
    student = Student(
        id=uuid.uuid4(),
        user_id=account.id,
        student_code=f"S-{uuid.uuid4().hex[:8]}",
        cccd=f"{uuid.uuid4().int % 10**16:016d}",
        full_name="Constraint Test Student",
        date_of_birth=date(2000, 1, 1),
        gender="FEMALE",
        phone_number="000",
        address="Test address",
        faculty="Test faculty",
        class_name="Test class",
        academic_year="2026",
        is_deleted=False,
    )
    db.session.add(student)
    db.session.flush()
    return student


def _room():
    zone = Zone(
        id=uuid.uuid4(),
        code=f"Z-{uuid.uuid4().hex[:8]}",
        name="Constraint Test Zone",
        status="ACTIVE",
        is_deleted=False,
    )
    db.session.add(zone)
    db.session.flush()
    floor = Floor(
        id=uuid.uuid4(),
        zone_id=zone.id,
        code=f"F-{uuid.uuid4().hex[:8]}",
        name="Constraint Test Floor",
        status="ACTIVE",
        is_deleted=False,
    )
    db.session.add(floor)
    db.session.flush()
    room = Room(
        id=uuid.uuid4(),
        floor_id=floor.id,
        code=f"R-{uuid.uuid4().hex[:8]}",
        capacity=4,
        operational_status="ACTIVE",
        version_id=1,
        is_deleted=False,
    )
    db.session.add(room)
    db.session.flush()
    return room


def _period(created_by):
    today = date.today()
    period = StayPeriod(
        id=uuid.uuid4(),
        name=f"Constraint Test Period {uuid.uuid4().hex[:8]}",
        starts_on=today,
        ends_on=today + timedelta(days=30),
        status="OPEN",
        room_total_price=Decimal("1000.00"),
        water_fee_per_student=Decimal("90.00"),
        created_by=created_by,
    )
    db.session.add(period)
    db.session.flush()
    return period


def _invoice(*, student_id=None, room_id=None, invoice_type="RENT", status="UNPAID"):
    today = date.today()
    invoice = Invoice(
        id=uuid.uuid4(),
        student_id=student_id,
        room_id=room_id,
        type=invoice_type,
        period_start=today,
        period_end=today + timedelta(days=30),
        billing_month=today.replace(day=1),
        amount=Decimal("100.00"),
        status=status,
        due_at=datetime.now(timezone.utc) + timedelta(days=30),
    )
    db.session.add(invoice)
    db.session.flush()
    return invoice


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


def test_postgres_rejects_room_capacity_outside_supported_values(db_app):
    with db_app.app_context():
        room = _room()
        db.session.commit()

        invalid_room = Room(
            id=uuid.uuid4(),
            floor_id=room.floor_id,
            code=f"R-{uuid.uuid4().hex[:8]}",
            capacity=5,
            operational_status="ACTIVE",
            version_id=1,
            is_deleted=False,
        )
        db.session.add(invalid_room)
        with pytest.raises(IntegrityError) as error:
            db.session.flush()
        assert error.value.orig.diag.constraint_name == "ck_rooms_capacity"
        db.session.rollback()


def test_postgres_active_application_index_allows_rejected_reapplication(db_app):
    with db_app.app_context():
        account = _account("STUDENT")
        student = _student(account)
        period = _period(account.id)
        db.session.commit()

        active = Application(
            id=uuid.uuid4(),
            student_id=student.id,
            stay_period_id=period.id,
            desired_capacity=4,
            status="PENDING",
            version_id=1,
        )
        db.session.add(active)
        db.session.commit()

        duplicate_active = Application(
            id=uuid.uuid4(),
            student_id=student.id,
            stay_period_id=period.id,
            desired_capacity=6,
            status="UNDER_REVIEW",
            version_id=1,
        )
        db.session.add(duplicate_active)
        with pytest.raises(IntegrityError) as error:
            db.session.flush()
        assert error.value.orig.diag.constraint_name == "uq_applications_active_student_period"
        db.session.rollback()

        rejected = Application(
            id=uuid.uuid4(),
            student_id=student.id,
            stay_period_id=period.id,
            desired_capacity=4,
            status="REJECTED",
            rejection_reason="Previous application was declined",
            version_id=1,
        )
        db.session.add(rejected)
        db.session.commit()
        statuses = {
            status
            for (status,) in db.session.query(Application.status)
            .filter_by(student_id=student.id, stay_period_id=period.id)
            .all()
        }
        assert statuses == {"PENDING", "REJECTED"}


def test_postgres_rejects_invalid_invoice_owner_and_payment_state(db_app):
    with db_app.app_context():
        account = _account("STUDENT")
        student = _student(account)
        room = _room()
        db.session.commit()

        invalid_owner_invoice = Invoice(
            id=uuid.uuid4(),
            student_id=student.id,
            room_id=room.id,
            type="RENT",
            period_start=date.today(),
            period_end=date.today() + timedelta(days=30),
            amount=Decimal("100.00"),
            status="UNPAID",
            due_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        db.session.add(invalid_owner_invoice)
        with pytest.raises(IntegrityError) as error:
            db.session.flush()
        assert error.value.orig.diag.constraint_name == "ck_invoices_single_owner"
        db.session.rollback()

        invalid_payment_state = Invoice(
            id=uuid.uuid4(),
            student_id=student.id,
            type="RENT",
            period_start=date.today(),
            period_end=date.today() + timedelta(days=30),
            amount=Decimal("100.00"),
            status="PAID",
            due_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        db.session.add(invalid_payment_state)
        with pytest.raises(IntegrityError) as error:
            db.session.flush()
        assert error.value.orig.diag.constraint_name == "ck_invoices_paid_at_matches_status"
        db.session.rollback()


def test_postgres_rejects_meter_reading_below_start_value(db_app):
    with db_app.app_context():
        account = _account("MANAGER")
        room = _room()
        invoice = _invoice(room_id=room.id, invoice_type="ELECTRICITY")
        db.session.commit()

        reading = MeterReading(
            id=uuid.uuid4(),
            room_id=room.id,
            invoice_id=invoice.id,
            billing_month=date.today().replace(day=1),
            start_kwh=20,
            end_kwh=19,
            unit_price=Decimal("1.25"),
            recorded_by=account.id,
        )
        db.session.add(reading)
        with pytest.raises(IntegrityError) as error:
            db.session.flush()
        assert error.value.orig.diag.constraint_name == "ck_meter_readings_end_after_start"
        db.session.rollback()


def test_postgres_rejects_soft_delete_without_required_metadata(db_app):
    with db_app.app_context():
        zone = Zone(
            id=uuid.uuid4(),
            code=f"Z-{uuid.uuid4().hex[:8]}",
            name="Constraint Test Zone",
            status="ACTIVE",
            is_deleted=False,
        )
        db.session.add(zone)
        db.session.commit()

        zone.is_deleted = True
        with pytest.raises(IntegrityError) as error:
            db.session.flush()
        assert error.value.orig.diag.constraint_name == "ck_zones_soft_delete_metadata"
        db.session.rollback()
        assert db.session.get(Zone, zone.id).is_deleted is False


def test_postgres_restricts_deleting_account_referenced_by_student(db_app):
    with db_app.app_context():
        account = _account("STUDENT")
        student = _student(account)
        db.session.commit()

        db.session.delete(account)
        with pytest.raises(IntegrityError) as error:
            db.session.flush()
        assert error.value.orig.diag.constraint_name == "students_user_id_fkey"
        db.session.rollback()
        assert db.session.get(Student, student.id) is not None
        assert db.session.get(UserAccount, account.id) is not None
