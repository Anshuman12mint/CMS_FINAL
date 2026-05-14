# PostgreSQL Migration

This guide copies an existing MySQL CMS database into PostgreSQL for `Backend_final`.

## What the backend supports

- MySQL JDBC URLs like `jdbc:mysql://localhost:3306/collegemanagement_system`
- PostgreSQL JDBC URLs like `jdbc:postgresql://localhost:5432/collegemanagement_system`
- SQLAlchemy PostgreSQL URLs like `postgresql://cms_app:password@localhost:5432/collegemanagement_system`
- Render-style URLs like `postgres://...`

The migration tool lives in:

```powershell
.\.venv\Scripts\python.exe -m APP.Utils.Database.PostgresMigrationTool
```

## Before you start

You need:

1. A working MySQL source database.
2. An empty PostgreSQL target database.
3. The dependencies from `requirements.txt`.

## Step 1: Prepare PostgreSQL

Run Alembic against the PostgreSQL target:

```powershell
.\.venv\Scripts\python.exe -m APP.Utils.Database.MigrationConfig upgrade head --database-url "postgresql://cms_app:your_postgres_password@localhost:5432/collegemanagement_system"
```

## Step 2: Copy MySQL data

```powershell
.\.venv\Scripts\python.exe -m APP.Utils.Database.PostgresMigrationTool --source-url "jdbc:mysql://localhost:3306/collegemanagement_system" --source-username root --source-password your_mysql_password --target-url "postgresql://cms_app:your_postgres_password@localhost:5432/collegemanagement_system"
```

Optional flags:

- `--clear-target-data`
- `--skip-prepare-target`
- `--batch-size 1000`

## Step 3: Point the backend at PostgreSQL

Update `.env`:

```env
DB_URL=postgresql://cms_app:your_postgres_password@localhost:5432/collegemanagement_system
DB_USERNAME=
DB_PASSWORD=
```

## Step 4: Verify the migrated backend

```powershell
.\.venv\Scripts\python.exe -m APP.Utils.Database.MigrationConfig status
.\.venv\Scripts\python.exe -B -c "import MainApplication; print(MainApplication.app.title)"
.\.venv\Scripts\python.exe -m uvicorn MainApplication:app --host 0.0.0.0 --port 8000
```

Then verify:

- `/health/live`
- `/health/ready`
- login
- students
- attendance
- fees
- marks
- meetings

## Render note

For Render:

- use the external PostgreSQL URL from your laptop when running migrations manually
- use the internal PostgreSQL URL in the Render web service `DB_URL`
