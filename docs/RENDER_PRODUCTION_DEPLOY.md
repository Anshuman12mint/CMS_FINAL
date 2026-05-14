# Render Production Deploy

This folder is designed to deploy as one Render web service that serves both the API and the static frontend.

## 1. Push the folder

Before you deploy:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\sync_html_ui.ps1
```

Commit and push the `Backend_final` folder contents.

If your repository root is the parent folder, set Render's **Root Directory** to:

```text
Backend_final
```

## 2. Create the database

Create a Render Postgres database in the same region as the web service.

Use:

- the external URL from your laptop for manual migration or Alembic commands
- the internal URL in the Render service `DB_URL`

## 3. Create the web service

Use:

```text
Runtime: Python
Build Command: pip install -r requirements.txt
Start Command: python -m APP.Utils.Database.MigrationConfig upgrade head && uvicorn MainApplication:app --host 0.0.0.0 --port $PORT
Health Check Path: /health/ready
```

Recommended:

- Python `3.11.11`
- Region matching Postgres

## 4. Environment variables

Set:

```env
PYTHON_VERSION=3.11.11
APP_ENV=production
LOG_LEVEL=INFO
DOCS_ENABLED=false
TRUSTED_HOSTS=your-service-name.onrender.com
DB_URL=postgresql://user:password@host:5432/database
DB_USERNAME=
DB_PASSWORD=
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20
DB_POOL_RECYCLE_SECONDS=1800
DB_POOL_PRE_PING=true
AUTO_INITIALIZE_SCHEMA=false
RUN_MIGRATIONS_ON_STARTUP=false
JWT_SECRET=replace_with_a_long_random_secret
JWT_EXPIRATION_MINUTES=120
REFRESH_TOKEN_EXPIRATION_DAYS=14
MAX_ACTIVE_REFRESH_TOKENS_PER_USER=5
JWT_ISSUER=college-management-backend
JWT_AUDIENCE=college-management-clients
JWT_LEEWAY_SECONDS=5
LOGIN_RATE_LIMIT_WINDOW_SECONDS=300
LOGIN_RATE_LIMIT_MAX_ATTEMPTS=5
LOGIN_RATE_LIMIT_LOCKOUT_SECONDS=900
CORS_ALLOWED_ORIGIN_PATTERNS=https://your-service-name.onrender.com
REQUEST_ID_HEADER_NAME=X-Request-ID
MEETINGS_PROVIDER=Jitsi
MEETINGS_JITSI_BASE_URL=https://meet.jit.si
BOOTSTRAP_ADMIN_ENABLED=false
BOOTSTRAP_ADMIN_USERNAME=admin
BOOTSTRAP_ADMIN_PASSWORD=disabled
BOOTSTRAP_ADMIN_EMAIL=admin@your-domain.com
```

## 5. Verify

After the first deploy:

- open `/`
- check `/health/live`
- check `/health/ready`
- test `POST /api/auth/login`
- create or join a meeting and confirm the returned URL points at your configured Jitsi base URL

## 6. First admin note

If you need a first admin account and do not already have one in the database:

1. Temporarily deploy with `APP_ENV=staging`.
2. Set `BOOTSTRAP_ADMIN_ENABLED=true` plus the admin credentials.
3. Let the service start once and create the admin.
4. Switch back to `APP_ENV=production`.
5. Set `BOOTSTRAP_ADMIN_ENABLED=false`.
