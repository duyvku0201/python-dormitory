"""Facility management, room eligibility, and guarded soft deletion."""

from __future__ import annotations

import uuid
from typing import Any

from app.extensions import db
from app.models.facility import Floor, Room, Zone
from app.modules.auth.service import ConflictError
from app.modules.facilities.repository import FacilityRepository
from app.modules.facilities.schemas import (
    serialize_floor,
    serialize_room,
    serialize_zone,
    validate_floor_payload,
    validate_room_payload,
    validate_zone_payload,
)
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, require_roles
from app.services.audit import record_audit_event
from app.services.restore import RestoreError, restore_entity
from app.services.soft_delete import SoftDeleteError, soft_delete_entity
from app.services.unit_of_work import bump_version
from app.services.versioning import build_snapshot, record_version


_FACILITY_ROLES = {ROLE_ADMIN, ROLE_MANAGER}


class FacilityService:
    """Business rules for zones, floors, rooms, and room availability."""

    def __init__(
        self,
        repo: FacilityRepository | None = None,
        session: Any | None = None,
    ) -> None:
        self.session = session if session is not None else db.session
        self.repo = repo if repo is not None else FacilityRepository(session=self.session)

    @staticmethod
    def _actor(actor: dict[str, Any] | None) -> dict[str, Any]:
        return require_roles(actor, _FACILITY_ROLES)

    @staticmethod
    def _reason(reason: str | None) -> str:
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason is required for facility changes")
        return reason.strip()

    @staticmethod
    def _active_zone(zone: Zone | None) -> bool:
        return zone is not None and not zone.is_deleted and zone.status == "ACTIVE"

    @classmethod
    def _active_floor(cls, floor: Floor | None, zone: Zone | None) -> bool:
        return floor is not None and not floor.is_deleted and floor.status == "ACTIVE" and cls._active_zone(zone)

    @staticmethod
    def _require_resource(resource: Any | None, label: str) -> Any:
        if resource is None or resource.is_deleted:
            raise LookupError(f"{label} not found")
        return resource

    def _audit(
        self,
        *,
        actor_id: Any,
        action: str,
        entity_type: str,
        entity_id: Any,
        previous_version: int | None = None,
        new_version: int | None = None,
        reason: str | None = None,
    ) -> None:
        record_audit_event(
            session=self.session,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            record_id=entity_id,
            previous_version=previous_version,
            new_version=new_version,
            reason=reason,
        )

    def _ensure_gender_compatible(self, room_id: Any, designation: str | None) -> None:
        genders = self.repo.list_active_stay_genders(room_id)
        normalized = [
            gender.strip().upper()
            for gender in genders
            if isinstance(gender, str) and gender.strip()
        ]
        unique_genders = set(normalized)
        if len(normalized) != len(genders) or len(unique_genders) > 1:
            raise ConflictError("Gender designation conflicts with current room residents")
        if designation is not None and any(gender != designation.strip().upper() for gender in unique_genders):
            raise ConflictError("Gender designation conflicts with current room residents")

    def create_zone(self, *, actor: dict[str, Any] | None, data: dict[str, Any]) -> Zone:
        verified = self._actor(actor)
        values = validate_zone_payload(data)
        if self.repo.get_zone_by_code(values["code"]) is not None:
            raise ConflictError("Zone code already exists")
        zone = Zone(id=uuid.uuid4(), **values, is_deleted=False)
        self.repo.save_zone(zone)
        self._audit(
            actor_id=verified["id"],
            action="CREATE",
            entity_type="ZONE",
            entity_id=zone.id,
        )
        return zone

    def list_zones(
        self,
        *,
        actor: dict[str, Any] | None,
        search: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Zone], int]:
        self._actor(actor)
        if status is not None:
            status = status.strip().upper()
            if status not in {"ACTIVE", "INACTIVE"}:
                raise ValueError("status must be ACTIVE or INACTIVE")
        return self.repo.list_zones(
            search=search, status=status, page=page, page_size=page_size
        )

    def get_zone(self, *, actor: dict[str, Any] | None, zone_id: Any) -> Zone:
        self._actor(actor)
        return self._require_resource(self.repo.get_zone(zone_id), "Zone")

    def update_zone(
        self,
        *,
        actor: dict[str, Any] | None,
        zone_id: Any,
        data: dict[str, Any],
        reason: str | None = None,
    ) -> Zone:
        verified = self._actor(actor)
        reason = self._reason(reason)
        zone = self._require_resource(self.repo.get_zone(zone_id), "Zone")
        values = validate_zone_payload(data, partial=True)
        if "code" in values:
            existing = self.repo.get_zone_by_code(values["code"])
            if existing is not None and existing.id != zone.id:
                raise ConflictError("Zone code already exists")
        if {"gender_designation", "status"} & values.keys():
            for room, floor, _child_zone in self.repo.list_room_hierarchies_for_update(
                zone_id=zone.id
            ):
                if "gender_designation" in values:
                    designation = (
                        room.gender_designation
                        or floor.gender_designation
                        or values["gender_designation"]
                    )
                    self._ensure_gender_compatible(room.id, designation)
        for field, value in values.items():
            setattr(zone, field, value)
        self._audit(
            actor_id=verified["id"],
            action="UPDATE",
            entity_type="ZONE",
            entity_id=zone.id,
            reason=reason,
        )
        return zone

    def delete_zone(
        self,
        *,
        actor: dict[str, Any] | None,
        zone_id: Any,
        reason: str | None = None,
    ) -> Zone:
        verified = self._actor(actor)
        reason = self._reason(reason)
        zone = self.repo.get_zone(zone_id)
        if zone is None:
            raise LookupError("Zone not found")
        return soft_delete_entity(
            session=self.session,
            entity=zone,
            entity_type="ZONE",
            actor_id=verified["id"],
            expected_version=1,
            reason=reason,
            has_active_children=self.repo.has_active_floors(zone.id),
            children_error="Cannot delete zone with active floors",
        )

    def restore_zone(
        self,
        *,
        actor: dict[str, Any] | None,
        zone_id: Any,
        reason: str | None = None,
    ) -> Zone:
        verified = self._actor(actor)
        reason = self._reason(reason)
        zone = self.repo.get_zone(zone_id)
        if zone is None:
            raise LookupError("Zone not found")
        duplicate = self.repo.get_zone_by_code(zone.code)
        return restore_entity(
            session=self.session,
            entity=zone,
            entity_type="ZONE",
            actor_id=verified["id"],
            expected_version=1,
            reason=reason,
            has_unique_conflict=duplicate is not None and duplicate.id != zone.id,
        )

    def create_floor(
        self,
        *,
        actor: dict[str, Any] | None,
        zone_id: Any,
        data: dict[str, Any],
    ) -> Floor:
        verified = self._actor(actor)
        zone = self._require_resource(self.repo.get_zone(zone_id), "Zone")
        if zone.status != "ACTIVE":
            raise ConflictError("Cannot add a floor to an inactive zone")
        values = validate_floor_payload(data)
        if self.repo.get_floor_by_code(zone.id, values["code"]) is not None:
            raise ConflictError("Floor code already exists in this zone")
        floor = Floor(id=uuid.uuid4(), zone_id=zone.id, **values, is_deleted=False)
        self.repo.save_floor(floor)
        self._audit(
            actor_id=verified["id"],
            action="CREATE",
            entity_type="FLOOR",
            entity_id=floor.id,
        )
        return floor

    def list_floors(
        self,
        *,
        actor: dict[str, Any] | None,
        zone_id: Any | None = None,
        search: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Floor], int]:
        self._actor(actor)
        if zone_id is not None:
            self._require_resource(self.repo.get_zone(zone_id), "Zone")
        if status is not None:
            status = status.strip().upper()
            if status not in {"ACTIVE", "INACTIVE"}:
                raise ValueError("status must be ACTIVE or INACTIVE")
        return self.repo.list_floors(
            zone_id=zone_id,
            search=search,
            status=status,
            page=page,
            page_size=page_size,
        )

    def get_floor(self, *, actor: dict[str, Any] | None, floor_id: Any) -> Floor:
        self._actor(actor)
        return self._require_resource(self.repo.get_floor(floor_id), "Floor")

    def update_floor(
        self,
        *,
        actor: dict[str, Any] | None,
        floor_id: Any,
        data: dict[str, Any],
        reason: str | None = None,
    ) -> Floor:
        verified = self._actor(actor)
        reason = self._reason(reason)
        floor = self._require_resource(self.repo.get_floor(floor_id), "Floor")
        values = validate_floor_payload(data, partial=True)
        if "code" in values:
            existing = self.repo.get_floor_by_code(floor.zone_id, values["code"])
            if existing is not None and existing.id != floor.id:
                raise ConflictError("Floor code already exists in this zone")
        if {"gender_designation", "status"} & values.keys():
            zone = self.repo.get_zone(floor.zone_id)
            for room, _child_floor, _child_zone in self.repo.list_room_hierarchies_for_update(
                floor_id=floor.id
            ):
                if "gender_designation" in values:
                    designation = (
                        room.gender_designation
                        or values["gender_designation"]
                        or (zone.gender_designation if zone is not None else None)
                    )
                    self._ensure_gender_compatible(room.id, designation)
        for field, value in values.items():
            setattr(floor, field, value)
        self._audit(
            actor_id=verified["id"],
            action="UPDATE",
            entity_type="FLOOR",
            entity_id=floor.id,
            reason=reason,
        )
        return floor

    def delete_floor(
        self,
        *,
        actor: dict[str, Any] | None,
        floor_id: Any,
        reason: str | None = None,
    ) -> Floor:
        verified = self._actor(actor)
        reason = self._reason(reason)
        floor = self.repo.get_floor(floor_id)
        if floor is None:
            raise LookupError("Floor not found")
        return soft_delete_entity(
            session=self.session,
            entity=floor,
            entity_type="FLOOR",
            actor_id=verified["id"],
            expected_version=1,
            reason=reason,
            has_active_children=self.repo.has_active_rooms(floor.id),
            children_error="Cannot delete floor with active rooms",
        )

    def restore_floor(
        self,
        *,
        actor: dict[str, Any] | None,
        floor_id: Any,
        reason: str | None = None,
    ) -> Floor:
        verified = self._actor(actor)
        reason = self._reason(reason)
        floor = self.repo.get_floor(floor_id)
        if floor is None:
            raise LookupError("Floor not found")
        parent = self.repo.get_zone(floor.zone_id)
        duplicate = self.repo.get_floor_by_code(floor.zone_id, floor.code)
        return restore_entity(
            session=self.session,
            entity=floor,
            entity_type="FLOOR",
            actor_id=verified["id"],
            expected_version=1,
            reason=reason,
            has_unique_conflict=duplicate is not None and duplicate.id != floor.id,
            parent_is_deleted=not self._active_zone(parent),
        )

    def create_room(
        self,
        *,
        actor: dict[str, Any] | None,
        floor_id: Any,
        data: dict[str, Any],
    ) -> Room:
        verified = self._actor(actor)
        floor = self._require_resource(self.repo.get_floor(floor_id), "Floor")
        zone = self.repo.get_zone(floor.zone_id)
        if not self._active_floor(floor, zone):
            raise ConflictError("Cannot add a room to an inactive floor or zone")
        values = validate_room_payload(data)
        if self.repo.get_room_by_code(floor.id, values["code"]) is not None:
            raise ConflictError("Room code already exists on this floor")
        room = Room(
            id=uuid.uuid4(),
            floor_id=floor.id,
            **values,
            version_id=1,
            is_deleted=False,
        )
        self.repo.save_room(room)
        record_version(
            session=self.session,
            entity_type="ROOM",
            entity_id=room.id,
            version_no=1,
            snapshot=build_snapshot(room),
            actor_id=verified["id"],
            reason="create room",
        )
        self._audit(
            actor_id=verified["id"],
            action="CREATE",
            entity_type="ROOM",
            entity_id=room.id,
            new_version=1,
        )
        return room

    def list_rooms(
        self,
        *,
        actor: dict[str, Any] | None,
        floor_id: Any | None = None,
        zone_id: Any | None = None,
        search: str | None = None,
        capacity: int | None = None,
        operational_status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Room], int]:
        self._actor(actor)
        if capacity is not None and capacity not in {4, 6, 8}:
            raise ValueError("capacity must be one of 4, 6, or 8")
        if operational_status is not None:
            operational_status = operational_status.strip().upper()
            if operational_status not in {"ACTIVE", "MAINTENANCE", "INACTIVE"}:
                raise ValueError("operational_status must be ACTIVE, MAINTENANCE, or INACTIVE")
        if floor_id is not None:
            self._require_resource(self.repo.get_floor(floor_id), "Floor")
        if zone_id is not None:
            self._require_resource(self.repo.get_zone(zone_id), "Zone")
        return self.repo.list_rooms(
            floor_id=floor_id,
            zone_id=zone_id,
            search=search,
            capacity=capacity,
            operational_status=operational_status,
            page=page,
            page_size=page_size,
        )

    def get_room(self, *, actor: dict[str, Any] | None, room_id: Any) -> Room:
        self._actor(actor)
        return self._require_resource(self.repo.get_room(room_id), "Room")

    def get_room_details(
        self,
        *,
        actor: dict[str, Any] | None,
        room_id: Any,
    ) -> dict[str, Any]:
        room = self.get_room(actor=actor, room_id=room_id)
        hierarchy = self.repo.get_room_hierarchy(room.id)
        if hierarchy is None:
            raise LookupError("Room not found")
        _room, floor, zone = hierarchy
        parent_active = self._active_floor(floor, zone)
        occupancy = self.repo.count_active_stays(room.id)
        return {
            **serialize_room(room, occupancy=occupancy, parent_active=parent_active),
            "floor_code": floor.code,
            "zone_code": zone.code,
            "zone_name": zone.name,
        }

    @staticmethod
    def is_gender_eligible(room: Room, floor: Floor, zone: Zone, student_gender: str) -> bool:
        if not isinstance(student_gender, str) or not student_gender.strip():
            return False
        designation = room.gender_designation or floor.gender_designation or zone.gender_designation
        return designation is None or designation.strip().upper() == student_gender.strip().upper()

    def is_room_eligible(self, *, room_id: Any, student_gender: str) -> bool:
        hierarchy = self.repo.get_room_hierarchy(room_id)
        if hierarchy is None:
            return False
        room, floor, zone = hierarchy
        if (
            room.is_deleted
            or room.operational_status != "ACTIVE"
            or not self._active_floor(floor, zone)
        ):
            return False
        if self.repo.count_active_stays(room.id) >= room.capacity:
            return False
        if any(
            not isinstance(gender, str)
            or gender.strip().upper() != student_gender.strip().upper()
            for gender in self.repo.list_active_stay_genders(room.id)
        ):
            return False
        return self.is_gender_eligible(room, floor, zone, student_gender)

    def validate_room_changes(self, room: Room, data: dict[str, Any]) -> dict[str, Any]:
        self._require_resource(room, "Room")
        values = validate_room_payload(data, partial=True)
        if "code" in values:
            existing = self.repo.get_room_by_code(room.floor_id, values["code"])
            if existing is not None and existing.id != room.id:
                raise ConflictError("Room code already exists on this floor")
        occupancy = self.repo.count_active_stays(room.id)
        if "capacity" in values and occupancy > values["capacity"]:
            raise ConflictError("Room capacity cannot be below current occupancy")
        if "gender_designation" in values:
            hierarchy = self.repo.get_room_hierarchy(room.id)
            if hierarchy is None:
                raise LookupError("Room hierarchy not found")
            _room, floor, zone = hierarchy
            designation = (
                values["gender_designation"]
                or floor.gender_designation
                or zone.gender_designation
            )
            self._ensure_gender_compatible(room.id, designation)
        return values

    def update_room(
        self,
        *,
        actor: dict[str, Any] | None,
        room_id: Any,
        expected_version: int,
        data: dict[str, Any],
        reason: str | None = None,
    ) -> Room:
        verified = self._actor(actor)
        reason = self._reason(reason)
        room = self.repo.get_room_for_update(room_id)
        room = self._require_resource(room, "Room")
        values = self.validate_room_changes(room, data)

        previous_version = room.version_id
        new_version = bump_version(room, expected_version)
        for field, value in values.items():
            setattr(room, field, value)
        record_version(
            session=self.session,
            entity_type="ROOM",
            entity_id=room.id,
            version_no=new_version,
            snapshot=build_snapshot(room),
            actor_id=verified["id"],
            reason=reason,
        )
        self._audit(
            actor_id=verified["id"],
            action="UPDATE",
            entity_type="ROOM",
            entity_id=room.id,
            previous_version=previous_version,
            new_version=new_version,
            reason=reason,
        )
        return room

    def delete_room(
        self,
        *,
        actor: dict[str, Any] | None,
        room_id: Any,
        expected_version: int,
        reason: str | None = None,
    ) -> Room:
        verified = self._actor(actor)
        reason = self._reason(reason)
        room = self.repo.get_room_for_update(room_id)
        room = self._require_resource(room, "Room")
        return soft_delete_entity(
            session=self.session,
            entity=room,
            entity_type="ROOM",
            actor_id=verified["id"],
            expected_version=expected_version,
            reason=reason,
            has_active_children=self.repo.has_active_stays(room.id),
            children_error="Cannot delete an occupied or reserved room",
        )

    def restore_room(
        self,
        *,
        actor: dict[str, Any] | None,
        room_id: Any,
        expected_version: int,
        reason: str | None = None,
    ) -> Room:
        verified = self._actor(actor)
        reason = self._reason(reason)
        room = self.repo.get_room_for_update(room_id)
        if room is None:
            raise LookupError("Room not found")
        floor = self.repo.get_floor(room.floor_id)
        zone = self.repo.get_zone(floor.zone_id) if floor else None
        duplicate = self.repo.get_room_by_code(room.floor_id, room.code)
        occupancy = self.repo.count_active_stays(room.id)
        if occupancy > room.capacity:
            raise RestoreError("Cannot restore a room above its current capacity")
        return restore_entity(
            session=self.session,
            entity=room,
            entity_type="ROOM",
            actor_id=verified["id"],
            expected_version=expected_version,
            reason=reason,
            has_unique_conflict=duplicate is not None and duplicate.id != room.id,
            parent_is_deleted=not self._active_floor(floor, zone),
        )
