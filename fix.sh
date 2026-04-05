#!/bin/bash
# Continuation fix - picks up after pip install failure
set -e
export DEBIAN_FRONTEND=noninteractive

ODOO_HOME="/opt/odoo"
ODOO_USER="odoo"
DOMAIN="odoo.chezsolutions.co.uk"

echo "=== FIX: libev-dev for gevent ==="
apt-get install -y -q libev-dev libev4

echo "=== FIX: install gevent ==="
pip3 install "gevent>=22.10.2" -q

echo "=== FIX: pip install Odoo requirements ==="
cd $ODOO_HOME/odoo
pip3 install -r requirements.txt -q 2>&1 | tail -5 || true

echo "=== Step 7: Tanzania modules ==="
if [ ! -d "$ODOO_HOME/addons/l10n-tanzania" ]; then
    git clone --depth 1 https://github.com/Chezhira/l10n-tanzania.git         $ODOO_HOME/addons/l10n-tanzania
    chown -R $ODOO_USER:$ODOO_USER $ODOO_HOME/addons/l10n-tanzania
fi

if [ ! -d "$ODOO_HOME/addons/l10n-tanzania-payroll" ]; then
    git clone --depth 1 https://github.com/Chezhira/l10n-tanzania-payroll.git         $ODOO_HOME/addons/l10n-tanzania-payroll
    chown -R $ODOO_USER:$ODOO_USER $ODOO_HOME/addons/l10n-tanzania-payroll
fi

echo "=== Step 8: Odoo config ==="
mkdir -p /etc/odoo /var/log/odoo
chown $ODOO_USER:$ODOO_USER /var/log/odoo

cat > /etc/odoo/odoo.conf << ODOOCONF
[options]
admin_passwd = admin_chezsolutions_2024
db_host = localhost
db_port = 5432
db_user = odoo
db_password = odoo_secure_2024
dbfilter = ^%d$
addons_path = /opt/odoo/odoo/addons,/opt/odoo/addons/l10n-tanzania,/opt/odoo/addons/l10n-tanzania-payroll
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

chown $ODOO_USER:$ODOO_USER /etc/odoo/odoo.conf
chmod 640 /etc/odoo/odoo.conf

echo "=== Step 9: Systemd service ==="
cat > /etc/systemd/system/odoo.service << ODOOSERVICE
[Unit]
Description=Odoo 18 Community
Requires=postgresql.service
After=network.target postgresql.service

[Service]
Type=simple
SyslogIdentifier=odoo
PermissionsStartOnly=true
User=odoo
Group=odoo
ExecStart=/opt/odoo/odoo/odoo-bin -c /etc/odoo/odoo.conf
StandardOutput=journal+console
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
ODOOSERVICE

systemctl daemon-reload
systemctl enable odoo
systemctl start odoo || true
sleep 5
systemctl status odoo --no-pager | head -20 || true

echo "=== Step 10: Nginx ==="
cat > /etc/nginx/sites-available/odoo << NGINXCONF
upstream odoo {
    server 127.0.0.1:8069;
}
upstream odoo-chat {
    server 127.0.0.1:8072;
}
server {
    listen 80;
    server_name odoo.chezsolutions.co.uk;
    access_log /var/log/nginx/odoo.access.log;
    error_log /var/log/nginx/odoo.error.log;
    proxy_read_timeout 720s;
    proxy_connect_timeout 720s;
    proxy_send_timeout 720s;
    location /longpolling {
        proxy_pass http://odoo-chat;
        proxy_set_header X-Forwarded-Host \$host;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header X-Real-IP \$remote_addr;
    }
    location / {
        proxy_pass http://odoo;
        proxy_set_header X-Forwarded-Host \$host;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_cookie_flags session_id samesite=lax;
    }
    gzip_types text/css text/less text/plain text/xml application/xml application/json application/javascript;
    gzip on;
    client_max_body_size 200M;
}
NGINXCONF

ln -sf /etc/nginx/sites-available/odoo /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl restart nginx

echo "=========================================="
echo " FIX COMPLETE!"
echo " Odoo: http://178.104.143.162:8069"
echo "=========================================="
