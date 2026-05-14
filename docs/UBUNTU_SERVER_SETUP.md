# Ubuntu Server Setup

This guide assumes:

- Ubuntu 22.04 or 24.04
- domain name already pointed to the server
- backend code copied to `/opt/cms/backend`
- MySQL running either on the same server or on a separate host

## 1. Create a server user

```bash
sudo adduser cms
sudo usermod -aG sudo cms
```

Log in as that user before continuing.

## 2. Install system packages

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip nginx mysql-client ufw
```

If MySQL will run on the same server:

```bash
sudo apt install -y mysql-server
```

## 3. Copy the backend

```bash
sudo mkdir -p /opt/cms
sudo chown -R cms:cms /opt/cms
```

Copy `Backend_final` into:

```text
/opt/cms/backend
```

## 4. Create the Python environment

```bash
cd /opt/cms/backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

## 5. Create the production environment file

Use `.env.production.example` as the base:

```bash
cp .env.production.example .env
```

Important values to change in `.env`:

```env
APP_ENV=production
DOCS_ENABLED=false
TRUSTED_HOSTS=api.your-domain.com
DB_URL=jdbc:mysql://127.0.0.1:3306/collegemanagement_system
DB_USERNAME=cms_app
DB_PASSWORD=replace_with_real_password
JWT_SECRET=replace_with_a_long_random_secret
CORS_ALLOWED_ORIGIN_PATTERNS=https://app.your-domain.com
```

## 6. Create the MySQL database and app user

Log into MySQL:

```bash
sudo mysql
```

Then run:

```sql
CREATE DATABASE IF NOT EXISTS collegemanagement_system;
CREATE USER IF NOT EXISTS 'cms_app'@'localhost' IDENTIFIED BY 'replace_with_real_password';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, DROP, REFERENCES ON collegemanagement_system.* TO 'cms_app'@'localhost';
FLUSH PRIVILEGES;
```

If the backend will connect from another host, replace `'localhost'` with the correct host or IP rule.

## 7. Run migrations

If this is a brand-new empty database:

```bash
cd /opt/cms/backend
source .venv/bin/activate
python -m APP.Utils.Database.MigrationConfig upgrade head
```

If this is an older existing database that already had the CMS tables before Alembic:

```bash
cd /opt/cms/backend
source .venv/bin/activate
python -m APP.Utils.Database.MigrationConfig stamp 20260511_01
python -m APP.Utils.Database.MigrationConfig upgrade head
```

## 8. Create the systemd service

Create `/etc/systemd/system/cms-backend.service`:

```ini
[Unit]
Description=College Management Backend
After=network.target

[Service]
User=cms
Group=cms
WorkingDirectory=/opt/cms/backend
Environment=PYTHONUNBUFFERED=1
ExecStart=/opt/cms/backend/.venv/bin/python -m uvicorn MainApplication:app --host 127.0.0.1 --port 8000 --workers 2
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Enable and start it:

```bash
sudo systemctl daemon-reload
sudo systemctl enable cms-backend
sudo systemctl start cms-backend
sudo systemctl status cms-backend
```

## 9. Configure Nginx

Create `/etc/nginx/sites-available/cms-backend`:

```nginx
server {
    listen 80;
    server_name api.your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

Enable the site:

```bash
sudo ln -s /etc/nginx/sites-available/cms-backend /etc/nginx/sites-enabled/cms-backend
sudo nginx -t
sudo systemctl reload nginx
```

## 10. Open the firewall

```bash
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw enable
```

## 11. Enable HTTPS

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d api.your-domain.com
```

## 12. Verify the deployment

```bash
curl http://127.0.0.1:8000/health/live
curl https://api.your-domain.com/health/live
curl https://api.your-domain.com/health/ready
```

Then test login using your frontend or a tool like `curl` or Postman.

## 13. Useful operations

Restart the backend:

```bash
sudo systemctl restart cms-backend
```

View logs:

```bash
sudo journalctl -u cms-backend -f
```

Run future migrations:

```bash
cd /opt/cms/backend
source .venv/bin/activate
python -m APP.Utils.Database.MigrationConfig upgrade head
```

## 14. Recommended next steps

- store `.env` permissions tightly: `chmod 600 .env`
- keep `DB_USERNAME` as `cms_app`, not `root`
- back up MySQL regularly
- monitor `journalctl`, Nginx logs, and failed login spikes
- disable Swagger docs in production unless you explicitly need them
