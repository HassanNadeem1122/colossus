#!/bin/bash
# Set up a fresh Ubuntu 24.04 the way the files in bin and etc expect it, with
# PostgreSQL, RabbitMQ, nginx, supervisor and Postfix. For a machine that can
# be thrown away: it changes the mail and web server.
set -euo pipefail
cd "$(dirname "$0")/../.."
export DEBIAN_FRONTEND=noninteractive

apt-get update -qq
apt-get install -qq -y postgresql rabbitmq-server nginx supervisor postfix python3-venv libpq-dev gcc python3-dev >/dev/null

echo '127.0.0.1 colossus.test' >> /etc/hosts
openssl req -x509 -newkey rsa:2048 -nodes -days 7 -subj /CN=colossus.test -addext subjectAltName=DNS:colossus.test \
  -keyout /etc/ssl/private/colossus.key -out /usr/local/share/ca-certificates/colossus.crt 2>/dev/null
update-ca-certificates >/dev/null

# Every address at example.test ends up in one mailbox, with STARTTLS on the way.
useradd --create-home inbox
echo '/@example\.test$/ inbox@localhost' > /etc/postfix/everyone
postconf -e 'myhostname = colossus.test' 'mydestination = localhost, colossus.test' 'inet_protocols = ipv4' \
  'virtual_alias_domains = example.test' 'virtual_alias_maps = regexp:/etc/postfix/everyone' 'home_mailbox = Maildir/' \
  'mailbox_command =' 'smtpd_tls_security_level = encrypt' 'smtpd_tls_cert_file = /usr/local/share/ca-certificates/colossus.crt' \
  'smtpd_tls_key_file = /etc/ssl/private/colossus.key' 'enable_original_recipient = yes' 'maillog_file = /var/log/postfix.log'
systemctl restart postfix

systemctl start postgresql rabbitmq-server
su - postgres -c "createuser colossus && createdb -O colossus colossus"

useradd --create-home --shell /bin/bash colossus
# GitHub's machines have a default access list on /home. A normal server has none,
# and with it nginx may not write to the socket.
setfacl -b -k /home/colossus
su - colossus -c 'umask 022; mkdir run logs'
git config --global --add safe.directory "$PWD"
git archive --prefix=colossus/ HEAD | tar -x -C /home/colossus
cat > /home/colossus/colossus/.env <<ENV
SECRET_KEY=$(openssl rand -hex 32)
DEBUG=False
ALLOWED_HOSTS=colossus.test
DATABASE_URL=postgres://colossus@%2Fvar%2Frun%2Fpostgresql/colossus
CELERY_BROKER_URL=amqp://localhost
CELERY_TASK_ALWAYS_EAGER=False
COLOSSUS_HTTPS_ONLY=True
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=colossus.test
EMAIL_PORT=25
EMAIL_HOST_USER=
DEFAULT_FROM_EMAIL=news@example.test
ENV
chown -R colossus: /home/colossus/colossus
su - colossus -c 'umask 022; python3 -m venv venv && venv/bin/pip install -q -r colossus/requirements.txt'
su - colossus -c 'umask 022; cd colossus && ../venv/bin/python manage.py migrate -v0 && ../venv/bin/python manage.py collectstatic --noinput -v0'

# The one change to the nginx file is the certificate, which certbot would add.
sed -e 's/\[IP_ADDRESS_OR_DOMAIN_NAME\]/colossus.test/' \
    -e 's#keepalive_timeout 5;#listen 80; listen 443 ssl; ssl_certificate /usr/local/share/ca-certificates/colossus.crt; ssl_certificate_key /etc/ssl/private/colossus.key; keepalive_timeout 5;#' \
    etc/colossus_nginx.conf > /etc/nginx/sites-enabled/colossus.conf
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl restart nginx
cp etc/*_supervisord.conf /etc/supervisor/conf.d/
systemctl restart supervisor
# nginx has to reach the socket and the static files.
chmod 755 /home/colossus
for try in $(seq 30); do
  [ "$(supervisorctl status | grep -c RUNNING)" = 3 ] && break
  sleep 1
done
supervisorctl status
