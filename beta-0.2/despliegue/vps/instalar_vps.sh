#!/usr/bin/env bash
# Instalación en un VPS Ubuntu 22.04/24.04 (1 vCPU, 1 GB RAM es suficiente para el piloto).
# Uso:  sudo bash instalar_vps.sh puno.tudominio.org
set -euo pipefail
DOMINIO="${1:?Indica el dominio: sudo bash instalar_vps.sh puno.tudominio.org}"
apt-get update
apt-get install -y python3 python3-venv python3-pip debian-keyring debian-archive-keyring apt-transport-https curl ufw
# Caddy (servidor HTTPS)
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
apt-get update && apt-get install -y caddy
id puno >/dev/null 2>&1 || useradd --system --create-home --home-dir /opt/puno puno
mkdir -p /opt/puno && cp -r ../../servidor ../../panel ../../visualizador ../../cpp /opt/puno/
chown -R puno:puno /opt/puno
sudo -u puno python3 -m venv /opt/puno/servidor/.venv
sudo -u puno /opt/puno/servidor/.venv/bin/pip install -r /opt/puno/servidor/requirements.txt
echo "Configura el administrador y la clave del proyecto:"
sudo -u puno bash -c "cd /opt/puno/servidor && .venv/bin/python -m puno.admin_cli configurar"
grep -q PUNO_PANEL_SOLO_LOCAL /opt/puno/servidor/.env && sed -i 's/^PUNO_PANEL_SOLO_LOCAL=.*/PUNO_PANEL_SOLO_LOCAL=0/' /opt/puno/servidor/.env
grep -q '^PUNO_URL_PUBLICA=' /opt/puno/servidor/.env && sed -i "s#^PUNO_URL_PUBLICA=.*#PUNO_URL_PUBLICA=https://$DOMINIO#" /opt/puno/servidor/.env || echo "PUNO_URL_PUBLICA=https://$DOMINIO" >> /opt/puno/servidor/.env
sed "s/puno.tudominio.org/$DOMINIO/" Caddyfile > /etc/caddy/Caddyfile
cp puno.service /etc/systemd/system/puno.service
systemctl daemon-reload && systemctl enable --now puno && systemctl reload caddy
ufw allow OpenSSH && ufw allow 80,443/tcp && ufw --force enable
echo "Listo: https://$DOMINIO/api/v1/salud"
