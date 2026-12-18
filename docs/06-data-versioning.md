# 06. Data Versioning Design

## 1. Versioning scope

Create complete JSONB snapshots for exactly these mutable entities:

1. Student profile.
2. Room.
3. Application.
4. Contract.
5. Invoice.

Payment records and incident transitions are append-only events. User account/role, zone, floor, period, room stays, meter readings, restrictions, announcements and other mutable data receive audit/event history but not full JSON snapshots in the MVP. Visual side-by-side comparison is advanced; API must expose versions and permit a simple field comparison.

## 2. Current row, snapshot, audit event

- **Current row:** live state used by API/business rules.
- **Snapshot:** immutable JSONB after each successful create/update/soft-delete/restore for the five entities; per-entity integer `version_no` starts at 1 and increments by exactly 1.
- **Audit event:** immutable actor/action/entity/id/time/reason/previous/new version/change summary. For non-snapshot entities version refs can be null; business events still get audit/history.

## 3. Table concept

`entity_versions(id, entity_type, entity_id, version_no, snapshot_schema_version, snapshot_json JSONB, actor_id, reason, created_at)`; unique `(entity_type, entity_id, version_no)`. Current table has `version_id NOT NULL` used by SQLAlchemy `version_id_col` and the REST `expected_version`.

Snapshots omit password hashes, session tokens, secrets, and unnecessary full CCCD values. Use a snapshot schema version so future schema changes can still deserialize old data.

## 4. Update transaction

1. Authenticate actor; check RBAC/ownership and business conditions.
2. Load current row; compare client expected_version.
3. Capture normalized before state and required reason.
4. Update current record and increment version.
5. Insert next JSONB snapshot for versioned entity and append audit event in the same SQLAlchemy transaction.
6. Commit once; on any conflict/constraint/history failure rollback all.
7. Return new version. Stale updates get 409 and require reload/review.

No bulk ORM update/delete for versioned entities because it bypasses per-row ORM version checking. SQLAlchemy `version_id_col` detects stale state during ORM flush; direct bulk updates require explicit compare-and-swap and history handling ([docs](https://docs.sqlalchemy.org/en/20/orm/versioning.html)).

## 5. History, comparison and restore

- Admin/Manager can list snapshots, view one snapshot and request comparison by version IDs.
- Student cannot read history; student reads only current own profile/application/contract/invoice status.
- Restore loads old snapshot, checks current relationships, capacity, payment status and business state, then writes its values as the next version. Never delete or rewrite snapshots.
- Room snapshots use the same code, capacity and gender checks as room edits. Transaction lifecycle states and contract end dates cannot be changed through restore; use the corresponding business workflow.
- Every restore requires reason and audit action with `source_version_no`. A paid invoice cannot be restored to an unpaid/void state or to a different amount.
- A paid invoice/payment cannot be rolled back by snapshot restore; use void/adjustment and immutable financial event. This rule is a design call requiring user approval.

## 6. Transaction examples

**Room edit v8 → v9:** Manager submits `expected_version=8` and reason; current room becomes v9, snapshot v9 and audit event link v8→v9 commit atomically. If audit insert fails, room stays v8.

**Restore profile v1 while current v2:** Manager restores values from v1; current becomes v3, snapshots v1/v2 remain untouched; audit records restore source v1.

**Concurrent edit:** Manager A and B read v5. A saves v6. B's update with expected v5 conflicts (409), with no partial audit/version write.

## 7. Required acceptance tests

Create/update increments one version; failure rolls back all; restore produces new version; old snapshots immutable; actor/reason present; students cannot access history; manager cannot access audit; stale update returns conflict; paid invoice cannot erase payment event.
