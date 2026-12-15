"""Persistence queries for contract lifecycle operations."""

from __future__ import annotations

from datetime import date
from typing import Any

from app.extensions import db
from app.models.application import Application
from app.models.contract import Contract, ContractTransfer, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.invoice import Invoice, MeterReading
from app.models.period import StayPeriod
from app.models.student import Student


class ContractRepository:
    """Data access for contracts, transfers, room stays, and invoices."""

    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    def get_contract(self, contract_id: Any) -> Contract | None:
        return self.session.get(Contract, contract_id)

    def list_contracts(
        self, *, user_id: Any | None, status: str | None, page: int, page_size: int
    ) -> tuple[list[tuple[Contract, Room, Floor, Zone, bool]], int]:
        pending_transfer = self.session.query(ContractTransfer.id).filter(
            ContractTransfer.contract_id == Contract.id,
            ContractTransfer.status == "PENDING",
        ).exists()
        query = (
            self.session.query(Contract, Room, Floor, Zone, pending_transfer)
            .join(Room, Contract.current_room_id == Room.id)
            .join(Floor, Room.floor_id == Floor.id)
            .join(Zone, Floor.zone_id == Zone.id)
        )
        if user_id is not None:
            query = query.join(Student, Contract.student_id == Student.id).filter(
                Student.user_id == user_id, Student.is_deleted.is_(False)
            )
        if status:
            query = query.filter(Contract.status == status)
        total = query.count()
        items = query.order_by(Contract.starts_on.desc(), Contract.id).offset(
            (page - 1) * page_size
        ).limit(page_size).all()
        return items, total

    def get_contract_for_update(self, contract_id: Any) -> Contract | None:
        return (
            self.session.query(Contract)
            .filter(Contract.id == contract_id)
            .with_for_update()
            .first()
        )

    def save_contract(self, contract: Contract) -> Contract:
        self.session.add(contract)
        return contract

    def get_transfer_for_update(self, transfer_id: Any) -> ContractTransfer | None:
        return (
            self.session.query(ContractTransfer)
            .filter(ContractTransfer.id == transfer_id)
            .with_for_update()
            .first()
        )

    def has_pending_transfer(self, contract_id: Any) -> bool:
        return (
            self.session.query(ContractTransfer.id)
            .filter(
                ContractTransfer.contract_id == contract_id,
                ContractTransfer.status == "PENDING",
            )
            .first()
            is not None
        )

    def list_transfers(
        self, *, status: str, page: int = 1, page_size: int = 100
    ) -> tuple[list[ContractTransfer], int]:
        query = self.session.query(ContractTransfer).filter(ContractTransfer.status == status)
        total = query.count()
        items = (
            query.order_by(ContractTransfer.created_at, ContractTransfer.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return items, total

    def save_transfer(self, transfer: ContractTransfer) -> ContractTransfer:
        self.session.add(transfer)
        return transfer

    def get_student(self, student_id: Any) -> Student | None:
        return self.session.get(Student, student_id)

    def get_period(self, period_id: Any) -> StayPeriod | None:
        return self.session.get(StayPeriod, period_id)

    def get_application_for_update(self, application_id: Any) -> Application | None:
        return (
            self.session.query(Application)
            .filter(Application.id == application_id)
            .with_for_update()
            .first()
        )

    def save_application(self, application: Application) -> Application:
        self.session.add(application)
        return application

    def get_active_room_stay_for_update(self, contract_id: Any) -> RoomStay | None:
        return (
            self.session.query(RoomStay)
            .filter(
                RoomStay.contract_id == contract_id,
                RoomStay.status.in_(("RESERVED", "OCCUPIED")),
            )
            .with_for_update()
            .first()
        )

    def save_room_stay(self, room_stay: RoomStay) -> RoomStay:
        self.session.add(room_stay)
        return room_stay

    def list_contract_invoices(self, contract_id: Any) -> list[Invoice]:
        return (
            self.session.query(Invoice)
            .filter(Invoice.contract_id == contract_id)
            .order_by(Invoice.period_start, Invoice.type, Invoice.created_at)
            .with_for_update()
            .all()
        )

    def get_latest_meter_reading(
        self,
        room_id: Any,
        through_billing_month: date,
    ) -> MeterReading | None:
        return (
            self.session.query(MeterReading)
            .filter(
                MeterReading.room_id == room_id,
                MeterReading.billing_month <= through_billing_month,
            )
            .order_by(MeterReading.billing_month.desc())
            .first()
        )

    def save_invoice(self, invoice: Invoice) -> Invoice:
        self.session.add(invoice)
        return invoice
