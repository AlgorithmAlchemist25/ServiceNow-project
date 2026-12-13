# Backend database migrations

The backend uses Alembic. Application startup does not apply migrations. The explicit `app/init_db.py` command invokes `alembic upgrade head`; it is not called by Uvicorn startup. All automated migration tests use temporary SQLite files, not production.

`alembic.ini` resolves `script_location` relative to the configuration file (`%(here)s/migrations`), so migration commands and tests work from either the repository root or `backend`.

## Current linear revisions

1. `0001_safe_schema_baseline` creates absent UniGuide tables from the reviewed fixed schema. It does not drop existing tables.
2. `0002_auth_history_visibility` adds nullable `users.password_hash` when absent and makes staff, null-actor, and unknown-actor history private.
3. `0003_student_identity_verification` adds `is_identity_verified=false` for all existing accounts; no identity is inferred.
4. `0004_fail_closed_message_default` classifies ambiguous visibility as private and sets non-null private defaults.
5. `0005_application_workflows` adds ticket submission audit/idempotency data, the nullable ticket submission link, and revocable JWT storage.

Every revision's downgrade deliberately raises instead of dropping schema/data or removing security controls. Do not use `alembic downgrade` as a rollback. Restore from a reviewed backup or prepare a forward recovery migration.

## Fresh disposable database

From `backend`, set `DATABASE_URL` to an isolated disposable PostgreSQL database or use the temporary SQLite database exercised by tests, then run:

```powershell
.\venv\Scripts\python.exe -m alembic upgrade head
```

Never place real credential values in command arguments, logs, Git, or support output.

## Existing schema without Alembic history

Online mode validates known table columns, type families, primary keys, required nullability, uniqueness, and foreign keys before running DDL. A compatible unversioned legacy schema can be preserved while missing tables/additive fields are created. A partial or differently shaped schema is rejected before `alembic_version` is written. The baseline is not a general schema repair tool.

## Existing Alembic history

A database must have one revision known to this checkout and match the schema promised by that revision. Unknown, empty, or branched histories are rejected before DDL. The fixed root baseline must not be used to replace a different deployed Alembic graph.

For an existing database with another history, recover its actual migration files and deployment revision, then build a reviewed bridge whose parent is that revision. Test the bridge against a disposable copy; do not delete `alembic_version`, stamp head, or infer lineage from table names alone.

## Tests

From `backend`:

```powershell
.\venv\Scripts\python.exe -m pytest -p no:cacheprovider tests/test_phase1_hardening.py
```

These tests cover a fresh database, unversioned compatible schema with data, known prior revision, unknown revision rejection, and partial divergence rejection. They do not prove compatibility with the actual university PostgreSQL history.

## Production prerequisites

Before production migration, the database owner must inspect the exact live revision/schema, create and verify a restorable backup, rehearse the full migration on an isolated production-like copy, review data/constraint changes, and approve a recovery plan. No production migration was run.
