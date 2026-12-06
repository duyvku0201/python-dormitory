# Contributing

This repository follows the approved MVP architecture and module boundaries. Read this guide with [the implementation plan](docs/implementation-plan.md), [task breakdown](docs/task-breakdown.md), [system architecture](docs/04-system-architecture.md), [REST API specification](docs/08-api-specification.md), [testing strategy](docs/testing-strategy.md), and [Git workflow](docs/git-workflow.md).

## Approved technical decisions

- Backend: Python and Flask REST API. Data access uses SQLAlchemy; Alembic is the only way to change the database schema. PostgreSQL is hosted by Supabase.
- Frontend: separate vanilla JavaScript, HTML, CSS, and Bootstrap application. It communicates with the backend over JSON HTTP APIs; it never connects directly to the database.
- Tests: pytest. Use a separate test database with PostgreSQL constraints matching the target environment and synthetic fixtures only.
- Do not add Node.js, Prisma, another ORM, or a new framework. Do not add lint or formatting tools solely to enforce style. Discuss a genuine architecture change before implementing it.

## Source organization

Keep implementation within the target layout in `docs/task-breakdown.md` and the boundaries in `docs/04-system-architecture.md`:

- `backend/app/api/` contains shared API concerns such as error handling; `backend/app/security/` contains authentication and permission helpers; `backend/app/models/` contains SQLAlchemy entities.
- `backend/app/modules/<module>/` owns a module's `routes.py`, `schemas.py`, `service.py`, and `repository.py` (plus small cohesive module files where the task plan specifies them). Routes validate/serialize; services own business rules, permissions, transactions, versioning, and audit; repositories own persistence queries.
- Cross-module service boundaries must remain explicit. Routes must not bypass services to mutate business entities.
- `backend/migrations/` contains Alembic environment and revisions. Never edit a shared or applied revision; add a corrective revision.
- `backend/tests/` mirrors concerns/modules, for example `tests/api/`, `tests/db/`, `tests/security/`, and `tests/services/`. Frontend stays separate; acceptance checklists belong under `frontend/tests/acceptance/` as specified by the plan.
- Keep docs under `docs/`; do not introduce business modules, models, schema, or dependencies as part of documentation-only work.

## Python and API conventions

- Use four spaces for indentation, UTF-8, and readable lines. Follow Python's standard `snake_case` for modules, packages, functions, methods, and variables; `PascalCase` for classes; and `UPPER_SNAKE_CASE` for module constants. Prefer explicit names and small functions with one clear responsibility.
- Use type annotations on public service/API helpers where they clarify inputs and outputs. Keep Flask request handling thin: validate input, call the service, and serialize the result.
- Use `snake_case` for database tables and columns. Entity/model classes use singular `PascalCase` names; foreign keys end in `_id`; timestamps use clear `_at` names and timezone-aware values. Use UUID identifiers and database constraints/indexes from the approved design. Do not invent alternate names or duplicate state outside the owning entity/module.
- API routes use `/api/v1`, plural resource names, JSON bodies, and the established endpoint contract in `docs/08-api-specification.md`. Lists have stable sorting, filtering, and pagination. Versioned mutations require `expected_version`; administrative changes requiring a reason must receive one.
- Successful responses use the resource/collection JSON shape documented for that endpoint. Errors always use `{ "error": { "code": "...", "message": "...", "details": {} } }`. Map validation to 400, unauthenticated to 401, forbidden scope to 403, absent/hidden resources to 404, stale/unique/capacity conflicts to 409, invalid state transitions to 422, and unexpected failures to a generic 500 with request ID.
- Never return stack traces, SQL, credentials, tokens, or full CCCD values in API errors or logs. Log useful request/error context with sensitive fields masked or omitted. Actor and role come from the authenticated session, never caller-supplied fields.
- Keep mutations, snapshots, audit/events, and related records in one transaction. Payment and audit/event history are append-only. Soft delete/restore applies only to eligible master entities and must follow the design constraints.

## Errors and validation

Validate types, required fields, formats, ranges, ownership, authorization, and lifecycle preconditions at the API/service boundary. Use stable error codes and safe, actionable messages; put field-level validation information in `details` without echoing secrets or sensitive values. Translate known domain conflicts into the documented HTTP status. Do not catch and suppress unexpected exceptions: let the shared error handler log a sanitized traceback and return the generic 500 envelope.

## Tests

- Add/update pytest coverage for behavior changes. Name files `test_<subject>.py` and tests `test_<behavior>_<expected_result>`; organize tests by API, DB, security, services, or module as in the task breakdown.
- Prefer behavior assertions at the narrowest useful level, then run the target test and the relevant module suite. After Task 02, the full backend suite is `cd backend; pytest -q`; targeted tests use `pytest tests/<path> -q` from `backend/`.
- Fixtures must be deterministic, isolated, and synthetic. Never use real CCCD, names/contact data, credentials, production dumps, or a production database. Concurrency and transaction guarantees require PostgreSQL test connections where the strategy calls for them; mocks do not replace those checks.
- Follow `docs/testing-strategy.md` for the module matrix and critical rollback, authorization, concurrency, money/date, and restore cases. Do not add tools solely for formatting/linting.

## Configuration and sensitive data

Copy the root `.env.example` to a local `.env` and fill in local-only values. The example contains placeholders, not usable credentials. Keep all secrets and database URLs on the backend; never put service keys or DB URLs in frontend files. `.env`, credentials, database exports, and `data/`/`exports/` folders are ignored. Store SQL database dumps under `database-dumps/` or `dumps/`, or name a root-level SQL export `*-export.sql` (for example, `prod-export.sql`); ordinary source `.sql` files remain trackable. Use synthetic fixtures for demos and tests. If a secret or personal data is accidentally committed, treat it as exposed: rotate/revoke the secret and notify the maintainers; deleting it in a later commit is not sufficient.

## Branch, commit, pull request, and review

Follow `docs/git-workflow.md`. Use a short-lived branch from current `main`: `feat/<module>-<task>`, `fix/<issue>`, `docs/<topic>`, or `test/<module>`. Make focused imperative commits with `feat:`, `fix:`, `test:`, or `docs:` prefixes. Open one PR per coherent task; include task ID, purpose/scope, dependencies, checks/evidence, and any migration/config impact. Require one teammate review; both reviewers inspect every migration and changes to approval, transfer, payment, or restore. Resolve feedback and rerun affected checks before merge. The repository merge method is **squash merge**; PRs should be merged with squash and a descriptive final commit subject.

For migrations, include upgrade/rollback notes and schema/constraint/index impact, test from a clean test DB, and obtain the second review. Do not rewrite a shared/applied migration. See the workflow doc for the checklist and release gates.
