# 10. Team Task Allocation

## Roles

### Member A — Backend / Database Lead

- Flask REST modules, SQLAlchemy entities, Alembic revisions, Supabase integration.
- RBAC/ownership checks, registration/contracts/room allocation and transfer services.
- Billing, electricity meter, payment events, registration restrictions.
- Version snapshots, transaction boundaries, optimistic locking, audit and soft-delete services.
- Backend/API/DB tests and deployment/backup notes.

### Member B — Frontend / QA Lead

- Separate JavaScript/HTML/CSS/Bootstrap frontend and API client.
- Auth/profile screens, tables/search/filter, forms and validation.
- Manager workflows: review/assign, contract/transfer, billing, incident/announcement, dashboard, trash/history.
- Acceptance test scenarios, manual QA/UAT, user guide, demo and screenshots.

## Shared responsibilities

- Both review PRs and migrations; both participate in API contract and design review.
- Member B reviews backend permission/response behavior; Member A reviews UI state and edge cases.
- Pair on high-risk transaction flows (approval, transfer, payment restriction, restore).
- Each member should be able to run the full project and explain core data protection.

## Phase allocation

| Phase | Member A | Member B |
|---|---|---|
| Analysis/design | ERD, transaction/version/audit review | Use cases, acceptance, frontend flows |
| Initialization | Flask, config, SQLAlchemy/Alembic, dev DB | Bootstrap shell, API client, Git conventions |
| Backend | Auth, facility, enrollment, billing, history modules | API contract review, fixtures, integration support |
| Frontend | API stabilization and error semantics | Screens, forms, tables, charts, role-aware navigation |
| Data visualization | Aggregation/calculation endpoints | Charts and dashboard validation |
| QA | DB/service/concurrency tests | API/UI acceptance, regression and UAT |
| Deployment/docs | Backend deployment, migration, backup/recovery | User documentation, demo and report |

## Git collaboration

- `main` only contains integrated, reviewed work.
- Use short branches: `feat/<module>-<task>`, `fix/<issue>`, `docs/<topic>`.
- One coherent PR per change; require teammate review. Migrations include schema impact and rollback notes.
- Keep PRs small and merge frequently. Never commit `.env`, credentials, CCCD or production database dumps.
- Use synthetic data in screenshots/demo. Tag milestone releases after acceptance checks.
