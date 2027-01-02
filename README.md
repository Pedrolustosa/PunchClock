# PunchClock

Time clock control system where employees clock in and out each day, registering their entry, lunch break and exit times, so HR managers can track attendance and review each employee's worked hours.

![Python](https://img.shields.io/badge/Python_3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)
![Alembic](https://img.shields.io/badge/Alembic-6BA81E?style=for-the-badge&logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?style=for-the-badge&logo=pydantic&logoColor=white)
![JWT](https://img.shields.io/badge/JWT-000000?style=for-the-badge&logo=jsonwebtokens&logoColor=white)
![openpyxl](https://img.shields.io/badge/openpyxl-217346?style=for-the-badge&logo=python&logoColor=white)
![ReportLab](https://img.shields.io/badge/ReportLab-EC1C24?style=for-the-badge&logo=python&logoColor=white)
![Swagger](https://img.shields.io/badge/Swagger-85EA2D?style=for-the-badge&logo=swagger&logoColor=black)
![Pytest](https://img.shields.io/badge/Pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)
![Ruff](https://img.shields.io/badge/Ruff-D7FF64?style=for-the-badge&logo=ruff&logoColor=black)

![Angular](https://img.shields.io/badge/Angular_22-DD0031?style=for-the-badge&logo=angular&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-007ACC?style=for-the-badge&logo=typescript&logoColor=white)
![RxJS](https://img.shields.io/badge/RxJS-B7178C?style=for-the-badge&logo=reactivex&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white)
![Sass](https://img.shields.io/badge/Sass-CC6699?style=for-the-badge&logo=sass&logoColor=white)
![Vitest](https://img.shields.io/badge/Vitest-6E9F18?style=for-the-badge&logo=vitest&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?style=for-the-badge&logo=github-actions&logoColor=white)

## Features

**Time clock**

- **Punches:** entry, lunch start, lunch end and exit, in that order, with the time taken from the server.
- **Daily dashboard:** the day's status, punches, worked time and lunch time.
- **Work schedules:** start and end times, lunch break, tolerance and work days for each employee.
- **Monthly timesheet:** days, punches and totals for the month, ready to print.
- **Balance:** expected and worked time per day. A difference within the tolerance counts as zero; beyond it, the whole difference counts.
- **Hour bank:** the sum of the monthly balances plus manual credits and debits.

**Corrections and absences**

- **Adjustment requests:** employees ask to add, change or remove a punch within the adjustment window, and can cancel a pending request.
- **Adjustment approvals:** managers and Admins approve or reject requests. Approved changes show up in the timesheet.
- **Absences:** vacation, medical certificate, justified absence and compensation. Overlapping absences are refused.
- **Holidays:** a holiday calendar, with an import of Brazilian national holidays. A holiday takes precedence over an absence.
- **Month close:** freezes a month's values. Changes that affect a closed month are refused until it is reopened.

**Management**

- **Employees:** create, edit and deactivate employees and assign their roles and manager. Safeguards keep the last Admin active and stop Admins from demoting themselves. Only an Admin can grant the Admin role or change an Admin's roles.
- **Team managers:** a Manager sees and acts only on their direct team. A Senior manager also sees the teams of every manager below them.
- **Reports:** monthly summary, hour bank balances and occurrences, with filters and sorting.
- **Exports:** reports and timesheets as PDF, XLSX or CSV. Cells cannot run as formulas.
- **Team dashboard:** real-time status of the team, late arrivals and a monthly summary.
- **Inconsistencies:** detects unusual punch patterns, lets managers dismiss and restore findings, and can explain a finding with AI. Each reviewer can ask for up to `AI_EXPLAIN_LIMIT_PER_HOUR` explanations per hour, counting calls where the provider fails; past the limit the API answers 429 with `Retry-After` and calls nothing. The explanation text is still never saved.
- **Audit log:** a filterable record of sensitive operations, without passwords, tokens, coordinates or AI text.
- **Notifications:** in-app notices for adjustments, absences, hour bank entries, month closes and incomplete days.
- **Geolocation:** work sites with a radius and three modes:
  - `Off`: no location is collected;
  - `Record`: location is stored with the punch;
  - `Enforce`: punches outside a work site are refused.

  Employees see a notice before the first collection. Managers review locations, and Admins can delete old coordinates.

**Platform**

- **Sessions:**
  - the access token is kept in memory only;
  - the signed-in user's name, email and roles are kept in memory only and loaded from `GET /api/users/me` after sign-in and after the silent refresh when the page opens; nothing about the user is written to `localStorage` or `sessionStorage`;
  - the refresh token is an `HttpOnly` cookie that rotates on each use;
  - a reused refresh token signs the user out everywhere;
  - repeated failed sign-ins are rate limited.
- **Languages:** Portuguese and English.

### Limitations

- **Shifts that cross midnight are not supported.** A work day is the civil date in `WORK_TIME_ZONE`, and a work schedule needs its end time after its start time on the same day. A shift such as 22:00 to 06:00 is split across two dates, so each date shows an incomplete day that needs a manual adjustment. Night shifts need days keyed by shift start; that is planned but not implemented.

## Roles

| Role | Access |
|---|---|
| Employee | Own punches, dashboard, schedule, timesheet, hour bank, adjustment requests and notifications |
| Manager | Everything an Employee has, plus approvals, timesheets, hour bank, reports, exports, team dashboard, inconsistencies and location review for their direct team |
| Senior manager | Everything a Manager has, for their direct team and every team below it |
| HR | Everything a Manager has, for all employees, plus schedules, absences, holidays, hour bank entries, month close, and creating and editing employees. HR cannot grant the Admin role, change an Admin's roles, or deactivate employees |
| Admin | Everything HR has, plus deactivating employees, the Admin role, the audit log and geolocation settings |

People who sign up on their own get the Employee role.

A role change takes effect on the user's next request: the client renews the session in the background and picks up the new roles.

## Sessions and tokens

Every authenticated request checks the user in the database, in one query. The server refuses it with 401 when:

- the user no longer exists;
- the user is inactive;
- the token's session version differs from the user's.

Access checks use the roles stored in the database, not the roles written in the token.

Each user has a session version, and every access token carries it in the `sv` claim. Tokens issued before this change have no `sv` and count as version 0.

| Event | Session version | Refresh tokens |
|---|---|---|
| Deactivating the user | Goes up | All revoked |
| Rejecting a registration | Goes up | All revoked |
| Adding or removing a role, including in the employee edit | Goes up | Kept |
| Changing your own password | Unchanged | All but the current session revoked |

When the version goes up, every access token already issued stops working on the next request. After a role change the client renews the session once and continues with the new roles. After a deactivation the renewal fails and the client returns to the sign-in page.

When you change your own password, the current session keeps working. Other devices cannot renew their sessions, but an access token they already hold keeps working until it expires, for at most `ACCESS_TOKEN_EXPIRE_MINUTES` (30 minutes by default).

The browser sends the refresh cookie only to `/api/auth`, so a password change made from the web app cannot tell which session is current. In that case every refresh token is revoked, and the web app asks you to sign in again when the access token expires or the page reloads.

Signing out revokes only the current session's refresh token.

## Audit log

Admins see the audit log at `/audit` and can filter it by type and action. Each event keeps the actor's and the affected person's names as they were at that moment. An event is saved in the same transaction as the change it describes.

Sign-in and profile events:

| Action | Actor | Details |
|---|---|---|
| `Auth.LoginSucceeded` | The user | none |
| `Auth.LoginFailed` | The account's owner, or none when the email has no account | `reason` (`InvalidCredentials`, `Inactive`, `Pending` or `Rejected`) and `emailHash`, the first 16 hex digits of the SHA-256 of the email in lower case |
| `Auth.LoggedOut` | The user | none |
| `Auth.RefreshReuseDetected` | The owner of the reused refresh token | none; all of that user's refresh tokens are revoked |
| `Profile.Updated` | The user | `changedFields`, the names of the changed fields (`name`, `phone`), without old or new values |
| `Profile.PasswordChanged` | The user | none |

A failed sign-in and a detected refresh token reuse are saved before the API answers with the error, so the rollback of the request does not remove them. An event without an actor shows **System** as the actor.

No event ever stores a password, a password hash, a token, the email as typed or the values of profile fields. People sometimes type their password into the email field, so a failed sign-in keeps only a short hash of the email.

Text that people type is not copied into the audit log either. For notes and reasons (absences, adjustment requests and decisions, hour bank entries, dismissed and restored inconsistencies, and rejected registrations), an event keeps only `hasNote`, whether there was any text, and `noteLength`, its number of characters. The audit screen shows them as "Note: yes, 42 characters". The text itself stays in its own table. A registration rejection reason is not stored anywhere else, so it is no longer kept.

Not audited, on purpose:

- **Punches:** each punch is already the record of what happened, with its time and origin.
- **Successful session renewals:** the client renews the session every few minutes, so these events would bury the others. Sign-in, sign-out and refresh token reuse are recorded.
- **Attempts blocked by the sign-in limits:** the limit is checked before the password, so these attempts are not evaluated. Recording them would let anyone grow the table without bound. Only the failures that count toward the limits are recorded.
- **Reads and searches.**
- **Reusing a refresh token within 30 seconds of its rotation:** this is treated as two tabs renewing at once, not as an attack.

## Privacy and retention

> **The legal basis and the retention periods are the data controller's decision.** Define them with your legal team or your data protection officer (DPO) before you go to production. The defaults below are technical choices, not legal advice. Working time records, for example, are usually kept for about 5 years under labor law.

### What is kept and for how long

| Data | Retention in this app | How to purge |
|---|---|---|
| Punches | Kept; they are the working time record | Never purged by the app |
| Absences and medical certificates | Kept, with the note typed by the person (which may hold health data, such as a CID code). No file is stored | Never purged by the app |
| Adjustment requests and decisions | Kept, with the reason and the decision note | Never purged by the app |
| Audit log | Forever by default (`RETENTION_AUDIT_DAYS=0`). When set, at least 365 days | `purge` command |
| Notifications | `RETENTION_NOTIFICATIONS_DAYS`, 180 days by default, read or not | `purge` command |
| Refresh tokens | `RETENTION_REFRESH_TOKENS_DAYS` after the token expired or was revoked, 30 days by default. A valid token is never deleted | `purge` command |
| Former employees | Identity kept until anonymized. Anonymization is allowed after `ANONYMIZATION_MIN_DAYS` without activity, 1825 days (5 years) by default | [Anonymization](#anonymizing-former-employees), on the Employees screen or with the `anonymize` command |
| Punch coordinates | Until an Admin deletes them | Geolocation screen: coordinates older than 30 to 3650 days. The `purge` command does not touch them |

The `purge` command never deletes punches, absences, adjustments, hour bank entries, month closures or schedules.

### Updating to migration 0022

> **Back up `app.db` before you run `alembic upgrade head`.** For example, stop the API and run `cp app.db app.db.bak` in `PunchClockServer`.

Migration 0022 removes the typed text from the audit events saved before this version and stores `hasNote` and `noteLength` in its place. The other fields of each event stay as they were. It works in batches of 500 events, and running it again changes nothing. Its downgrade does nothing: the text cannot be put back into the audit log, but it is still in the business tables, except for the registration rejection reasons, which only the audit log held.

**This migration is the only exception to the rule that a saved audit event is never changed.** No code in the app edits an event. Deleting old events is a different thing: only the `purge` command does it, and only when `RETENTION_AUDIT_DAYS` is set.

### Running the purge

From `PunchClockServer`, with the virtual environment active:

```bash
python -m punch_clock.maintenance purge --dry-run
python -m punch_clock.maintenance purge
```

The command reads the same `.env` as the API and does not need the API to be running. It prints what it deleted, for example `notificações: 12, tokens: 30, auditoria: 0`. `--dry-run` only counts and deletes nothing.

- Each table is deleted in its own transaction.
- Each real run records one `Maintenance.Purged` audit event with the counts. Its actor is **System**. A dry run records nothing.
- Running it twice in a row deletes nothing the second time.
- The exit code is `0` on success, `1` when the database fails and `2` when the configuration is invalid, for example `RETENTION_AUDIT_DAYS=90`.

### Scheduling the purge

The app has no scheduler. Run the command once a day with the system scheduler, from the `PunchClockServer` folder, so that the relative `DATABASE_URL` in `.env` points to the right file.

Linux, with `cron` (`crontab -e`), every day at 03:30:

```cron
30 3 * * * cd /opt/punchclock/PunchClockServer && .venv/bin/python -m punch_clock.maintenance purge >> /var/log/punchclock-purge.log 2>&1
```

Windows, with the Task Scheduler, every day at 03:30:

```powershell
schtasks /Create /TN "PunchClock purge" /SC DAILY /ST 03:30 /TR "cmd /c cd /d C:\PunchClock\PunchClockServer && .venv\Scripts\python.exe -m punch_clock.maintenance purge >> purge.log 2>&1"
```

In the Task Scheduler window you can also create a basic task with `C:\PunchClock\PunchClockServer\.venv\Scripts\python.exe` as the program, `-m punch_clock.maintenance purge` as the arguments and `C:\PunchClock\PunchClockServer` in **Start in**. Change the paths to where the app is installed.

### Anonymizing former employees

> **Anonymization cannot be undone.** Run a backup first (`python -m punch_clock.maintenance backup --to <folder>`). The only way back is to restore that backup, which also undoes everything recorded after it.

An Admin can anonymize an employee who has left, on the Employees screen (**Anonymize**, then type `ANONIMIZAR` or `ANONYMIZE`), with `POST /api/employees/{id}/anonymize`, or with the `anonymize` command. The request needs a `reasonCode`: `RetentionElapsed`, `DataSubjectRequest` or `Other`. There is no free text field.

The app refuses with `409` and an error code when:

- the employee is still active, or the registration is still pending (a rejected registration can be anonymized);
- a month with punches, absences, adjustments or hour bank entries is not closed (the error lists the months);
- an adjustment request is waiting for a decision;
- the employee is already anonymized;
- the last activity is more recent than `ANONYMIZATION_MIN_DAYS` (1825 days by default). The last activity is the latest punch, absence, adjustment, hour bank entry, deactivation, rejection or sign-in.

An Admin cannot anonymize their own account (`403`).

**What is removed**, in one transaction:

- name, replaced by `Ex-funcionário` and a 6-character code; email, replaced by `anonymized-{id}@anonymized.invalid`, which can never be used to sign up; phone, registration number and job title;
- the password, replaced by a random one nobody knows, and all sessions, refresh tokens, sign-in attempts and the person's notifications. The account can no longer sign in;
- the location notice acknowledgement and the coordinates of every punch;
- the texts typed by the person or about them: absence notes, adjustment reasons and decision notes, hour bank reasons, inconsistency dismissal notes;
- the name and email saved in the audit log and in other records (dismissals made by the person, manager names in other employees' events, the employee name in their managers' notifications).

**What is kept:** the user id, department, roles, punch times, absences, adjustments, hour bank entries, month closures and audit events. Reports and timesheets keep the same hours under the new name. The employee is hidden from the employee list, unless an Admin or HR ticks **Show anonymized**, and can no longer be edited, reactivated, approved or have roles changed.

Each anonymization records one `Employee.Anonymized` audit event with the reason, whether the retention was overridden, the source (`Api` or `Cli`) and the number of rows per table. It holds no personal data.

#### Data subject requests

When a former employee asks for their data to be erased before the retention period ends:

1. Check with your legal team or DPO whether there is still a legal basis to keep the records, such as labor law or a pending claim, and the deadline to answer.
2. Record that decision outside the app.
3. If erasure is approved, anonymize with the reason `DataSubjectRequest` and tick **Ignore the retention period** (or send `overrideRetention: true`, or pass `--override-retention` to the command). Overriding the retention is accepted only with this reason, and the audit event records it.

#### Running the anonymization

From `PunchClockServer`, with the virtual environment active:

```bash
python -m punch_clock.maintenance anonymize --user <id> --reason RetentionElapsed --dry-run
python -m punch_clock.maintenance anonymize --user <id> --reason RetentionElapsed
python -m punch_clock.maintenance anonymize --user <id> --reason DataSubjectRequest --override-retention
python -m punch_clock.maintenance anonymize --inactive-for-days 1825 --reason RetentionElapsed --dry-run
```

- `--user` anonymizes one employee and prints the rows changed per table. A refusal prints the error code and exits with `1`. An employee who is already anonymized is skipped with exit code `0`.
- `--inactive-for-days N` anonymizes every inactive employee whose last activity is at least `N` days old (never fewer than `ANONYMIZATION_MIN_DAYS`). Each employee gets their own transaction. Blocked employees are skipped, and the command prints a summary such as `anonimizados: 3, ignorados: 1, motivos: user.anonymization_open_months=1`.
- `--override-retention` is accepted only with `--user` and `--reason DataSubjectRequest`.
- `--dry-run` runs every check and counts the rows, then writes nothing.
- The audit actor is **System**. The exit code is `1` when the database fails and `2` when the arguments are invalid.

The app does not schedule it. To run the batch once a month, first back up, then anonymize. Linux, with `cron`, on day 1 at 04:00:

```cron
0 4 1 * * cd /opt/punchclock/PunchClockServer && .venv/bin/python -m punch_clock.maintenance backup --to /srv/punchclock-backups --keep 14 && .venv/bin/python -m punch_clock.maintenance anonymize --inactive-for-days 1825 --reason RetentionElapsed >> /var/log/punchclock-anonymize.log 2>&1
```

Windows, with the Task Scheduler, on day 1 at 04:00:

```powershell
schtasks /Create /TN "PunchClock anonymize" /SC MONTHLY /D 1 /ST 04:00 /TR "cmd /c cd /d C:\PunchClock\PunchClockServer && .venv\Scripts\python.exe -m punch_clock.maintenance backup --to D:\PunchClockBackups --keep 14 && .venv\Scripts\python.exe -m punch_clock.maintenance anonymize --inactive-for-days 1825 --reason RetentionElapsed >> anonymize.log 2>&1"
```

Run it with `--dry-run` by hand before you schedule it, and change the paths to where the app is installed.

## Backup and restore

The database is a single SQLite file (`app.db`, or the file in `DATABASE_URL`). Working time records must be kept by law, so back it up every day and test the restore from time to time.

> **The backup holds personal data** (names, emails, punches, absence notes). Keep it in a folder with restricted permissions, **outside the project folder**, and preferably on **another disk or machine**. `backups/` and `*.db` are in `.gitignore`, but never keep backups inside the repository.

### Running a backup

From `PunchClockServer`, with the virtual environment active:

```bash
python -m punch_clock.maintenance backup --to /srv/punchclock-backups --keep 14
```

- The command reads `DATABASE_URL` from `.env`. It stops with an error if the database is not a SQLite file.
- It uses SQLite's online backup API, so the copy is consistent even while the API is running and writing. It does not copy the file byte by byte.
- The copy is named `app-YYYYMMDD-HHMMSS.db`, with the UTC time. A backup never overwrites another one: a second run in the same second fails, and you can run it again a second later.
- The copy must pass `PRAGMA integrity_check` and contain the `users` table. Otherwise it is deleted and the command exits with code `1`.
- `--keep N` (default 14, minimum 1) keeps the N newest copies in the folder and deletes the older ones. It only touches files named `app-YYYYMMDD-HHMMSS.db`.
- It prints the path, the size and the result of the check, and exits with code `0`.

Schedule it once a day. Linux, with `cron` (`crontab -e`), every day at 02:30:

```cron
30 2 * * * cd /opt/punchclock/PunchClockServer && .venv/bin/python -m punch_clock.maintenance backup --to /srv/punchclock-backups --keep 14 >> /var/log/punchclock-backup.log 2>&1
```

Windows, with the Task Scheduler, every day at 02:30:

```powershell
schtasks /Create /TN "PunchClock backup" /SC DAILY /ST 02:30 /TR "cmd /c cd /d C:\PunchClock\PunchClockServer && .venv\Scripts\python.exe -m punch_clock.maintenance backup --to D:\PunchClockBackups --keep 14 >> backup.log 2>&1"
```

Change the paths to where the app is installed and to a backup folder on another disk.

### Restoring a backup

1. Stop the API.
2. Rename the current database so that it is kept, for example `app.db` to `app-before-restore.db`. Remove any `app.db-wal` and `app.db-shm` files next to it.
3. Copy the chosen backup to the database path:

   ```bash
   cp /srv/punchclock-backups/app-20261231-023000.db app.db
   ```

   On Windows: `copy D:\PunchClockBackups\app-20261231-023000.db app.db`.
4. Run `alembic upgrade head`. If the backup comes from an older version of the app, this applies the pending migrations. If it is already up to date, nothing changes.
5. Start the API, sign in, and open an employee's timesheet to check the data.

Test this procedure every few months on another machine or folder, not only when you need it.

## Public registration

Public sign-up is off by default. While it is off, the sign-in page hides "Create account" and `POST /api/auth/register` answers 403. HR and Admins create accounts from the Employees page.

To turn it on, set `ALLOW_SELF_REGISTRATION=true` in `PunchClockServer/.env`. Then:

- a new account gets the Employee role and stays inactive, with its registration pending;
- the person cannot sign in until HR or an Admin approves it in **Employees > Pending registrations**;
- a rejected account stays inactive and its email cannot be used again;
- pending and rejected accounts do not appear in reports, exports, dashboards, month closes, selectors or notifications.

To accept only company addresses, list the domains in `SELF_REGISTRATION_ALLOWED_DOMAINS` as a JSON list, for example `["empresa.com"]`. A domain must match exactly: `empresa.com` does not accept `sub.empresa.com` or `outra-empresa.com`. An empty list accepts any domain.

## Admin login

The first startup creates the Admin user from the `SEED_ADMIN_*` variables in `PunchClockServer/.env`:

- **Email:** `admin@punchclock.dev`, unless you change `SEED_ADMIN_EMAIL`
- **Password:** the one you set in `SEED_ADMIN_PASSWORD`

Without a password, the API starts but creates no Admin. People who sign up on their own always get the Employee role; an Admin grants the others.

## Server

```bash
cd PunchClockServer
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows
.venv\Scripts\activate

# Linux / macOS
source .venv/bin/activate
```

Create the `.env` file from the example and generate a signing key:

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the key into `JWT_SECRET_KEY` and choose a `SEED_ADMIN_PASSWORD`. The API does not start without the key.

```bash
pip install --require-hashes -r requirements-dev.lock
pip install -e . --no-deps
ruff check .
pytest
uvicorn punch_clock.main:app --reload --port 5000
```

Swagger is off by default: `/docs`, `/redoc` and `/openapi.json` answer 404. To turn it on in development, set `EXPOSE_DOCS=true` in `.env` and open http://localhost:5000/docs.

To create or update the database schema without starting the API:

```bash
alembic upgrade head
```

### Dependencies

`pyproject.toml` states the supported ranges (`>=`). The exact versions, with hashes, live in two lockfiles:

- `requirements.lock`: what the API needs to run.
- `requirements-dev.lock`: the above plus the test and lint tools.

Install from the lockfile, then the project itself without resolving anything again:

```bash
pip install --require-hashes -r requirements-dev.lock
pip install -e . --no-deps
```

To update a dependency, change `pyproject.toml` if needed and regenerate both files with [uv](https://docs.astral.sh/uv/) (only needed to generate them, not to run the app):

```bash
uv pip compile pyproject.toml --universal --python-version 3.13 --generate-hashes -o requirements.lock
uv pip compile pyproject.toml --extra dev --universal --python-version 3.13 --generate-hashes -o requirements-dev.lock
```

uv keeps the versions already in the lockfile. Add `--upgrade-package <name>` to move one package, or `--upgrade` to move all of them.

CI installs from `requirements-dev.lock`. The **Dependency audit** job runs `pip-audit` on `requirements.lock` and `npm audit --omit=dev --audit-level=high` on the client, on every push and pull request, every Monday at 09:00 UTC and on demand from the Actions tab. Any known vulnerability fails the job, except `GHSA-rr9w-vmjp-9cg9` in Pillow: it has no fixed release yet, Pillow only comes in through `reportlab`, and the app does not use `ImageMath` or process images sent by users. Remove that exception from the workflow once a fixed Pillow version exists.

### Demo data

To try every flow, load a demo company into a **development** database. Set `SEED_ADMIN_PASSWORD` and `SEED_DEMO_PASSWORD` in `.env`, then run:

```bash
python -m punch_clock.core.demo_seed
```

The command creates nine people, all with the `SEED_DEMO_PASSWORD` password:

| Person | Email | Role | Team |
|---|---|---|---|
| Helena Rocha | `helena.rocha@punchclock.dev` | HR | |
| Paula Ribeiro | `paula.ribeiro@punchclock.dev` | Senior manager | Marina, Rafael and their teams |
| Marina Alves | `marina.alves@punchclock.dev` | Manager | Ana, Davi, Dora; reports to Paula |
| Rafael Costa | `rafael.costa@punchclock.dev` | Manager | Beto; reports to Paula |
| Ana Lima | `ana.lima@punchclock.dev` | Employee | Marina |
| Davi Souza | `davi.souza@punchclock.dev` | Employee | Marina |
| Beto Nunes | `beto.nunes@punchclock.dev` | Employee | Rafael |
| Caio Prado | `caio.prado@punchclock.dev` | Employee | no manager |
| Dora Mendes | `dora.mendes@punchclock.dev` | Employee | Marina, deactivated |

It also fills the last two months up to today with:

- punches, including late arrivals, overtime and an incomplete day;
- national holidays;
- vacations, a medical certificate, a justified absence and a compensation day;
- hour bank entries;
- a closed month;
- adjustment requests that are pending, approved, rejected and cancelled;
- a work site with punches inside and outside it;
- one example of each inconsistency type;
- the notifications and audit events these actions produce.

Dates are relative to the day you run it. Running it again does nothing once the demo data is there.

### Environment variables

All variables live in `PunchClockServer/.env`. Only `JWT_SECRET_KEY` is required.

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite+aiosqlite:///./app.db` | Database connection string |
| `JWT_SECRET_KEY` | none | Access token signing key, at least 32 characters. Use a different one in each environment |
| `JWT_ISSUER` | `punch-clock` | Access token issuer |
| `JWT_AUDIENCE` | `punch-clock-client` | Access token audience |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token and session cookie lifetime |
| `REFRESH_COOKIE_SECURE` | `true` | Sends the session cookie only over HTTPS. Browsers also accept it on `http://localhost` |
| `LOGIN_MAX_ATTEMPTS_PER_EMAIL` | `10` | Failed sign-ins allowed per email in the window |
| `LOGIN_MAX_ATTEMPTS_PER_ADDRESS` | `20` | Failed sign-ins allowed per IP address in the window |
| `LOGIN_ATTEMPT_WINDOW_MINUTES` | `15` | Sign-in rate limit window |
| `REGISTRATION_MAX_ATTEMPTS_PER_ADDRESS` | `10` | Sign-ups allowed per IP address in the window |
| `REGISTRATION_WINDOW_MINUTES` | `60` | Sign-up rate limit window |
| `ALLOW_SELF_REGISTRATION` | `false` | Turns public sign-up on. New accounts wait for HR approval |
| `SELF_REGISTRATION_ALLOWED_DOMAINS` | `[]` | Email domains accepted for public sign-up, as a JSON list. Empty accepts any domain |
| `EXPOSE_DOCS` | `false` | Serves Swagger (`/docs`), ReDoc (`/redoc`) and `/openapi.json`. Keep it off in production |
| `ENABLE_HSTS` | `false` | Sends `Strict-Transport-Security`. Turn it on only behind HTTPS |
| `CORS_ORIGINS` | `["http://localhost:4200"]` | Origins allowed to call the API, as a JSON list |
| `SEED_ADMIN_FULL_NAME` | `Administrator` | Name of the Admin created on first startup |
| `SEED_ADMIN_EMAIL` | `admin@punchclock.dev` | Email of the Admin created on first startup |
| `SEED_ADMIN_PASSWORD` | none | Password of the Admin created on first startup. Without it, no Admin is created |
| `SEED_DEMO_PASSWORD` | none | Password shared by the demo users. Required only to load the demo data |
| `WORK_TIME_ZONE` | `America/Recife` | Time zone used to assign punches to work dates |
| `ADJUSTMENT_WINDOW_DAYS` | `30` | How many days back an adjustment can be requested |
| `AI_PROVIDER` | `none` | `none` turns AI explanations off; `anthropic` turns them on |
| `AI_API_KEY` | none | API key for the AI provider. Never commit it |
| `AI_MODEL` | `claude-sonnet-5-5` | Model used for AI explanations |
| `AI_TIMEOUT_SECONDS` | `20` | Time limit for an AI explanation, up to 120 seconds |
| `AI_EXPLAIN_LIMIT_PER_HOUR` | `30` | AI explanations each reviewer can ask for per hour, from 1 to 1000 |
| `RETENTION_NOTIFICATIONS_DAYS` | `180` | The purge deletes notifications created more than this many days ago, read or not |
| `RETENTION_REFRESH_TOKENS_DAYS` | `30` | The purge deletes refresh tokens that expired or were revoked more than this many days ago |
| `RETENTION_AUDIT_DAYS` | `0` | `0` keeps the audit log forever. Otherwise the purge deletes older events; the minimum is 365, and 1 to 364 stop the app from starting |
| `ANONYMIZATION_MIN_DAYS` | `1825` | Days without activity before an inactive employee can be anonymized, from 0 to 7300. See [Anonymizing former employees](#anonymizing-former-employees) |
| `LOG_LEVEL` | `INFO` | Log level: `DEBUG`, `INFO`, `WARNING` or `ERROR`. See [Logs](#logs) |

Sign-in and sign-up rate limits are stored in the database, in the `auth_attempts` table. All workers share them, and they survive a restart. See [Sign-in limits](#sign-in-limits).

### Security headers

Every API response carries:

- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: no-referrer`
- `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`, except on the documentation pages while `EXPOSE_DOCS=true`, because Swagger needs its own scripts and styles
- `Cache-Control: no-store` under `/api`, unless the route sets its own `Cache-Control`
- `Strict-Transport-Security: max-age=31536000; includeSubDomains`, only with `ENABLE_HSTS=true`

A header that the route or CORS already set is never overwritten.

## Client

```bash
cd PunchClockClient
npm ci
npm start
```

`npm ci` installs the exact versions in `package-lock.json`. Use `npm install <package>` only to add or update dependencies.

App: http://localhost:4200

```bash
npm test
npm run test:coverage
npm run lint
npm run build
```

`npm run test:coverage` writes a text summary and `coverage/` with an `lcov` report, and fails when lines, branches or functions drop below the thresholds in `angular.json`. `npm run lint` runs ESLint with the recommended TypeScript and Angular template rules. A spec also checks that every component has its own `.html` and `.scss` files with the same name.

CI runs `npm run lint`, `npm run build` and `npm run test:coverage`. Every GitHub Action in the workflows is pinned to a commit SHA, with its tag in a comment. Dependabot opens weekly pull requests for the actions and for the client's npm packages, grouping minor and patch updates.

In development the app calls the API at `http://localhost:5000`. The production build calls `/api` on its own origin, so serve the API behind the same domain, for example through a reverse proxy.

## Production

In `PunchClockServer/.env`:

- `EXPOSE_DOCS=false`, so the API documentation is not public;
- `ENABLE_HSTS=true`, only when the site is served over HTTPS;
- `REFRESH_COOKIE_SECURE=true`.

The server that delivers the client, and the reverse proxy in front of it, are not part of this repository. They must send these headers with the app's pages:

- `Content-Security-Policy` that fits the build. The build uses `autoCsp`, which already puts a script policy in a `<meta>` tag in `index.html`, with `'strict-dynamic'` and the hashes of its inline scripts. The browser enforces both policies, so the header must not set `script-src` or `default-src`, or the app's loader script is blocked. Send the directives a `<meta>` tag cannot carry, for example `connect-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'`.
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`, or `frame-ancestors 'none'` in the CSP
- `Referrer-Policy: no-referrer`
- `Permissions-Policy: geolocation=(self)`. Punch geolocation needs it, so do not block geolocation for the app's own origin.
- `Strict-Transport-Security: max-age=31536000; includeSubDomains`, when the site is served over HTTPS

When the proxy forwards `/api` to the API, the API's own headers already reach the browser. The proxy must not remove them.

### Logs

The API, the maintenance commands and the demo seed write their logs to **stderr**, as plain text, one line per event:

```text
2027-01-01T12:00:00Z ERROR punch_clock.core.errors Unhandled error while processing POST /api/punches (traceId 3f9a1c0e)
```

The time is in UTC. The level comes from `LOG_LEVEL`: `DEBUG`, `INFO` (default), `WARNING` or `ERROR`. Any other value stops the app from starting. uvicorn's own messages use the same format and level. The commands still print their summary to stdout.

The app never writes a log file. Collect stderr with the tools of the host:

- with `systemd`, the journal keeps the output of the service: `journalctl -u punchclock`, or `journalctl -u punchclock --since today -p err` for the errors of the day;
- without `systemd`, redirect the output to a file, for example `uvicorn punch_clock.main:app ... 2>> /var/log/punchclock/api.log`, and rotate it with `logrotate` (`daily`, `rotate 14`, `compress`, `copytruncate`);
- in a container, the platform collects stderr; read it with `docker logs` or the platform's log viewer.

What is **not** logged: passwords, tokens, request bodies, query strings, typed emails, coordinates and note texts. A filter replaces `Authorization` and `Cookie` values and any `Bearer` token with `[redacted]`, in messages and in tracebacks. Database errors leave out the SQL parameters. Library loggers that could log request data (`httpx`, `httpcore`, `anthropic`, `aiosqlite`, `sqlalchemy`, `python_multipart`) stay at `WARNING`, even with `LOG_LEVEL=DEBUG`.

An unexpected error answers 500 with a generic message and a `traceId` of 8 hexadecimal characters. The same `traceId` is in the log line, next to the method, the path and the traceback, so the ID a user reports leads to the error: `journalctl -u punchclock | grep 3f9a1c0e`.

uvicorn's access log keeps the method, the path and the status, without the query string. **Log access at the reverse proxy**, which also knows the real client address; configure the proxy not to log query strings or request bodies.

### Client address behind a proxy

The sign-in and sign-up limits count attempts per client IP address. Behind a reverse proxy, every request reaches the API from the proxy's address, so the API must read the real address from the `X-Forwarded-For` header. Only uvicorn does this; the code does not read the header itself.

Start the API with the proxy's address:

```bash
uvicorn punch_clock.main:app --host 0.0.0.0 --port 5000 --proxy-headers --forwarded-allow-ips="10.0.0.5"
```

Replace `10.0.0.5` with the address the proxy connects from. Several addresses go in a comma-separated list. By default uvicorn trusts only the local machine (`127.0.0.1` and `::1`), so a proxy on the same machine needs no extra option.

> **Never use `--forwarded-allow-ips="*"` outside a controlled environment.** Anyone who reaches the API directly could then send a fake `X-Forwarded-For` and pick a new address for each attempt, getting around the per-address limit.

If the address is wrong, all employees share the proxy's address. 20 wrong passwords from one person then block sign-in for the whole company for 15 minutes.

### Sign-in limits

Only failed sign-ins count. The API checks both limits before it checks the password:

| Limit | Default | Key |
|---|---|---|
| Per email | 10 failures in 15 minutes | SHA-256 hash of the email in lower case |
| Per IP address | 20 failures in 15 minutes | Client address |

When either limit is reached, the API answers 429 with a `Retry-After` header in seconds, even for the right password. A successful sign-in clears that email's counter, but not the address counter. Failures for an email that does not exist count the same way, so the answer does not reveal whether an account exists. The table stores only the hash, never the email as typed, because people sometimes type their password into the email field.

Sign-up keeps its own limit per IP address: `REGISTRATION_MAX_ATTEMPTS_PER_ADDRESS` in `REGISTRATION_WINDOW_MINUTES`, 10 per hour by default.

Each new attempt removes the expired attempts for the same key. No scheduled job is needed.

**Accepted risk:** the per-email limit lets someone who knows a colleague's email block that person's sign-in for up to 15 minutes by entering wrong passwords. This is a deliberate choice: it stops password guessing against one account from many addresses. To limit the impact:

- the block lasts only `LOGIN_ATTEMPT_WINDOW_MINUTES`; keep the window short;
- the per-address limit stops one source from blocking many accounts: after 20 failures that address is blocked too.
