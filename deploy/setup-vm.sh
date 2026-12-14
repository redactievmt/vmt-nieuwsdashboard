#!/usr/bin/env bash
# Installatie van het VMT nieuwsdashboard op de VM (Ubuntu 26.04 LTS).
# Draai als root:  sudo bash setup-vm.sh <domein> <repo-url>
# Voorbeeld:        sudo bash setup-vm.sh nieuws.vmt.nl https://github.com/redactievmt/vmt-nieuwsdashboard
set -euo pipefail

DOMAIN="${1:?Geef het domein op, bijvoorbeeld nieuws.vmt.nl}"
REPO="${2:?Geef de repo-url op}"
APP_USER=nieuws
APP_DIR=/opt/nieuws

echo "==> Pakketten installeren"
apt-get update
apt-get install -y python3 python3-venv python3-pip git caddy

echo "==> Gebruiker en mappen aanmaken"
id "$APP_USER" >/dev/null 2>&1 || useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"

echo "==> Code ophalen"
if [ -d "$APP_DIR/.git" ]; then
  git -C "$APP_DIR" pull --ff-only
else
  git clone "$REPO" "$APP_DIR"
fi
mkdir -p "$APP_DIR/data/favicons"

echo "==> Python-omgeving"
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install --quiet -r "$APP_DIR/requirements.txt" gunicorn

echo "==> Omgevingsvariabelen"
ENV_FILE="$APP_DIR/.env"
if [ ! -f "$ENV_FILE" ]; then
  read -r -s -p "Kies het wachtwoord voor de redactie: " PASSWORD; echo
  SECRET="$(head -c 32 /dev/urandom | base64 | tr -d '\n')"
  cat > "$ENV_FILE" <<EOF
NIEUWS_PASSWORD=$PASSWORD
NIEUWS_SECRET=$SECRET
NIEUWS_DB=$APP_DIR/data/nieuws.db
NIEUWS_TZ=Europe/Amsterdam
NIEUWS_FAVICON_DIR=$APP_DIR/data/favicons
NIEUWS_LOCK=$APP_DIR/data/scheduler.lock
EOF
  chmod 600 "$ENV_FILE"
else
  echo ".env bestaat al; die wordt niet overschreven."
fi
chown -R "$APP_USER":"$APP_USER" "$APP_DIR"

echo "==> Services installeren"
install -m 644 "$APP_DIR/deploy/nieuws-web.service" /etc/systemd/system/nieuws-web.service
install -m 644 "$APP_DIR/deploy/nieuws-worker.service" /etc/systemd/system/nieuws-worker.service
systemctl daemon-reload
systemctl enable --now nieuws-web nieuws-worker

echo "==> HTTPS via Caddy voor $DOMAIN"
sed "s/__DOMAIN__/$DOMAIN/" "$APP_DIR/deploy/Caddyfile" > /etc/caddy/Caddyfile
systemctl reload-or-restart caddy

echo "Klaar. Test: https://$DOMAIN/health"
