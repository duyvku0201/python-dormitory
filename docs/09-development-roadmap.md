# 09. Development Roadmap

## Phase 1 — Analysis & System Design

Approve requirements/design, ERD, state machines, API contract, versioning/soft-delete/audit policies, acceptance criteria. Resolve design calls in the full design draft.

**Exit:** user approves all design; both teammates understand module boundaries.

## Phase 2 — Project Initialization

Create GitHub repository, Python Flask app structure, config/secrets handling, SQLAlchemy models, Alembic migration baseline, Supabase development project, synthetic seed data, frontend shell and API client.

**Exit:** clean local startup instructions and first migration reviewed.

## Phase 3 — Backend Development

Auth/RBAC; student/facility CRUD; application/approval/room reservations; contract/transfers/checkout; billing/meter/payment/restriction; versioning/audit/soft delete/restore; incidents, notices and dashboard endpoints.

**Exit:** endpoint tests cover business state transitions and transactional invariants.

## Phase 4 — Frontend Development

Separate JavaScript/Bootstrap interface: login/profile, student/facility management, application review/room assignment, contract/transfer, invoices/payment, incidents, announcements, dashboard, trash/history.

**Exit:** role-aware UI works against the API; server remains final authority for permissions.

## Phase 5 — Data Processing & Visualization

Define dashboard aggregates; use Pandas/NumPy for grouped summaries where useful; Matplotlib charts for fill-rate, revenue/payment status. Verify formulas using synthetic data.

**Exit:** all headline metrics match known fixtures.

## Phase 6 — Testing & Quality Assurance

Unit/service/API/DB tests; constraint, transaction rollback, optimistic conflict, soft-delete/restore, role/ownership, billing, incident and reservation tests; UAT checklist.

**Exit:** acceptance criteria in requirements pass; no known critical defect.

## Phase 7 — Deployment & Documentation

Configure HTTPS, CORS, secrets, Supabase connection, Alembic deploy procedure, seed/demo flow, backup/restore guide, user manual and presentation/report material.

**Exit:** successful demo deployment and restore rehearsal; docs handed in.

## Scope control

Do not begin an advanced feature until MVP acceptance criteria pass. Advanced items include payment gateway, visual version diff, floor map, auto room recommendation, email, exports, advanced analytics, detailed action-level permissions, PITR automation.
