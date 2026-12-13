# UniGuide Backend Database Compatibility Audit

**Updated:** 2026-12-13
**Workspace:** `C:\Users\YUVAN\.gemini\antigravity\scratch\ServiceNow-project\ServiceNow-project-backend-work\backend`
**Branch:** `feature/backend-completion`

## 1. Executive summary

**Readiness: REQUIRES REVIEW.** The developer-provided live inspection summary supports preliminary baseline compatibility, but does not include enough detailed schema or aggregate-check output to treat every migration preflight as verified. Migration planning may proceed conditionally; migration execution is not approved by this audit.

The live facts below are attributed to the developer's local workstation inspection. This assistant did not connect to Supabase or independently query the database. The database is reported as `postgres`, schema `public`, with the ten expected baseline tables, 40 total rows, and no `alembic_version` table. The supplied preliminary assessment says baseline columns, PostgreSQL type families, required nullability, primary keys, foreign keys, and required unique indexes appear compatible. Exact DDL and duplicate/orphan/sequence checks were not included, so these results remain preliminary.

The reported missing fields/tables align with the intended additive work in revisions 0002, 0003, and 0005. The notable data effect is that revision 0002 may make student-authored history public when adding `ticket_history.is_internal`; revision 0004 makes existing non-student or unresolved actors' notes/messages private and enforces private defaults. Actor/sender counts were not supplied, so affected row counts are unknown.

No migration has been run against the database, per the supplied evidence. No migration or database query was run in this audit turn.

## 2. Verified live inventory (developer-provided evidence)

These facts were supplied by the developer from a local workstation inspection and are not independently queried here:

- Database: `postgres`
- Schema: `public`
- Alembic version table: absent
- Total rows across listed tables: 40
- All ten expected baseline tables exist.

| Table | Rows | Status |
| --- | ---: | --- |
| `attachments` | 1 | Verified in supplied output |
| `concern_categories` | 9 | Verified in supplied output |
| `departments` | 9 | Verified in supplied output |
| `feedback` | 0 | Verified in supplied output |
| `routing_rules` | 9 | Verified in supplied output |
| `staff_profiles` | 1 | Verified in supplied output |
| `ticket_history` | 4 | Verified in supplied output |
| `ticket_messages` | 3 | Verified in supplied output |
| `tickets` | 2 | Verified in supplied output |
| `users` | 2 | Verified in supplied output |
| **Total** | **40** | Sum matches supplied total |

No personal records were included. The user reports these missing schema elements:

- `users.password_hash`
- `users.is_identity_verified`
- `ticket_history.is_internal`
- `tickets.submission_id`
- `ticket_submissions`
- `revoked_tokens`

`ticket_messages.is_internal` was not listed as missing and the preliminary baseline assessment says required baseline columns appear compatible. Its precise type, nullability, server default, and existing values are not available in the supplied facts; it is therefore only provisionally considered present.

## 3. Expected model schema (static; not the live schema)

The current model metadata declares these 12 tables:

| Table | Expected columns and important constraints |
| --- | --- |
| `users` | `id UUID` PK; `email VARCHAR` required and unique/indexed; `full_name VARCHAR` required; `university_identifier VARCHAR` nullable/unique; `role VARCHAR` required (ORM default `STUDENT`); `password_hash VARCHAR` nullable; `is_active BOOLEAN` required (ORM default true); `is_identity_verified BOOLEAN` required with server default false. |
| `staff_profiles` | `id INTEGER` PK; `user_id UUID` required, unique FK to `users.id`; `department_id INTEGER` required FK to `departments.id`; nullable JSON `permissions`; required `is_available BOOLEAN` (ORM default true). |
| `departments` | `id INTEGER` PK; required unique `name`; nullable `contact_details VARCHAR` and `office_hours TEXT`; required `is_active BOOLEAN` (ORM default true). |
| `concern_categories` | `id INTEGER` PK; required unique/indexed `code`; required `label`; nullable `description TEXT`; required `is_active BOOLEAN` (ORM default true). |
| `routing_rules` | `id INTEGER` PK; required FKs `category_id` and `department_id`; required `priority_policy VARCHAR` (ORM default `NORMAL`); nullable JSON `escalation_config`; required `is_active BOOLEAN` (ORM default true). |
| `tickets` | `id UUID` PK; required unique/indexed `ticket_number`; required `student_id UUID` FK to users and `category_id INTEGER` FK to categories; required `description TEXT`; nullable department/staff/self-parent FKs; nullable `submission_id UUID` FK to `ticket_submissions` with index; required priority/status (ORM defaults `NORMAL`/`SUBMITTED`); nullable float `ai_confidence`; required timestamps. |
| `ticket_history` | `id INTEGER` PK; required `ticket_id` FK; nullable `actor_user_id` FK; nullable `previous_state` and `note`; required `new_state`; required `is_internal BOOLEAN`, ORM and server default true; required `created_at`. |
| `ticket_messages` | `id INTEGER` PK; required indexed `ticket_id` FK, required `sender_id` FK, required `message TEXT`; required `is_internal BOOLEAN`, ORM and server default true; required `created_at`. |
| `attachments` | `id INTEGER` PK/index; required ticket/user FKs, storage path, filename, file type and integer size; required `created_at`. |
| `feedback` | `id INTEGER` PK/index; required unique `ticket_id` FK; nullable integer rating and feedback text; required `submitted_at`; check constraint permits null rating or values 1–5. |
| `ticket_submissions` | `id UUID` PK; required `student_id UUID` FK/index; required `idempotency_key VARCHAR(128)`; required original concern and JSON analysis; nullable clarification answer; required `created_at`; unique `(student_id, idempotency_key)`. |
| `revoked_tokens` | `jti VARCHAR(64)` PK; required `user_id UUID` FK/index and `expires_at` index; required `revoked_at` with server default current time. |

Several defaults in the models are ORM/client defaults, not database server defaults (`role`, `is_active`, `is_available`, routing priority, ticket priority/status). The baseline migration also creates those columns without server defaults. The live database must be checked for its actual defaults rather than inferred from ORM behavior.

The developer-provided live inventory contains the ten baseline tables and reports `ticket_submissions` and `revoked_tokens` absent. This is user-supplied evidence, not an independent query.

## 4. Baseline compatibility checklist

The following is the strongest conclusion supported by the supplied workstation summary. It is not an independent or complete validation because exact per-column and constraint output was not included.

| Check | Assessment | Qualification |
| --- | --- | --- |
| Ten baseline table names | **Pass — reported verified** | Names match the ten baseline tables declared by the migration/schema guard. |
| Required baseline columns | **Preliminary pass** | Reported as appearing compatible; exact column inventory was not supplied. `ticket_messages.is_internal` is not listed as missing. |
| PostgreSQL type families | **Preliminary pass** | Reported as appearing compatible; exact types, lengths, timestamp timezone attributes, and JSON variants were not supplied. |
| Required nullability | **Preliminary pass** | Reported as appearing compatible; exact column-by-column output was not supplied. |
| Primary keys | **Preliminary pass** | Reported as appearing compatible; exact constrained columns were not supplied. |
| Required foreign keys | **Preliminary pass** | Reported as appearing compatible; definitions and PostgreSQL validation state were not supplied. |
| Required unique constraints/indexes | **Preliminary pass** | The listed fields below were reported as appearing compatible; exact index definitions and validity were not supplied. |
| Defaults, check constraints, complete index inventory | **Unverified** | These were not part of the summarized compatibility result. |
| Duplicate/orphan/null aggregate checks and sequence state | **Unverified** | No results were supplied. |

The specifically requested uniqueness checks were reported as preliminarily compatible for `concern_categories.code`, `departments.name`, `users.email`, `users.university_identifier`, `tickets.ticket_number`, `staff_profiles.user_id`, and `feedback.ticket_id`. This does not independently verify index definitions, validity, or sequence state.

The live schema is therefore **preliminarily baseline-compatible**, not fully validated. In particular, schema-guard success cannot be inferred solely from the summary; it must be confirmed with the exact inspection output before a write-enabled migration.

## 5. Migration-by-migration assessment

### 0001 — `0001_safe_schema_baseline`

All ten baseline tables are reported present, so migration 0001's table-existence branches should skip creation of those existing tables. It does not alter skipped tables. Its online preflight calls `validate_baseline_shape(..., require_all_tables=False)` when no `alembic_version` table is visible. Based on the preliminary compatibility summary, this preflight may pass, but exact per-table output is needed to confirm.

Consequently, 0001 will not add missing columns to existing `users` or `ticket_history`; revisions 0002 and 0003 provide those additions. No separate bridge is indicated by the reported absence of Alembic history, provided the public-schema history check is complete and the baseline guard passes. Do not stamp a revision.

The guard is incomplete for full equivalence: it does not check every server default, check constraint, full index set, exact varchar length/timestamp timezone semantics, or every later-revision object. Existing tables are skipped after only the checks encoded in `schema_guard.py`.

### 0002 — `0002_auth_history_visibility`

- **`users.password_hash`:** Adds a nullable string because it is reported absent. The two existing user rows will have `NULL` in the new column; this migration does not create password hashes. Existing accounts may therefore need a separately approved password enrollment/reset path before backend-password login can work.
- **`ticket_history.is_internal`:** Adds a non-null boolean with server default `TRUE` because it is reported absent. The four existing history rows initially receive the private value. If the column was newly added, the migration then sets rows whose actor is positively resolved to a `STUDENT` user to `FALSE` (public); null, staff/admin, and unknown actors are set to `TRUE` (private).
- **Visibility impact:** Between zero and four history rows may become public. The exact number cannot be determined without aggregate actor/role counts. Review the policy for every student-authored historical note before approval; student authorship alone does not establish that note text is safe for student-visible history.
- Downgrade intentionally raises rather than dropping the password column or reverting visibility.

### 0003 — `0003_student_identity_verification`

Adds `users.is_identity_verified BOOLEAN NOT NULL DEFAULT FALSE`. With two existing users and no such column, both receive false. No identity is inferred and no existing records are deleted. This can block existing accounts until an approved university verification process marks them verified. The migration also normalizes any pre-existing null values to false, but none are expected for a newly added column.

### 0004 — `0004_fail_closed_message_default`

- Requires `ticket_history.is_internal` and `ticket_messages.is_internal` to exist. The reported missing history column is added by 0002 first. The message flag is not listed as missing; its existence still needs confirmation in the detailed schema output before this revision.
- For the four history rows, it sets null flags, null actors, and actors not resolved to `STUDENT` to private (`TRUE`); positively identified student-authored rows retain their current visibility. It then enforces non-null and server default true.
- For the three message rows, it sets null flags, null senders, and senders not resolved to `STUDENT` to private. Existing student-authored message visibility is retained. It then enforces non-null and server default true.
- The preliminary baseline result suggests required columns are non-null, but exact existing visibility values, sender/actor role counts, and server defaults were not supplied. The number of rows whose visibility changes is therefore unknown. Message text is not deleted.

### 0005 — `0005_application_workflows`

The supplied inventory reports `ticket_submissions`, `revoked_tokens`, and `tickets.submission_id` absent, so the migration should take its create/add paths rather than its “already exists” skip paths:

- Creates `ticket_submissions` with a UUID primary key, student foreign key/index, and unique `(student_id, idempotency_key)` constraint. The reported absence means no rows in that table need conversion.
- Adds nullable `tickets.submission_id` with a foreign key to `ticket_submissions.id` and an index. The two existing tickets should retain their rows with a null link; no backfill is specified.
- Creates `revoked_tokens` with `jti` primary key, user foreign key, and user/expiry indexes. The reported absence means no existing revocation rows need conversion.

No existing ticket or user data is intentionally removed by these additions. Before execution, check for schema-level name collisions and confirm the exact DDL path. Static risk remains: if a workflow table or `submission_id` is already present in another schema or the inspection is incomplete, migration 0005 skips existing objects without fully validating their types, constraints, or indexes. Its recorded-revision guard also does not validate all workflow constraints/indexes.

## 6. Data preservation and additional checks

The supplied row counts establish that records exist in users (2), tickets (2), ticket history (4), and ticket messages (3), among other tables. No personal rows were supplied or read here.

Expected effects from the planned revision sequence, assuming the reported schema is accurate:

- Adding nullable `password_hash` preserves both user rows but leaves both hashes null.
- Adding identity verification with a false server default assigns false to both existing users; this is an access-state change, not data deletion.
- Adding history visibility with a true default preserves all four notes as private initially; revision 0002 then makes only positively identified student-actor notes public. Revision 0004 keeps null/non-student/unknown actors private.
- Revision 0004 may change visibility flags on the three messages, based on sender role and existing flag. It preserves message text.
- Adding nullable `submission_id` preserves both tickets without linking them to new submission rows.
- The two new workflow tables start empty.

The supplied preliminary result reports expected unique/FK structures appear compatible, so no specific duplicate or orphan conflict is reported. However, no aggregate duplicate/orphan query results were provided. Exact PostgreSQL FK validation status (`convalidated`), unique index definitions/validity, check constraints (including `feedback.rating`), and possible name collisions remain unverified. Integer primary-key sequence alignment was not reported; verify sequence values against current maxima before enabling inserts if the existing tables use sequences. Required-null counts were not supplied, although the preliminary nullability assessment is favorable.

## 7. Lineage, bridge, and migration planning

The supplied live facts report no `alembic_version` table in `public`. The current `migrations/env.py` no-history path runs the baseline guard before migration 0001; it does not infer or stamp a revision. If the public-schema no-history result is complete and the exact baseline guard passes, a separate bridge migration does **not** appear necessary: the intended chain is 0001 → 0002 → 0003 → 0004 → 0005.

That conclusion is conditional. Confirm there is no Alembic history in another schema or deployment record and inspect the exact schema details. If a prior history is found, do not stamp or replace it; recover its migration files and design a reviewed bridge from that actual parent revision.

A draft migration plan and disposable-copy rehearsal can be prepared. Do not execute against the live database until the exact compatibility and data checks, backup/recovery plan, and privacy effects below have been reviewed and approved.

## 8. Unresolved risks and human approvals

1. Obtain the full sanitized per-table inspection output or a signed DBA checklist: exact PostgreSQL types, lengths/timezone, nullability, defaults, PKs, unique indexes, FKs, checks, and index validity.
2. Obtain read-only aggregate results for duplicate keys, orphan references, required nulls, and sequence alignment. The summary provides counts and preliminary constraint compatibility, not these results.
3. Review actor-role aggregates and approve the visibility policy for the four historical notes and three messages. Specifically approve whether student-authored history should become public under 0002.
4. Define how the two existing accounts receive valid password hashes and university verification; migrations do not create credentials or verify identities.
5. Verify backup completion and restoration on a disposable copy, then rehearse revisions 0001–0005 and compare table counts and key constraints before requesting execution approval.
6. Review/harden the static guard gaps, especially migration 0005's behavior when partial pre-existing objects are encountered and the guard's incomplete checks for defaults, checks, indexes, and exact PostgreSQL types.

## 9. Final readiness

**REQUIRES REVIEW.** The supplied evidence supports preliminary baseline compatibility and the expected additive migration path, but the exact schema DDL and additional data-safety checks are not available here. No conflicting data has been reported; absence of conflicts has not been proven. Migration planning can proceed conditionally, but live execution requires the approvals and checks in §8.

## 10. Audit record and evidence provenance

- Live database inventory, row counts, missing elements, and preliminary compatibility assessment are developer-provided workstation evidence. This assistant did not connect to Supabase or independently query it.
- No migration has been run against the database, per the supplied evidence. No Alembic upgrade/downgrade, `init_db.py`, `Base.metadata.create_all()`, data mutation, or database connection was performed in this audit turn.
- Static source review covers `app/models/*.py`, `app/database.py`, `app/init_db.py`, `migrations/env.py`, `migrations/schema_guard.py`, revisions 0001–0005, `MIGRATIONS.md`, and `alembic.ini`.
- The previous report's DNS/network diagnostics describe the earlier assistant execution environment only. They are historical and are superseded as to database access by the developer-provided local workstation inspection; they do not invalidate the supplied live facts.

## 11. Historical connectivity note

In the prior audit environment, DNS and outbound network diagnostics failed. No database connection was made there. The current live inventory in §§1–2 is based solely on the sanitized developer-provided workstation evidence, not on a retry from this environment. No hostname, connection string, or credential is included in this report.
## 12. Phase 1 data integrity verification queries

### Execution and result status

The live facts and preliminary compatibility observations in §§1–4 are developer-provided workstation evidence. This assistant did **not** connect to the database and did **not** execute the SQL below. The previous audit environment had no visible network route or DNS; execute these checks from the developer's workstation against `postgres.public` using its existing approved connection and a least-privilege read-only role.

Run the applicable statements inside a read-only transaction:

```sql
BEGIN TRANSACTION READ ONLY;
-- Run the SELECT statements below.
ROLLBACK;
```

Do not export personal values. The duplicate queries below return only group/excess counts; the other data checks return aggregate counts or schema metadata.

| Check | Result available here | Expected healthy result |
| --- | --- | --- |
| Table names and row counts | Developer-provided facts in §2 | 10 listed baseline tables; counts sum to 40 |
| Baseline structure | Preliminary developer-provided assessment in §4 | Required columns/types/nullability/PK/FK/unique structures pass the schema guard |
| Duplicate exact unique keys | Pending | Zero duplicate groups and zero excess rows |
| Login-normalized collisions | Pending | Zero duplicates under `lower(email)` and `lower(university_identifier)`; zero cross-column email/identifier collisions |
| Existing-FK orphan counts | Pending | Zero for each FK; nullable FK nulls are not counted as orphans |
| Required-column null counts | Pending | Zero for each required column |
| User roles and history actors | Pending | Only expected roles; no unresolved actor IDs; student history count explicitly reviewed before making it public |
| Existing message visibility effects | Pending | Aggregate sender/visibility counts reviewed; any staff/unknown public messages scheduled to become private are approved |
| Sequence alignment | Pending | For each ascending owned sequence, its next value is greater than the table maximum |
| Exact constraints, indexes, defaults and FK validation state | Pending | Required indexes valid/ready, expected constraints present/validated, defaults match migration requirements |
| New workflow FKs from 0005 | Not applicable before 0005 | After a successful migration, zero orphan references |

### 12.1 Duplicate values

This returns counts only, not the duplicated identifiers. The seven exact-key checks mirror the required unique keys. `university_identifier` excludes `NULL` as requested.

```sql
WITH duplicate_checks AS (
    SELECT 'users.email' AS check_name,
           count(*)::bigint AS duplicate_groups,
           coalesce(sum(n - 1), 0)::bigint AS excess_rows
    FROM (SELECT count(*) AS n FROM public.users
          WHERE email IS NOT NULL GROUP BY email HAVING count(*) > 1) d
    UNION ALL
    SELECT 'users.university_identifier', count(*)::bigint,
           coalesce(sum(n - 1), 0)::bigint
    FROM (SELECT count(*) AS n FROM public.users
          WHERE university_identifier IS NOT NULL
          GROUP BY university_identifier HAVING count(*) > 1) d
    UNION ALL
    SELECT 'departments.name', count(*)::bigint,
           coalesce(sum(n - 1), 0)::bigint
    FROM (SELECT count(*) AS n FROM public.departments
          WHERE name IS NOT NULL GROUP BY name HAVING count(*) > 1) d
    UNION ALL
    SELECT 'concern_categories.code', count(*)::bigint,
           coalesce(sum(n - 1), 0)::bigint
    FROM (SELECT count(*) AS n FROM public.concern_categories
          WHERE code IS NOT NULL GROUP BY code HAVING count(*) > 1) d
    UNION ALL
    SELECT 'tickets.ticket_number', count(*)::bigint,
           coalesce(sum(n - 1), 0)::bigint
    FROM (SELECT count(*) AS n FROM public.tickets
          WHERE ticket_number IS NOT NULL GROUP BY ticket_number HAVING count(*) > 1) d
    UNION ALL
    SELECT 'staff_profiles.user_id', count(*)::bigint,
           coalesce(sum(n - 1), 0)::bigint
    FROM (SELECT count(*) AS n FROM public.staff_profiles
          WHERE user_id IS NOT NULL GROUP BY user_id HAVING count(*) > 1) d
    UNION ALL
    SELECT 'feedback.ticket_id', count(*)::bigint,
           coalesce(sum(n - 1), 0)::bigint
    FROM (SELECT count(*) AS n FROM public.feedback
          WHERE ticket_id IS NOT NULL GROUP BY ticket_id HAVING count(*) > 1) d
)
SELECT check_name, duplicate_groups, excess_rows
FROM duplicate_checks
ORDER BY check_name;
```

The application login code compares `lower(email)` and `lower(university_identifier)` after trimming the submitted identifier, while the database unique keys may be case-sensitive. Check collisions that would make normalized login ambiguous:

```sql
WITH normalized_checks AS (
    SELECT 'users.email lower-case collision' AS check_name,
           count(*)::bigint AS duplicate_groups,
           coalesce(sum(n - 1), 0)::bigint AS excess_rows
    FROM (SELECT count(*) AS n FROM public.users
          WHERE email IS NOT NULL GROUP BY lower(email) HAVING count(*) > 1) d
    UNION ALL
    SELECT 'users.university_identifier lower-case collision', count(*)::bigint,
           coalesce(sum(n - 1), 0)::bigint
    FROM (SELECT count(*) AS n FROM public.users
          WHERE university_identifier IS NOT NULL
          GROUP BY lower(university_identifier) HAVING count(*) > 1) d
)
SELECT check_name, duplicate_groups, excess_rows
FROM normalized_checks
ORDER BY check_name;

SELECT count(*)::bigint AS cross_column_login_collision_pairs
FROM public.users AS email_user
JOIN public.users AS id_user
  ON lower(email_user.email) = lower(id_user.university_identifier)
 AND email_user.id <> id_user.id
WHERE id_user.university_identifier IS NOT NULL;
```

**Healthy:** all counts are zero. A nonzero exact duplicate group indicates an existing uniqueness failure or that the expected index is absent/invalid; it can block any bridge or constraint creation. A normalized or cross-column collision may not block DDL if raw unique indexes are valid, but can make login resolve ambiguously and requires account-owner review before enabling authentication.

### 12.2 Orphan foreign-key references

The following checks cover every FK declared by the current baseline models/schema guard. Nullable FK values are excluded; required-column nulls are checked separately.

```sql
WITH orphan_checks AS (
    SELECT 'routing_rules.category_id -> concern_categories.id' AS fk, count(*)::bigint AS orphan_rows
    FROM public.routing_rules x LEFT JOIN public.concern_categories p ON p.id = x.category_id
    WHERE x.category_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'routing_rules.department_id -> departments.id', count(*)::bigint
    FROM public.routing_rules x LEFT JOIN public.departments p ON p.id = x.department_id
    WHERE x.department_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'staff_profiles.user_id -> users.id', count(*)::bigint
    FROM public.staff_profiles x LEFT JOIN public.users p ON p.id = x.user_id
    WHERE x.user_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'staff_profiles.department_id -> departments.id', count(*)::bigint
    FROM public.staff_profiles x LEFT JOIN public.departments p ON p.id = x.department_id
    WHERE x.department_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'tickets.student_id -> users.id', count(*)::bigint
    FROM public.tickets x LEFT JOIN public.users p ON p.id = x.student_id
    WHERE x.student_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'tickets.category_id -> concern_categories.id', count(*)::bigint
    FROM public.tickets x LEFT JOIN public.concern_categories p ON p.id = x.category_id
    WHERE x.category_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'tickets.department_id -> departments.id', count(*)::bigint
    FROM public.tickets x LEFT JOIN public.departments p ON p.id = x.department_id
    WHERE x.department_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'tickets.assigned_staff_id -> staff_profiles.id', count(*)::bigint
    FROM public.tickets x LEFT JOIN public.staff_profiles p ON p.id = x.assigned_staff_id
    WHERE x.assigned_staff_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'tickets.parent_ticket_id -> tickets.id', count(*)::bigint
    FROM public.tickets x LEFT JOIN public.tickets p ON p.id = x.parent_ticket_id
    WHERE x.parent_ticket_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'attachments.ticket_id -> tickets.id', count(*)::bigint
    FROM public.attachments x LEFT JOIN public.tickets p ON p.id = x.ticket_id
    WHERE x.ticket_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'attachments.uploaded_by -> users.id', count(*)::bigint
    FROM public.attachments x LEFT JOIN public.users p ON p.id = x.uploaded_by
    WHERE x.uploaded_by IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'feedback.ticket_id -> tickets.id', count(*)::bigint
    FROM public.feedback x LEFT JOIN public.tickets p ON p.id = x.ticket_id
    WHERE x.ticket_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'ticket_history.ticket_id -> tickets.id', count(*)::bigint
    FROM public.ticket_history x LEFT JOIN public.tickets p ON p.id = x.ticket_id
    WHERE x.ticket_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'ticket_history.actor_user_id -> users.id', count(*)::bigint
    FROM public.ticket_history x LEFT JOIN public.users p ON p.id = x.actor_user_id
    WHERE x.actor_user_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'ticket_messages.ticket_id -> tickets.id', count(*)::bigint
    FROM public.ticket_messages x LEFT JOIN public.tickets p ON p.id = x.ticket_id
    WHERE x.ticket_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'ticket_messages.sender_id -> users.id', count(*)::bigint
    FROM public.ticket_messages x LEFT JOIN public.users p ON p.id = x.sender_id
    WHERE x.sender_id IS NOT NULL AND p.id IS NULL
)
SELECT fk, orphan_rows FROM orphan_checks ORDER BY fk;
```

The following FKs are introduced by 0005; the current reported schema lacks their tables/column, so do not run this block before those objects exist. Run it after a separately approved migration or against a disposable rehearsal database:

```sql
WITH orphan_checks AS (
    SELECT 'ticket_submissions.student_id -> users.id' AS fk, count(*)::bigint AS orphan_rows
    FROM public.ticket_submissions x LEFT JOIN public.users p ON p.id = x.student_id
    WHERE x.student_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'tickets.submission_id -> ticket_submissions.id', count(*)::bigint
    FROM public.tickets x LEFT JOIN public.ticket_submissions p ON p.id = x.submission_id
    WHERE x.submission_id IS NOT NULL AND p.id IS NULL
    UNION ALL
    SELECT 'revoked_tokens.user_id -> users.id', count(*)::bigint
    FROM public.revoked_tokens x LEFT JOIN public.users p ON p.id = x.user_id
    WHERE x.user_id IS NOT NULL AND p.id IS NULL
)
SELECT fk, orphan_rows FROM orphan_checks ORDER BY fk;
```

**Healthy:** zero orphan rows for every current FK. A nonzero count means the FK is missing/unvalidated or the data is inconsistent; adding/validating the FK can fail and must block migration approval until reconciled. For 0005, the tables start empty and `tickets.submission_id` is nullable, so no existing orphan is expected from the reported counts, but the post-migration check is still required.

### 12.3 Required-column NULL counts

This covers the non-null columns in the baseline guard. It intentionally excludes nullable fields such as `users.university_identifier`, `users.password_hash`, `ticket_history.actor_user_id`, `ticket_history.note`, `tickets.department_id`, `tickets.assigned_staff_id`, `tickets.parent_ticket_id`, and `tickets.submission_id`.

```sql
WITH null_checks AS (
    SELECT 'concern_categories.code' AS column_name, count(*) FILTER (WHERE code IS NULL)::bigint AS null_rows FROM public.concern_categories
    UNION ALL SELECT 'concern_categories.label', count(*) FILTER (WHERE label IS NULL)::bigint FROM public.concern_categories
    UNION ALL SELECT 'concern_categories.is_active', count(*) FILTER (WHERE is_active IS NULL)::bigint FROM public.concern_categories
    UNION ALL SELECT 'departments.name', count(*) FILTER (WHERE name IS NULL)::bigint FROM public.departments
    UNION ALL SELECT 'departments.is_active', count(*) FILTER (WHERE is_active IS NULL)::bigint FROM public.departments
    UNION ALL SELECT 'users.email', count(*) FILTER (WHERE email IS NULL)::bigint FROM public.users
    UNION ALL SELECT 'users.full_name', count(*) FILTER (WHERE full_name IS NULL)::bigint FROM public.users
    UNION ALL SELECT 'users.role', count(*) FILTER (WHERE role IS NULL)::bigint FROM public.users
    UNION ALL SELECT 'users.is_active', count(*) FILTER (WHERE is_active IS NULL)::bigint FROM public.users
    UNION ALL SELECT 'routing_rules.category_id', count(*) FILTER (WHERE category_id IS NULL)::bigint FROM public.routing_rules
    UNION ALL SELECT 'routing_rules.department_id', count(*) FILTER (WHERE department_id IS NULL)::bigint FROM public.routing_rules
    UNION ALL SELECT 'routing_rules.priority_policy', count(*) FILTER (WHERE priority_policy IS NULL)::bigint FROM public.routing_rules
    UNION ALL SELECT 'routing_rules.is_active', count(*) FILTER (WHERE is_active IS NULL)::bigint FROM public.routing_rules
    UNION ALL SELECT 'staff_profiles.user_id', count(*) FILTER (WHERE user_id IS NULL)::bigint FROM public.staff_profiles
    UNION ALL SELECT 'staff_profiles.department_id', count(*) FILTER (WHERE department_id IS NULL)::bigint FROM public.staff_profiles
    UNION ALL SELECT 'staff_profiles.is_available', count(*) FILTER (WHERE is_available IS NULL)::bigint FROM public.staff_profiles
    UNION ALL SELECT 'tickets.ticket_number', count(*) FILTER (WHERE ticket_number IS NULL)::bigint FROM public.tickets
    UNION ALL SELECT 'tickets.student_id', count(*) FILTER (WHERE student_id IS NULL)::bigint FROM public.tickets
    UNION ALL SELECT 'tickets.category_id', count(*) FILTER (WHERE category_id IS NULL)::bigint FROM public.tickets
    UNION ALL SELECT 'tickets.description', count(*) FILTER (WHERE description IS NULL)::bigint FROM public.tickets
    UNION ALL SELECT 'tickets.priority', count(*) FILTER (WHERE priority IS NULL)::bigint FROM public.tickets
    UNION ALL SELECT 'tickets.status', count(*) FILTER (WHERE status IS NULL)::bigint FROM public.tickets
    UNION ALL SELECT 'tickets.created_at', count(*) FILTER (WHERE created_at IS NULL)::bigint FROM public.tickets
    UNION ALL SELECT 'tickets.updated_at', count(*) FILTER (WHERE updated_at IS NULL)::bigint FROM public.tickets
    UNION ALL SELECT 'attachments.ticket_id', count(*) FILTER (WHERE ticket_id IS NULL)::bigint FROM public.attachments
    UNION ALL SELECT 'attachments.uploaded_by', count(*) FILTER (WHERE uploaded_by IS NULL)::bigint FROM public.attachments
    UNION ALL SELECT 'attachments.storage_path', count(*) FILTER (WHERE storage_path IS NULL)::bigint FROM public.attachments
    UNION ALL SELECT 'attachments.file_name', count(*) FILTER (WHERE file_name IS NULL)::bigint FROM public.attachments
    UNION ALL SELECT 'attachments.file_type', count(*) FILTER (WHERE file_type IS NULL)::bigint FROM public.attachments
    UNION ALL SELECT 'attachments.file_size', count(*) FILTER (WHERE file_size IS NULL)::bigint FROM public.attachments
    UNION ALL SELECT 'attachments.created_at', count(*) FILTER (WHERE created_at IS NULL)::bigint FROM public.attachments
    UNION ALL SELECT 'feedback.ticket_id', count(*) FILTER (WHERE ticket_id IS NULL)::bigint FROM public.feedback
    UNION ALL SELECT 'feedback.submitted_at', count(*) FILTER (WHERE submitted_at IS NULL)::bigint FROM public.feedback
    UNION ALL SELECT 'ticket_history.ticket_id', count(*) FILTER (WHERE ticket_id IS NULL)::bigint FROM public.ticket_history
    UNION ALL SELECT 'ticket_history.new_state', count(*) FILTER (WHERE new_state IS NULL)::bigint FROM public.ticket_history
    UNION ALL SELECT 'ticket_history.created_at', count(*) FILTER (WHERE created_at IS NULL)::bigint FROM public.ticket_history
    UNION ALL SELECT 'ticket_messages.ticket_id', count(*) FILTER (WHERE ticket_id IS NULL)::bigint FROM public.ticket_messages
    UNION ALL SELECT 'ticket_messages.sender_id', count(*) FILTER (WHERE sender_id IS NULL)::bigint FROM public.ticket_messages
    UNION ALL SELECT 'ticket_messages.message', count(*) FILTER (WHERE message IS NULL)::bigint FROM public.ticket_messages
    UNION ALL SELECT 'ticket_messages.is_internal', count(*) FILTER (WHERE is_internal IS NULL)::bigint FROM public.ticket_messages
    UNION ALL SELECT 'ticket_messages.created_at', count(*) FILTER (WHERE created_at IS NULL)::bigint FROM public.ticket_messages
)
SELECT column_name, null_rows FROM null_checks ORDER BY column_name;
```

`ticket_history.is_internal` is absent by supplied evidence, so it is intentionally not queried before 0002. After the relevant revisions, check the new required columns with:

```sql
SELECT 'users.is_identity_verified' AS column_name, count(*) FILTER (WHERE is_identity_verified IS NULL)::bigint AS null_rows FROM public.users
UNION ALL SELECT 'ticket_history.is_internal', count(*) FILTER (WHERE is_internal IS NULL)::bigint FROM public.ticket_history
UNION ALL SELECT 'ticket_submissions.id', count(*) FILTER (WHERE id IS NULL)::bigint FROM public.ticket_submissions
UNION ALL SELECT 'ticket_submissions.student_id', count(*) FILTER (WHERE student_id IS NULL)::bigint FROM public.ticket_submissions
UNION ALL SELECT 'ticket_submissions.idempotency_key', count(*) FILTER (WHERE idempotency_key IS NULL)::bigint FROM public.ticket_submissions
UNION ALL SELECT 'ticket_submissions.original_concern', count(*) FILTER (WHERE original_concern IS NULL)::bigint FROM public.ticket_submissions
UNION ALL SELECT 'ticket_submissions.analysis', count(*) FILTER (WHERE analysis IS NULL)::bigint FROM public.ticket_submissions
UNION ALL SELECT 'ticket_submissions.created_at', count(*) FILTER (WHERE created_at IS NULL)::bigint FROM public.ticket_submissions
UNION ALL SELECT 'revoked_tokens.jti', count(*) FILTER (WHERE jti IS NULL)::bigint FROM public.revoked_tokens
UNION ALL SELECT 'revoked_tokens.user_id', count(*) FILTER (WHERE user_id IS NULL)::bigint FROM public.revoked_tokens
UNION ALL SELECT 'revoked_tokens.expires_at', count(*) FILTER (WHERE expires_at IS NULL)::bigint FROM public.revoked_tokens
UNION ALL SELECT 'revoked_tokens.revoked_at', count(*) FILTER (WHERE revoked_at IS NULL)::bigint FROM public.revoked_tokens;
```

**Healthy:** zero null rows for required columns. Nonzero values in baseline required columns indicate divergence and may fail the schema guard or a constraint addition. `password_hash` and `tickets.submission_id` are intentionally nullable; null hashes mean those existing accounts need a separately approved credential setup path, not a migration backfill.

### 12.4 Roles and existing note/message visibility

The following aggregates reveal no personal records. `users.role` values are classified so unknown spellings/case/whitespace do not expose individual accounts:

```sql
SELECT CASE
         WHEN role IS NULL THEN 'NULL_ROLE'
         WHEN role = 'STUDENT' THEN 'STUDENT'
         WHEN role = 'STAFF' THEN 'STAFF'
         WHEN role = 'ADMIN' THEN 'ADMIN'
         ELSE 'UNEXPECTED_OR_NONCANONICAL_ROLE'
       END AS role_class,
       count(*)::bigint AS users
FROM public.users
GROUP BY 1
ORDER BY 1;

SELECT CASE
         WHEN h.actor_user_id IS NULL THEN 'NULL_ACTOR'
         WHEN u.id IS NULL THEN 'UNRESOLVED_ACTOR'
         WHEN upper(u.role) = 'STUDENT' THEN 'STUDENT_ACTOR'
         WHEN upper(u.role) = 'STAFF' THEN 'STAFF_ACTOR'
         WHEN upper(u.role) = 'ADMIN' THEN 'ADMIN_ACTOR'
         ELSE 'OTHER_OR_NULL_ROLE_ACTOR'
       END AS actor_class,
       count(*)::bigint AS history_rows,
       count(*) FILTER (WHERE u.id IS NOT NULL AND upper(u.role) = 'STUDENT')::bigint AS rows_0002_will_make_public,
       count(*) FILTER (WHERE h.actor_user_id IS NULL OR u.id IS NULL OR upper(u.role) IS DISTINCT FROM 'STUDENT')::bigint AS rows_0002_will_keep_or_make_private
FROM public.ticket_history h
LEFT JOIN public.users u ON u.id = h.actor_user_id
GROUP BY 1
ORDER BY 1;

SELECT CASE
         WHEN m.sender_id IS NULL THEN 'NULL_SENDER'
         WHEN u.id IS NULL THEN 'UNRESOLVED_SENDER'
         WHEN upper(u.role) = 'STUDENT' THEN 'STUDENT_SENDER'
         WHEN upper(u.role) = 'STAFF' THEN 'STAFF_SENDER'
         WHEN upper(u.role) = 'ADMIN' THEN 'ADMIN_SENDER'
         ELSE 'OTHER_OR_NULL_ROLE_SENDER'
       END AS sender_class,
       m.is_internal,
       count(*)::bigint AS message_rows,
       count(*) FILTER (
         WHERE m.is_internal IS DISTINCT FROM TRUE
           AND (m.sender_id IS NULL OR u.id IS NULL OR upper(u.role) IS DISTINCT FROM 'STUDENT')
       )::bigint AS rows_0004_will_change_to_private
FROM public.ticket_messages m
LEFT JOIN public.users u ON u.id = m.sender_id
GROUP BY 1, 2
ORDER BY 1, 2;
```

`ticket_history.is_internal` is currently absent, so no existing history visibility value can be read. The first classification query predicts revision 0002's exact role-based split: student actors are made public; null/unresolved/non-student actors are private. Review and explicitly approve the public count before migration. Revision 0004 retains student-authored message visibility but sets null/unresolved/non-student message rows private. Unexpected role classes can make authorization and classification differ from policy and require investigation. Any unapproved student-history publicization or staff/unknown public-message change should block migration approval.

### 12.5 Sequences, constraints, indexes, defaults, and Alembic history

This catalog query identifies all owned SERIAL/IDENTITY sequences without changing them:

```sql
SELECT c.table_name,
       c.column_name,
       c.is_identity,
       c.identity_generation,
       c.column_default,
       pg_catalog.pg_get_serial_sequence(
         format('%I.%I', c.table_schema, c.table_name), c.column_name
       ) AS owned_sequence
FROM information_schema.columns c
WHERE c.table_schema = 'public'
  AND pg_catalog.pg_get_serial_sequence(
        format('%I.%I', c.table_schema, c.table_name), c.column_name
      ) IS NOT NULL
ORDER BY c.table_name, c.ordinal_position;
```

Generate a read-only state query for each owned sequence returned above. Copy/run only the generated `SELECT` statements; this generator itself does not read or change sequence state:

```sql
WITH owned AS (
    SELECT c.table_name,
           c.column_name,
           pg_catalog.pg_get_serial_sequence(
             format('%I.%I', c.table_schema, c.table_name), c.column_name
           ) AS sequence_name
    FROM information_schema.columns c
    WHERE c.table_schema = 'public'
)
SELECT format(
         'SELECT %L AS table_column, (SELECT max(%I) FROM %I.%I) AS max_id, last_value, is_called FROM %s;',
         table_name || '.' || column_name,
         column_name,
         'public',
         table_name,
         sequence_name::regclass
       ) AS read_only_sequence_state_query
FROM owned
WHERE sequence_name IS NOT NULL
ORDER BY table_name, column_name;
```

For ascending sequences, if the table has rows, `is_called = true` requires `last_value >= max_id`; if `is_called = false`, require `last_value > max_id` because the next `nextval()` returns `last_value` itself. A sequence behind that boundary can generate a duplicate PK on a later insert. No `setval()` or sequence mutation is permitted in this audit; report the mismatch for an approved repair plan.

Inspect exact existing columns and defaults (no row values):

```sql
SELECT table_name, column_name, data_type, udt_name, character_maximum_length,
       is_nullable, column_default, is_identity, identity_generation, datetime_precision
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = ANY (ARRAY[
    'users','staff_profiles','departments','concern_categories','routing_rules',
    'tickets','ticket_history','ticket_messages','attachments','feedback',
    'ticket_submissions','revoked_tokens'
  ]::text[])
ORDER BY table_name, ordinal_position;
```

Inspect PK, unique, FK and check constraints, including whether PostgreSQL has validated each constraint:

```sql
SELECT t.relname AS table_name,
       c.conname,
       CASE c.contype WHEN 'p' THEN 'PRIMARY KEY' WHEN 'u' THEN 'UNIQUE'
            WHEN 'f' THEN 'FOREIGN KEY' WHEN 'c' THEN 'CHECK' ELSE c.contype::text END AS constraint_type,
       c.convalidated,
       pg_catalog.pg_get_constraintdef(c.oid, true) AS definition
FROM pg_catalog.pg_constraint c
JOIN pg_catalog.pg_class t ON t.oid = c.conrelid
JOIN pg_catalog.pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname = 'public'
  AND t.relname = ANY (ARRAY[
    'users','staff_profiles','departments','concern_categories','routing_rules',
    'tickets','ticket_history','ticket_messages','attachments','feedback',
    'ticket_submissions','revoked_tokens'
  ]::text[])
ORDER BY t.relname, c.contype, c.conname;

SELECT t.relname AS table_name,
       i.relname AS index_name,
       x.indisprimary,
       x.indisunique,
       x.indisvalid,
       x.indisready,
       pg_catalog.pg_get_indexdef(i.oid) AS definition
FROM pg_catalog.pg_index x
JOIN pg_catalog.pg_class t ON t.oid = x.indrelid
JOIN pg_catalog.pg_namespace n ON n.oid = t.relnamespace
JOIN pg_catalog.pg_class i ON i.oid = x.indexrelid
WHERE n.nspname = 'public'
  AND t.relname = ANY (ARRAY[
    'users','staff_profiles','departments','concern_categories','routing_rules',
    'tickets','ticket_history','ticket_messages','attachments','feedback',
    'ticket_submissions','revoked_tokens'
  ]::text[])
ORDER BY t.relname, i.relname;

SELECT pg_catalog.to_regclass('public.alembic_version') AS alembic_version_table;
```

The final query should return `NULL` according to the supplied evidence. Only if it returns a relation should an operator run `SELECT version_num FROM public.alembic_version;` in the same read-only transaction.

**Healthy:** required unique indexes exist and are `indisunique`, `indisvalid`, and `indisready`; primary/unique/FK constraints match model/migration definitions; FKs are `convalidated`; server defaults match the relevant revisions (`users.is_identity_verified=false` after 0003, `ticket_history.is_internal=true` after 0002/0004, `ticket_messages.is_internal=true` after 0004, and timestamp defaults where defined). Missing defaults/indexes on skipped baseline tables may remain unrepaired by 0001; missing/invalid FKs, duplicate keys, or conflicting object names can block migration or leave unsafe schema. Compare actual definitions with the migration files; do not infer a pass merely from object names.

### 12.6 Result handling and migration gate

**Actual results available:** only the developer-provided table inventory, row counts, absent Alembic table, list of missing fields/tables, and preliminary baseline compatibility summary in §§1–4.

**Pending workstation checks:** every SQL query in §§12.1–12.5. No duplicate, orphan, required-null, role/visibility, sequence, exact-default, index-validity, or constraint-validation result is available in this report. The supplied 40-row total does not answer those checks.

Any nonzero orphan/null count, exact duplicate group, invalid required index, unvalidated/missing required FK, sequence behind `max(id)`, unexpected role, or unapproved privacy transition must be investigated before migration approval. Keep the outputs aggregate-only and append the sanitized counts/definitions to this report; do not paste personal values or credentials.
