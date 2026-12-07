# Pull Request CI Design

## Intent

Run the backend test suite automatically for every pull request so contributors
can verify changes before merge, using an isolated PostgreSQL database created
for the CI job.

## Goals

- Trigger on pull request open, update, and reopen events.
- Set up Python 3.11 and a PostgreSQL service with the database name
  `dormitory_test`.
- Install the existing `backend[test]` extra and run the complete pytest suite
  from `backend/` with `TEST_DATABASE_URL` set.
- Let the existing test fixtures apply migrations in an isolated schema.
- Use minimal workflow permissions and cancel obsolete runs for the same PR.

## Non-goals

- Add linting, formatting, coverage thresholds, deployment, or production
  database access.
- Change application code, test behavior, or repository merge settings.

## Constraints

- Tests require PostgreSQL and reject any database other than `dormitory_test`.
- The project supports Python 3.11 and newer; CI will use 3.11 for a stable,
  explicit baseline.
- No production credentials or GitHub secrets are needed.

## Approaches

- **Full PostgreSQL CI (selected):** run all pytest tests against a temporary
  PostgreSQL service. This covers the repository's existing API, service,
  schema, and migration checks.
- **Fast no-database CI:** run only tests independent of PostgreSQL. This is
  faster but misses the database-backed checks and is not suitable as the
  required PR gate.

The full suite is selected because the existing test strategy requires the
database-backed checks before merge.

## Implementation calls

Add a GitHub Actions workflow under `.github/workflows/` that runs for opened,
synchronized, or reopened pull requests. Start PostgreSQL as a job service,
install the declared test dependencies, then run `python -m pytest -q`. Grant
only read access to repository contents; do not expose secrets to the job.
