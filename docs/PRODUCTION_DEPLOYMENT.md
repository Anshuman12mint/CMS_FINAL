# Production Deployment

## 1. Prepare the frontend bundle

If your editable frontend is stored in the sibling `UI_USING_HTML` folder, sync it into `ui_static` before deployment:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\sync_html_ui.ps1
```

## 2. Prepare environment values

Use `.env.production.example` as the base.

Set:

- `APP_ENV=production`
- `JWT_SECRET` to a real secret
- `DB_URL` to your production PostgreSQL or MySQL connection string
- `CORS_ALLOWED_ORIGIN_PATTERNS` to your deployed app URL
- `TRUSTED_HOSTS` to your deployed hostname

Keep:

- `AUTO_INITIALIZE_SCHEMA=false`
- `RUN_MIGRATIONS_ON_STARTUP=false`
- `BOOTSTRAP_ADMIN_ENABLED=false`

## 3. Apply migrations

```powershell
.\.venv\Scripts\python.exe -m APP.Utils.Database.MigrationConfig upgrade head
```

If the database already existed before Alembic and has the application tables but no revision tracking yet:

```powershell
.\.venv\Scripts\python.exe -m APP.Utils.Database.MigrationConfig stamp 20260511_01
.\.venv\Scripts\python.exe -m APP.Utils.Database.MigrationConfig upgrade head
```

## 4. Start the API

```powershell
.\.venv\Scripts\python.exe -m uvicorn MainApplication:app --host 0.0.0.0 --port 8000 --workers 2
```

## 5. Verify

- `GET /health/live`
- `GET /health/ready`
- `POST /api/auth/login`
- frontend loads from `/`
- meeting join flow returns a Jitsi-compatible URL when meetings are configured

## 6. Operational notes

- Run behind HTTPS in production.
- Rotate `JWT_SECRET` through environment management, not source control.
- Apply future schema changes with Alembic before or during each deploy.
- If you need one-time admin bootstrap, do it in a non-production environment, sign in, then disable it before your final production deployment.
