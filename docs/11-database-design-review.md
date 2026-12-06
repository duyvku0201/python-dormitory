# 11. Database Design Review

This review complements the [ERD](05-database-erd.md) and [Versioning Design](06-data-versioning.md).

## Primary and foreign keys

- UUID PKs simplify references across accounts, business entities, versions, audit and events.
- FKs preserve student/application/contract/room/invoice relationships. Use `ON DELETE RESTRICT`; business history is never removed via cascading hard delete.
- Actor FKs may be nullable only for system actions or retained audit rows after an account is soft deleted; actor snapshot should retain a stable account identifier.

## Unique and check constraints

- Case-insensitive unique email; unique `student_code` and CCCD; unique facility codes within parent; unique `(room_id, billing_month, invoice_type)`; unique `(entity_type, entity_id, version_no)`.
- Partial unique application index for statuses PENDING/UNDER_REVIEW/APPROVED per Student/period.
- Checks: capacity in 4/6/8; nonnegative currency and kWh; dates ordered; `paid_at` iff paid; invoice has exactly one payer target; meter end >= start.
- Unique identifiers remain reserved for soft-deleted records so restore cannot collide.
- Room-move/early-checkout differences use separate financial adjustment rows (CHARGE/REFUND) with reasons and settlement state; they do not rewrite paid payment events.

## Indexing

Index FK columns and fields used in authorization/filtering: normalized email, student_code, CCCD; facility parent/status; application student/period/status; contract student/status; invoice room/student/status/due date; incident status/created_at; audit entity/time/actor; versions entity/id/number. Avoid GIN indexes on snapshots unless query evidence requires JSONB search.

## JSONB snapshots

Only Student, Room, Application, Contract, Invoice have full JSON snapshots. Snapshots include safe business fields and `snapshot_schema_version`; no password/session secrets. Current columns remain normalized and queryable; JSONB is history, not a second current database.

## Version numbering and concurrency

Use a non-null `version_id` on versioned current rows and ORM version counter. In one transaction, lock/read current version, check client `expected_version`, increment, insert snapshot/audit, commit. Unique version index protects duplicate numbers. Non-versioned rows still have audit/event history.

## Referential integrity and restore

Restore checks parent active, unique code free, capacity valid, no active conflict, and contractual/financial rules. A constraint failure rolls back current row and all history writes. Invoice/payment history is immutable; correction uses void/adjustment.

## Capacity race example

Room capacity 4 has 3 residents/reservations. Two Managers approve different Students concurrently. A pre-check alone could see 3 in both transactions. Lock room row (or use an atomic reserved count with check) then count/recheck and create exactly one reservation; the second transaction must select another room or reject. This invariant is separate from optimistic row edits because it spans multiple Student/application rows.

## Suggested verification scenarios

1. Duplicate student code/CCCD rejected at DB boundary.
2. Two active applications rejected by partial unique index.
3. Concurrent last-slot allocation cannot exceed capacity.
4. Failed audit insert rolls back business mutation and JSONB snapshot.
5. Restore duplicate room code fails without partial changes.
6. Stale ORM version raises conflict; API maps to HTTP 409.
7. Payment event cannot be deleted or overwritten by restoring older invoice snapshot.
