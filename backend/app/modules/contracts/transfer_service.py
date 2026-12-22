"""Student transfer requests and atomic Manager decisions."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.extensions import db
from app.models.contract import Contract, ContractTransfer, RoomStay
from app.modules.auth.service import ConflictError
from app.modules.applications.allocation import RoomAllocator
from app.modules.contracts.repository import ContractRepository
from app.modules.facilities.repository import FacilityRepository
from app.modules.facilities.service import FacilityService
from app.security.permissions import (
    ROLE_ADMIN,
    ROLE_MANAGER,
    ROLE_STUDENT,
    require_owner_or_roles,
    require_roles,
)
from app.services.audit import record_audit_event
from app.services.financial_adjustments import create_financial_adjustment
from app.services.unit_of_work import assert_expected_version, bump_version
from app.services.versioning import build_snapshot, record_version


_MANAGER_ROLES = {ROLE_ADMIN, ROLE_MANAGER}


class TransferService:
    """Create persisted transfer requests and approve/reject them atomically."""

    def __init__(
        self,
        repo: ContractRepository | None = None,
        facility_repo: FacilityRepository | None = None,
        session: Any | None = None,
    ) -> None:
        self.session = session if session is not None else db.session
        self.repo = repo if repo is not None else ContractRepository(session=self.session)
        self.facility_repo = (
            facility_repo
            if facility_repo is not None
            else FacilityRepository(session=self.session)
        )
        self.allocator = RoomAllocator(self.facility_repo)

    @staticmethod
    def _reason(reason: str | None) -> str:
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason is required")
        return reason.strip()

    def list_transfers(
        self,
        *,
        actor: dict[str, Any] | None,
        status: str = "PENDING",
        page: int = 1,
        page_size: int = 100,
    ) -> tuple[list[ContractTransfer], int]:
        require_roles(actor, _MANAGER_ROLES)
        status = status.strip().upper()
        if status not in {"PENDING", "APPROVED", "REJECTED"}:
            raise ValueError("Unsupported transfer status")
        if page < 1 or not 1 <= page_size <= 100:
            raise ValueError("page must be positive and page_size must be between 1 and 100")
        return self.repo.list_transfers(status=status, page=page, page_size=page_size)

    def list_target_rooms(
        self, *, actor: dict[str, Any] | None, contract_id: Any,
        page: int | None = None, page_size: int = 20,
    ) -> list[dict[str, Any]] | tuple[list[dict[str, Any]], int]:
        verified = require_roles(actor, {ROLE_STUDENT})
        try:
            contract_id = uuid.UUID(str(contract_id))
        except (TypeError, ValueError) as error:
            raise ValueError("contract_id must be a valid UUID") from error
        contract = self.repo.get_contract(contract_id)
        if contract is None:
            raise LookupError("Contract not found")
        student = self.repo.get_student(contract.student_id)
        if student is None or student.is_deleted:
            raise LookupError("Student not found")
        require_owner_or_roles(verified, student.user_id, _MANAGER_ROLES)
        if contract.status != "ACTIVE":
            raise ConflictError("Only active contracts can request a transfer")
        if page is not None:
            if page < 1 or not 1 <= page_size <= 100:
                raise ValueError("page must be positive and page_size must be between 1 and 100")
            rows, total = self.facility_repo.list_eligible_room_page(
                student_gender=student.gender,
                page=page,
                page_size=page_size,
                exclude_room_id=contract.current_room_id,
            )
            return [
                {
                    "id": str(room.id), "code": room.code, "capacity": room.capacity,
                    "floor": floor.code, "zone": zone.code,
                }
                for room, floor, zone in rows
            ], total
        facilities = FacilityService(repo=self.facility_repo, session=self.session)
        options = []
        for room, floor, zone in self.facility_repo.list_room_hierarchies_for_allocation():
            if room.id == contract.current_room_id:
                continue
            if facilities.is_room_eligible(room_id=room.id, student_gender=student.gender):
                options.append({
                    "id": str(room.id), "code": room.code, "capacity": room.capacity,
                    "floor": floor.code, "zone": zone.code,
                })
        return sorted(options, key=lambda item: (item["zone"], item["floor"], item["code"]))

    def contract_versions(self, transfers: list[ContractTransfer]) -> dict[Any, int]:
        contract_ids = {transfer.contract_id for transfer in transfers}
        if not contract_ids:
            return {}
        return dict(
            self.session.query(Contract.id, Contract.version_id)
            .filter(Contract.id.in_(contract_ids))
            .all()
        )

    def request_transfer(
        self,
        *,
        actor: dict[str, Any] | None,
        contract_id: Any,
        target_room_id: Any,
        expected_version: int,
        reason: str,
    ) -> ContractTransfer:
        verified = require_roles(actor, {ROLE_STUDENT})
        reason = self._reason(reason)
        contract = self.repo.get_contract_for_update(contract_id)
        if contract is None:
            raise LookupError("Contract not found")
        assert_expected_version(contract, expected_version)
        student = self.repo.get_student(contract.student_id)
        if student is None or student.is_deleted:
            raise LookupError("Student not found")
        require_owner_or_roles(verified, student.user_id, _MANAGER_ROLES)
        if contract.status != "ACTIVE":
            raise ConflictError("Only active contracts can request a transfer")
        room_stay = self.repo.get_active_room_stay_for_update(contract.id)
        if room_stay is None or room_stay.room_id != contract.current_room_id:
            raise ConflictError("Contract has no matching active room assignment")
        if target_room_id == contract.current_room_id:
            raise ValueError("target_room_id must differ from the current room")
        if self.repo.has_pending_transfer(contract.id):
            raise ConflictError("A transfer request is already pending")
        hierarchy = self.facility_repo.get_room_hierarchy(target_room_id)
        if hierarchy is None:
            raise LookupError("Target room not found")
        room, floor, zone = hierarchy
        if (
            room.is_deleted
            or room.operational_status != "ACTIVE"
            or floor.is_deleted
            or floor.status != "ACTIVE"
            or zone.is_deleted
            or zone.status != "ACTIVE"
        ):
            raise ConflictError("Target room is not active")
        if not FacilityService.is_gender_eligible(room, floor, zone, student.gender):
            raise ConflictError("Target room is not eligible for the student's gender")

        transfer = ContractTransfer(
            id=uuid.uuid4(),
            contract_id=contract.id,
            from_room_id=contract.current_room_id,
            to_room_id=room.id,
            requested_by=verified["id"],
            status="PENDING",
            reason=reason,
        )
        self.repo.save_transfer(transfer)
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="TRANSFER_REQUEST",
            entity_type="CONTRACT",
            record_id=contract.id,
            reason=reason,
            change_details={
                "transfer_id": str(transfer.id),
                "from_room_id": str(contract.current_room_id),
                "to_room_id": str(room.id),
            },
        )
        return transfer

    def approve_transfer(
        self,
        *,
        actor: dict[str, Any] | None,
        transfer_id: Any,
        expected_version: int,
        reason: str,
    ) -> tuple[ContractTransfer, Any, Any]:
        verified = require_roles(actor, _MANAGER_ROLES)
        reason = self._reason(reason)
        transfer = self.repo.get_transfer_for_update(transfer_id)
        if transfer is None:
            raise LookupError("Transfer request not found")
        if transfer.status != "PENDING":
            raise ConflictError("Transfer request is no longer pending")
        contract = self.repo.get_contract_for_update(transfer.contract_id)
        if contract is None:
            raise LookupError("Contract not found")
        assert_expected_version(contract, expected_version)
        if contract.status != "ACTIVE" or contract.current_room_id != transfer.from_room_id:
            raise ConflictError("Contract no longer matches the transfer request")
        room_stay = self.repo.get_active_room_stay_for_update(contract.id)
        if room_stay is None or room_stay.room_id != contract.current_room_id:
            raise ConflictError("Contract has no matching active room assignment")
        student = self.repo.get_student(contract.student_id)
        if student is None or student.is_deleted:
            raise LookupError("Student not found")
        period = self.repo.get_period(contract.stay_period_id)
        if period is None:
            raise LookupError("Stay period not found")
        effective_on = date.today()
        if effective_on >= period.ends_on:
            raise ConflictError("Cannot transfer on or after the stay period end")
        if effective_on <= room_stay.starts_on:
            raise ConflictError("Transfer effective date must follow the current stay start")

        old_hierarchy = self.facility_repo.get_room_hierarchy(contract.current_room_id)
        if old_hierarchy is None:
            raise LookupError("Current room not found")
        old_room, _old_floor, _old_zone = old_hierarchy
        target_room = self.allocator.lock_room(
            room_id=transfer.to_room_id,
            student_gender=student.gender,
        )
        total_days = (period.ends_on - contract.starts_on).days
        remaining_days = (period.ends_on - effective_on).days
        if total_days <= 0:
            raise ConflictError("Contract has an invalid stay-period duration")
        per_student_difference = period.room_total_price * (
            Decimal(1) / Decimal(target_room.capacity)
            - Decimal(1) / Decimal(old_room.capacity)
        )
        adjustment_amount = (
            per_student_difference * Decimal(remaining_days) / Decimal(total_days)
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        previous_version = contract.version_id
        bump_version(contract, expected_version)
        contract.current_room_id = target_room.id
        room_stay.status = "ENDED"
        room_stay.ends_on = effective_on
        room_stay.ended_by = verified["id"]
        self.session.flush()
        new_room_stay = RoomStay(
            id=uuid.uuid4(),
            contract_id=contract.id,
            room_id=target_room.id,
            status="OCCUPIED",
            starts_on=effective_on,
            ends_on=None,
            created_by=verified["id"],
        )
        transfer.status = "APPROVED"
        transfer.decision_reason = reason
        transfer.decided_by = verified["id"]
        transfer.decided_at = datetime.now(timezone.utc)
        self.repo.save_contract(contract)
        self.repo.save_room_stay(new_room_stay)
        self.repo.save_transfer(transfer)
        record_version(
            session=self.session,
            entity_type="CONTRACT",
            entity_id=contract.id,
            version_no=contract.version_id,
            snapshot=build_snapshot(contract),
            actor_id=verified["id"],
            reason=reason,
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="TRANSFER",
            entity_type="CONTRACT",
            record_id=contract.id,
            previous_version=previous_version,
            new_version=contract.version_id,
            reason=reason,
            change_details={
                "from_room_id": str(transfer.from_room_id),
                "to_room_id": str(transfer.to_room_id),
                "effective_on": effective_on.isoformat(),
            },
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="END",
            entity_type="ROOM_STAY",
            record_id=room_stay.id,
            reason=reason,
            change_details={"ends_on": effective_on.isoformat()},
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="CREATE",
            entity_type="ROOM_STAY",
            record_id=new_room_stay.id,
            reason=reason,
            change_details={"starts_on": effective_on.isoformat()},
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="APPROVE_TRANSFER",
            entity_type="CONTRACT_TRANSFER",
            record_id=transfer.id,
            reason=reason,
        )
        adjustment = None
        if adjustment_amount:
            adjustment = create_financial_adjustment(
                session=self.session,
                contract_id=contract.id,
                actor_id=verified["id"],
                kind="CHARGE" if adjustment_amount > 0 else "REFUND",
                amount=abs(adjustment_amount),
                reason=reason,
            )
        return transfer, contract, adjustment

    def reject_transfer(
        self,
        *,
        actor: dict[str, Any] | None,
        transfer_id: Any,
        expected_version: int,
        reason: str,
    ) -> ContractTransfer:
        verified = require_roles(actor, _MANAGER_ROLES)
        reason = self._reason(reason)
        transfer = self.repo.get_transfer_for_update(transfer_id)
        if transfer is None:
            raise LookupError("Transfer request not found")
        if transfer.status != "PENDING":
            raise ConflictError("Transfer request is no longer pending")
        contract = self.repo.get_contract_for_update(transfer.contract_id)
        if contract is None:
            raise LookupError("Contract not found")
        assert_expected_version(contract, expected_version)
        transfer.status = "REJECTED"
        transfer.decision_reason = reason
        transfer.decided_by = verified["id"]
        transfer.decided_at = datetime.now(timezone.utc)
        self.repo.save_transfer(transfer)
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="REJECT_TRANSFER",
            entity_type="CONTRACT_TRANSFER",
            record_id=transfer.id,
            reason=reason,
        )
        return transfer
