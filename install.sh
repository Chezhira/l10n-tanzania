#!/bin/bash
# Odoo 18 Enterprise - Full Installation Script
# Server: chezsolutions (178.104.143.162), Ubuntu 22.04, CX23
# Run as root

set -e

SERVER_IP="178.104.143.162"
ODOO_VERSION="18.0"
ODOO_USER="odoo"
ODOO_HOME="/opt/odoo"
ODOO_CONF="/etc/odoo/odoo.conf"
ODOO_LOG="/var/log/odoo/odoo.log"
DB_NAME="chezsolutions"
DB_USER="odoo"
DOMAIN="odoo.chezsolutions.co.uk"
ADMIN_EMAIL="ziddmurira@gmail.com"
ENTERPRISE_CODE="M260405291925702"

echo "=========================================="
echo " Odoo 18 Enterprise Installation"
echo " Server: $SERVER_IP"
echo " Domain: $DOMAIN"
echo "=========================================="

# 1. System update
echo "[1/10] Updating system..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq && apt-get upgrade -y -qq

# 2. Install dependencies
echo "[2/10] Installing dependencies..."
apt-get install -y -qq python3 python3-pip python3-dev python3-venv python3-wheel libxml2-dev libxslt1-dev libldap2-dev libsasl2-dev libtiff5-dev libjpeg8-dev libopenjp2-7-dev zlib1g-dev libfreetype6-dev liblcms2-dev libwebp-dev libharfbuzz-dev libfribidi-dev libxcb1-dev libpq-dev build-essential git curl wget nginx certbot python3-certbot-nginx wkhtmltopdf xfonts-75dpi xfonts-base nodejs npm

# wkhtmltopdf patched Qt
echo "[2b/10] Installing wkhtmltopdf patched..."
wget -q https://github.com/wkhtmltopdf/packaging/releases/download/0.12.6.1-3/wkhtmltox_0.12.6.1-3.jammy_amd64.deb
apt-get install -y -qq ./wkhtmltox_0.12.6.1-3.jammy_amd64.deb || true
rm -f wkhtmltox_0.12.6.1-3.jammy_amd64.deb

# 3. PostgreSQL
echo "[3/10] Installing PostgreSQL..."
apt-get install -y -qq postgresql postgresql-client
systemctl enable postgresql && systemctl start postgresql
su - postgres -c "psql -c \"CREATE ROLE odoo WITH LOGIN CREATEDB PASSWORD 'odoo_secure_2024';\"" 2>/dev/null || \
su - postgres -c "psql -c \"ALTER ROLE odoo WITH PASSWORD 'odoo_secure_2024';\""

# 4. Odoo system user
echo "[4/10] Creating odoo user..."
id -u odoo &>/dev/null || useradd -m -d /opt/odoo -U -r -s /bin/bash odoo
mkdir -p /opt/odoo /opt/odoo/addons /var/log/odoo
chown -R odoo:odoo /opt/odoo /var/log/odoo

# 5. Clone Odoo 18 Community
echo "[5/10] Cloning Odoo 18..."
if [ ! -d "/opt/odoo/odoo" ]; then
    sudo -u odoo git clone --depth 1 --branch 18.0 https://github.com/odoo/odoo.git /opt/odoo/odoo
fi
pip3 install --upgrade pip -q
pip3 install -r /opt/odoo/odoo/requirements.txt -q

# 6. Enterprise (best-effort)
echo "[6/10] Trying Enterprise repo..."
if [ ! -d "/opt/odoo/enterprise" ]; then
    sudo -u odoo git clone --depth 1 --branch 18.0 https://github.com/odoo/enterprise.git /opt/odoo/enterprise 2>/dev/null || \
    echo "  Enterprise requires credentials - using community + subscription code"
fi

# 7. Tanzania modules
echo "[7/10] Installing Tanzania modules..."
if [ ! -d "/opt/odoo/addons/l10n-tanzania" ]; then
    sudo -u odoo git clone --depth 1 https://github.com/Chezhira/l10n-tanzania.git /opt/odoo/addons/l10n-tanzania
fi
if [ ! -d "/opt/odoo/addons/l10n-tanzania-payroll" ]; then
    sudo -u odoo git clone --depth 1 https://github.com/Chezhira/l10n-tanzania-payroll.git /opt/odoo/addons/l10n-tanzania-payroll
fi

# 8. Configure Odoo
echo "[8/10] Configuring Odoo..."
mkdir -p /etc/odoo
cat > /etc/odoo/odoo.conf << ODOOCONF
[options]
admin_passwd = admin_chezsolutions_2024
db_host = localhost
db_port = 5432
db_user = odoo
db_password = odoo_secure_2024
dbfilter = ^%d$
addons_path = /opt/odoo/odoo/addons,/opt/odoo/enterprise,/opt/odoo/addons/l10n-tanzania,/opt/odoo/addons/l10n-tanzania-payroll
logfile = /var/log/odoo/odoo.log
log_level = info
workers = 2
max_cron_threads = 1
limit_memory_hard = 2684354560
limit_memory_soft = 2147483648
limit_request = 8192
limit_time_cpu = 600
limit_time_real = 1200
http_port = 8069
proxy_mode = True
ODOOCONF
chown odoo:odoo /etc/odoo/odoo.conf && chmod 640 /etc/odoo/odoo.conf

# 9. Systemd service
echo "[9/10] Creating systemd service..."
cat > /etc/systemd/system/odoo.service << ODOOSERVICE
[Unit]
Description=Odoo 18 Enterprise
Requires=postgresql.service
After=network.target postgresql.service

[Service]
Type=simple
SyslogIdentifier=odoo
User=odoo
Group=odoo
ExecStart=/opt/odoo/odoo/odoo-bin -c /etc/odoo/odoo.conf
StandardOutput=journal+console
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
ODOOSERVICE
systemctl daemon-reload && systemctl enable odoo && systemctl start odoo

# 10. Nginx
echo "[10/10] Configuring Nginx..."
cat > /etc/nginx/sites-available/odoo << NGINXCONF
upstream odoo { server 127.0.0.1:8069; }
upstream odoo-chat { server 127.0.0.1:8072; }
server {
    listen 80;
    server_name odoo.chezsolutions.co.uk 178.104.143.162;
    access_log /var/log/nginx/odoo.access.log;
    error_log /var/log/nginx/odoo.error.log;
    proxy_read_timeout 720s;
    proxy_connect_timeout 720s;
    proxy_send_timeout 720s;
    location /longpolling {
        proxy_pass http://odoo-chat;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Real-IP $remote_addr;
    }
    location / {
        proxy_pass http://odoo;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Real-IP $remote_addr;
        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains";
        proxy_cookie_flags session_id samesite=lax;
    }
    gzip on;
    gzip_types text/css text/plain application/json application/javascript;
    client_max_body_size 200M;
}
NGINXCONF
ln -sf /etc/nginx/sites-available/odoo /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl restart nginx

echo ""
echo "=========================================="
echo " INSTALLATION COMPLETE"
echo " Odoo: http://178.104.143.162:8069"
echo " Domain: http://odoo.chezsolutions.co.uk"
echo " Admin PW: admin_chezsolutions_2024"
echo " Enterprise code: M260405291925702"
echo "=========================================="
