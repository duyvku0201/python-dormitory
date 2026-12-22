"""Persistence queries for zones, floors, rooms, and occupancy."""

from __future__ import annotations

from typing import Any

from sqlalchemy import case, func, or_

from app.extensions import db
from app.models.contract import Contract, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.student import Student

_STRIP_WHITESPACE = (
    "\t\n\x0b\x0c\r\x1c\x1d\x1e\x1f \x85\xa0\u1680"
    "\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
    "\u2028\u2029\u202f\u205f\u3000"
)


class FacilityRepository:
    """Data access for the facility hierarchy."""

    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    def get_zone(self, zone_id: Any) -> Zone | None:
        return self.session.get(Zone, zone_id)

    def get_zone_by_code(self, code: str) -> Zone | None:
        return self.session.query(Zone).filter(Zone.code == code).first()

    def list_zones(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Zone], int]:
        query = self.session.query(Zone).filter(Zone.is_deleted.is_(False))
        if search:
            pattern = f"%{search.strip()}%"
            query = query.filter(or_(Zone.code.ilike(pattern), Zone.name.ilike(pattern)))
        if status:
            query = query.filter(Zone.status == status)
        total = query.count()
        return query.order_by(Zone.code).offset((page - 1) * page_size).limit(page_size).all(), total

    def save_zone(self, zone: Zone) -> Zone:
        self.session.add(zone)
        return zone

    def has_active_floors(self, zone_id: Any) -> bool:
        return (
            self.session.query(Floor.id)
            .filter(Floor.zone_id == zone_id, Floor.is_deleted.is_(False))
            .first()
            is not None
        )

    def get_floor(self, floor_id: Any) -> Floor | None:
        return self.session.get(Floor, floor_id)

    def get_floor_by_code(self, zone_id: Any, code: str) -> Floor | None:
        return (
            self.session.query(Floor)
            .filter(Floor.zone_id == zone_id, Floor.code == code)
            .first()
        )

    def list_floors(
        self,
        *,
        zone_id: Any | None = None,
        search: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Floor], int]:
        query = self.session.query(Floor).filter(Floor.is_deleted.is_(False))
        if zone_id is not None:
            query = query.filter(Floor.zone_id == zone_id)
        if search:
            pattern = f"%{search.strip()}%"
            query = query.filter(or_(Floor.code.ilike(pattern), Floor.name.ilike(pattern)))
        if status:
            query = query.filter(Floor.status == status)
        total = query.count()
        return query.order_by(Floor.zone_id, Floor.code).offset(
            (page - 1) * page_size
        ).limit(page_size).all(), total

    def save_floor(self, floor: Floor) -> Floor:
        self.session.add(floor)
        return floor

    def has_active_rooms(self, floor_id: Any) -> bool:
        return (
            self.session.query(Room.id)
            .filter(Room.floor_id == floor_id, Room.is_deleted.is_(False))
            .first()
            is not None
        )

    def get_room(self, room_id: Any) -> Room | None:
        return self.session.get(Room, room_id)

    def get_room_for_update(self, room_id: Any) -> Room | None:
        return self.session.query(Room).filter(Room.id == room_id).with_for_update().first()

    def get_room_by_code(self, floor_id: Any, code: str) -> Room | None:
        return (
            self.session.query(Room)
            .filter(Room.floor_id == floor_id, Room.code == code)
            .first()
        )

    def list_rooms(
        self,
        *,
        floor_id: Any | None = None,
        zone_id: Any | None = None,
        search: str | None = None,
        capacity: int | None = None,
        operational_status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Room], int]:
        query = (
            self.session.query(Room)
            .join(Floor, Room.floor_id == Floor.id)
            .join(Zone, Floor.zone_id == Zone.id)
            .filter(
                Room.is_deleted.is_(False),
                Floor.is_deleted.is_(False),
                Zone.is_deleted.is_(False),
            )
        )
        if floor_id is not None:
            query = query.filter(Room.floor_id == floor_id)
        if zone_id is not None:
            query = query.filter(Floor.zone_id == zone_id)
        if search:
            query = query.filter(Room.code.ilike(f"%{search.strip()}%"))
        if capacity is not None:
            query = query.filter(Room.capacity == capacity)
        if operational_status:
            query = query.filter(Room.operational_status == operational_status)
        total = query.count()
        return query.order_by(Floor.zone_id, Room.floor_id, Room.code).offset(
            (page - 1) * page_size
        ).limit(page_size).all(), total

    def save_room(self, room: Room) -> Room:
        self.session.add(room)
        return room

    def get_room_hierarchy(self, room_id: Any) -> tuple[Room, Floor, Zone] | None:
        room = self.get_room(room_id)
        if room is None:
            return None
        floor = self.get_floor(room.floor_id)
        zone = self.get_zone(floor.zone_id) if floor is not None else None
        if floor is None or zone is None:
            return None
        return room, floor, zone

    def list_room_hierarchies_for_allocation(self) -> list[tuple[Room, Floor, Zone]]:
        return (
            self.session.query(Room, Floor, Zone)
            .join(Floor, Room.floor_id == Floor.id)
            .join(Zone, Floor.zone_id == Zone.id)
            .filter(
                Room.is_deleted.is_(False),
                Floor.is_deleted.is_(False),
                Zone.is_deleted.is_(False),
            )
            .all()
        )

    def list_eligible_room_page(
        self,
        *,
        student_gender: str,
        page: int,
        page_size: int,
        desired_capacity: int | None = None,
        exclude_room_id: Any | None = None,
    ) -> tuple[list[tuple[Room, Floor, Zone]], int]:
        if not isinstance(student_gender, str) or not student_gender.strip():
            return [], 0

        gender = student_gender.strip().upper()
        # Match Python's str.strip(), including whitespace other than ASCII space.
        def normalized(column):
            return func.upper(func.trim(column, _STRIP_WHITESPACE))

        designation = func.coalesce(
            func.nullif(Room.gender_designation, ""),
            func.nullif(Floor.gender_designation, ""),
            Zone.gender_designation,
        )
        occupancy = (
            self.session.query(func.count(RoomStay.id))
            .filter(
                RoomStay.room_id == Room.id,
                RoomStay.status.in_(("RESERVED", "OCCUPIED")),
            )
            .correlate(Room)
            .scalar_subquery()
        )
        conflicting_resident = (
            self.session.query(RoomStay.id)
            .join(Contract, RoomStay.contract_id == Contract.id)
            .join(Student, Contract.student_id == Student.id)
            .filter(
                RoomStay.room_id == Room.id,
                RoomStay.status.in_(("RESERVED", "OCCUPIED")),
                or_(Student.gender.is_(None), normalized(Student.gender) != gender),
            )
            .correlate(Room)
            .exists()
        )
        query = (
            self.session.query(Room, Floor, Zone)
            .join(Floor, Room.floor_id == Floor.id)
            .join(Zone, Floor.zone_id == Zone.id)
            .filter(
                Room.is_deleted.is_(False),
                Floor.is_deleted.is_(False),
                Zone.is_deleted.is_(False),
                Room.operational_status == "ACTIVE",
                Floor.status == "ACTIVE",
                Zone.status == "ACTIVE",
                or_(designation.is_(None), normalized(designation) == gender),
                ~conflicting_resident,
                occupancy < Room.capacity,
            )
        )
        if exclude_room_id is not None:
            query = query.filter(Room.id != exclude_room_id)
        total = query.count()
        order = []
        if desired_capacity is not None:
            for column in (Zone.gender_designation, Floor.gender_designation, Room.gender_designation):
                order.append(case((column.is_(None), 1), (normalized(column) == gender, 0), else_=2))
            order.append(case((Room.capacity == desired_capacity, 0), else_=1))
        order.extend((Zone.code.collate("C"), Floor.code.collate("C"), Room.code.collate("C")))
        items = query.order_by(*order).offset((page - 1) * page_size).limit(page_size).all()
        return items, total

    def list_room_hierarchies_for_update(
        self,
        *,
        zone_id: Any | None = None,
        floor_id: Any | None = None,
    ) -> list[tuple[Room, Floor, Zone]]:
        query = (
            self.session.query(Room, Floor, Zone)
            .join(Floor, Room.floor_id == Floor.id)
            .join(Zone, Floor.zone_id == Zone.id)
            .filter(
                Room.is_deleted.is_(False),
                Floor.is_deleted.is_(False),
                Zone.is_deleted.is_(False),
            )
        )
        if zone_id is not None:
            query = query.filter(Zone.id == zone_id)
        if floor_id is not None:
            query = query.filter(Floor.id == floor_id)
        return query.order_by(Room.id).with_for_update(of=Room).all()

    def count_active_stays(self, room_id: Any) -> int:
        return (
            self.session.query(RoomStay.id)
            .filter(RoomStay.room_id == room_id, RoomStay.status.in_(("RESERVED", "OCCUPIED")))
            .count()
        )

    def list_active_stay_genders(self, room_id: Any) -> list[str]:
        return [
            gender
            for (gender,) in (
                self.session.query(Student.gender)
                .join(Contract, Contract.student_id == Student.id)
                .join(RoomStay, RoomStay.contract_id == Contract.id)
                .filter(
                    RoomStay.room_id == room_id,
                    RoomStay.status.in_(("RESERVED", "OCCUPIED")),
                )
                .all()
            )
        ]

    def has_active_stays(self, room_id: Any) -> bool:
        return self.count_active_stays(room_id) > 0
