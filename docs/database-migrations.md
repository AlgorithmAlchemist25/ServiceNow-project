# Database migrations

The backend uses Alembic and does not migrate during API startup. Run migrations explicitly and only against a disposable local test database during development.

Alembic resolves its scripts directory relative to `backend/alembic.ini`, independent of the current working directory.

## Current linear revisions

1. `0001_safe_schema_baseline`: creates absent UniGuide tables from the reviewed schema baseline; it does not drop existing tables.
2. `0002_auth_history_visibility`: adds `users.password_hash` when absent and classifies ambiguous/staff history notes as private.
3. `0003_student_identity_verification`: adds a non-null verification flag defaulted false; existing users are not assumed verified.
4. `0004_fail_closed_message_default`: makes ambiguous actor/message visibility private and establishes private non-null defaults.
5. `0005_application_workflows`: adds ticket submission/idempotency audit rows, ticket submission linkage, and JWT revocation records.

All current revision downgrades deliberately raise an error rather than drop data or remove security controls. Recover using a reviewed backup and a deliberate forward repair; do not use downgrade as a rollback mechanism.

## Fresh disposable database

From `backend`, set `DATABASE_URL` to a local disposable database and run:

```powershell
.\venv\Scripts\python.exe -m alembic upgrade head
```

The automated migration suite uses temporary SQLite files. A PostgreSQL disposable rehearsal remains required before production because this suite does not validate a live university database's actual lineage.

## Existing schema without Alembic history

Online migration startup performs read-only structural checks before DDL. Compatible known schemas can receive the baseline/additive revisions while preserving existing rows. Incompatible types, missing required columns/constraints, or partial divergence stop before a version is stamped or migration DDL proceeds. See `backend/MIGRATIONS.md` for the schema guard and test cases.

## Existing Alembic history

Only a single revision present in this checkout with a matching promised schema is accepted. Unknown, empty, or branched histories stop before migration. A fixed local baseline cannot safely replace another deployment's history, even if table names look similar.

For an existing database on a different history, recover that exact graph and deployment revision. Prepare a reviewed bridge whose parent is the actual deployed revision, then verify it on a disposable copy. Never delete `alembic_version`, stamp head to bypass validation, or assume a matching schema snapshot proves lineage.

## Rehearsal checklist

1. Identify the actual recorded revision and migration files.
2. Restore a verified backup to a disposable isolated PostgreSQL instance.
3. Run the complete upgrade and inspect tables, constraints, defaults, indexes, and row counts.
4. Exercise app reads/writes and private-note visibility on the copy.
5. Have the database owner review the rehearsal and recovery plan before any production change.

No production migration was executed.
