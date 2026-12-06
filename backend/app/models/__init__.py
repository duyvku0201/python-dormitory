"""Complete model registry imported by Alembic and application code."""

from app.models.account import UserAccount
from app.models.announcement import Announcement, AnnouncementRead
from app.models.application import Application
from app.models.base import Base
from app.models.contract import Contract, ContractTransfer, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.history import AuditEvent, EntityVersion
from app.models.incident import Incident, IncidentEvent
from app.models.invoice import BillResident, Invoice, MeterReading
from app.models.payment import FinancialAdjustment, PaymentEvent, RegistrationRestriction
from app.models.period import ElectricityTariff, StayPeriod
from app.models.student import Student

__all__ = [
    "Announcement",
    "AnnouncementRead",
    "Application",
    "AuditEvent",
    "Base",
    "BillResident",
    "Contract",
    "ContractTransfer",
    "ElectricityTariff",
    "EntityVersion",
    "FinancialAdjustment",
    "Floor",
    "Incident",
    "IncidentEvent",
    "Invoice",
    "MeterReading",
    "PaymentEvent",
    "RegistrationRestriction",
    "Room",
    "RoomStay",
    "StayPeriod",
    "Student",
    "UserAccount",
    "Zone",
]
