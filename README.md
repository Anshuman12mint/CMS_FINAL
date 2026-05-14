# Backend Final

Production-oriented FastAPI backend for the College Management System.

This folder is a cleaned runtime copy of the earlier backend workspace with:

- core API modules
- Alembic migrations
- synced static frontend in `ui_static`
- meeting/streaming support through Jitsi-compatible URLs
- production deployment docs

Removed from this folder:

- automated tests
- test runtimes and SQLite artifacts
- sample/demo data seeding
- demo Render blueprint settings

## What it includes

- Authentication with access and refresh tokens
- Students, teachers, staff, admissions, courses, and subjects
- Attendance, fees, marks, reports, and dashboards
- Meeting rooms, participants, messages, and join URLs
- Same-origin frontend hosting from `/`

## Streaming support

Meeting links are generated through the meeting provider service in [APP/CMS_extras/Communication/Meeting/MeetingProviderService.py](APP/CMS_extras/Communication/Meeting/MeetingProviderService.py).

Out of the box it supports:

- `MEETINGS_PROVIDER=Jitsi`
- `MEETINGS_JITSI_BASE_URL=https://meet.jit.si`

That makes the backend ready for browser-based meeting joins without extra server-side streaming infrastructure.

## Project layout

```text
Backend_final
|-- MainApplication.py
|-- requirements.txt
|-- .env.example
|-- .env.production.example
|-- alembic.ini
|-- APP
|-- alembic
|-- docs
|-- scripts
`-- ui_static
```

## Local setup

Create a virtual environment if needed:

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

Create your local env file:

```powershell
Copy-Item .env.example .env
```

Set your database values in `.env`.

PostgreSQL example:

```env
DB_URL=postgresql://cms_app:your_postgres_password@localhost:5432/collegemanagement_system
DB_USERNAME=
DB_PASSWORD=
```

MySQL example:

```env
DB_URL=jdbc:mysql://localhost:3306/collegemanagement_system
DB_USERNAME=cms_app
DB_PASSWORD=your_mysql_password
```

Run migrations:

```powershell
.\.venv\Scripts\python.exe -m APP.Utils.Database.MigrationConfig upgrade head
```

Start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn MainApplication:app --host 0.0.0.0 --port 8000
```

## Frontend sync

The backend serves the static frontend from `ui_static`. If your editable frontend is in the sibling `UI_USING_HTML` folder, sync it with:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\sync_html_ui.ps1
```

If your frontend source lives somewhere else:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\sync_html_ui.ps1 -SourcePath "C:\path\to\UI_USING_HTML"
```

## Health and login

Useful endpoints:

- `/health/live`
- `/health/ready`
- `/docs` when `DOCS_ENABLED=true`
- `/api/auth/login`

## Deployment

Best fit for this folder:

- Render web service for frontend + backend together
- Render Postgres for the database
- Jitsi for meetings

See:

- [docs/PRODUCTION_DEPLOYMENT.md](docs/PRODUCTION_DEPLOYMENT.md)
- [docs/RENDER_PRODUCTION_DEPLOY.md](docs/RENDER_PRODUCTION_DEPLOY.md)
- [docs/POSTGRES_MIGRATION.md](docs/POSTGRES_MIGRATION.md)

## Notes

- Schema changes are migration-driven through Alembic.
- The backend does not auto-load sample data in this folder.
- `BOOTSTRAP_ADMIN_ENABLED` is retained for controlled first-time setup outside production mode.
