# 07. Soft Delete & Audit Log Design

## 1. Concepts

Soft delete marks a reusable/master record unavailable without removing its row. Business status represents the lifecycle of an application, contract, invoice, incident or notice. Audit log is a protected, append-only record of actions; it is not a trash bin or current state.

## 2. Soft-delete scope

Trash is used for user accounts, student profiles, zones, floors and rooms. Applications, contracts, invoices, payments and incidents are not soft deleted; mistakes use rejection/cancellation/termination/void/adjustment with reason and audit. Announcements use DRAFT/PUBLISHED/ARCHIVED status.

Soft-delete columns: `is_deleted BOOLEAN NOT NULL DEFAULT FALSE`, `deleted_at TIMESTAMPTZ NULL`, `deleted_by UUID NULL`. For deleted rows both metadata fields are required. Soft delete/restore also writes audit; Student/Room also create JSONB version.

## 3. Business constraints

- Cannot soft-delete Student with an active or pending-payment contract; first transfer/checkout/terminate.
- Cannot soft-delete Room with resident/reserved occupancy or active contract; first transfer/checkout.
- Cannot soft-delete Zone/Floor while active rooms exist below.
- Unique identifiers remain reserved while deleted; no reuse of student/room code. Restore checks uniqueness, active parent, room capacity, references and current business status. If a check fails, block restore and return conflict details.
- Foreign keys use RESTRICT; do not cascade delete records or snapshots.
- Restore is one transaction and writes delete-state reversal, actor/time, reason, new snapshot where in scope, and audit.

## 4. Audit event schema

Required fields: `id`, `actor_id` (nullable for system), `action`, `entity_type/table`, `record_id`, `previous_version`, `new_version`, `occurred_at`, `reason`, `change_details` JSONB, `request_id`. Store only necessary/redacted fields; never password/session secrets or unmasked CCCD unnecessarily.

Examples: `APPLICATION_APPROVED`, `CONTRACT_CANCELLED_UNPAID`, `ROOM_SOFT_DELETED`, `ROOM_RESTORED`, `VERSION_RESTORED`, `PAYMENT_RECORDED`, `RESTRICTION_RELEASED`, `INCIDENT_TRANSITIONED`.

## 5. Protection and roles

- All roles' actions may create audit events through backend services.
- Only Administrator can query/read audit events.
- No API for update/delete audit events; DB role used by application should not expose a generic audit mutation path.
- Audit insertion occurs in the same transaction as business mutation; failure rolls back the mutation.
- Store who, what, when, why and before/after references; use field-level change details only where appropriate.

## 6. Trash/restore UX/API requirements

Admin and Manager can browse deleted records within their scope. Manager restore scope is operational dormitory data; Student cannot browse trash or restore. Restore calls rerun business constraints; restore never overwrites version history. Deleted records are excluded from ordinary search and dashboards unless a specific admin/manager trash view is requested.
