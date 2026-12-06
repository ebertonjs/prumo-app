#!/bin/bash
# Instala tudo de uma vez. Uso: bash instalar.sh seu.dominio.com
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
[ "$(id -u)" != 0 ] || { echo "Rode como seu usuario, sem sudo."; exit 1; }
D="${1:-}"
[ -n "$D" ] || { echo "Uso: bash instalar.sh seu.dominio.com"; exit 1; }

echo "== 1/4 Programas"
sudo apt-get update
sudo apt-get install -y python3-venv nginx certbot python3-certbot-nginx rclone tesseract-ocr tesseract-ocr-por
python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt

echo "== 2/4 Senha para entrar no site (minimo 12)"
[ -f data/login.json ] || until .venv/bin/python auth.py; do echo "Tente de novo."; done

echo "== 3/4 Servico e nginx"
# quem já usava o nome antigo mantém serviço e site; instalação nova usa "prumo"
SVC=prumo; SITE=prumo
[ -e /etc/systemd/system/caderno-noc.service ] && SVC=caderno-noc
[ -e /etc/nginx/sites-available/caderno ] && SITE=caderno
sudo rm -f /etc/systemd/system/$SVC.service.d/dominio.conf
sudo tee /etc/systemd/system/$SVC.service >/dev/null <<EOF
[Unit]
Description=Prumo
After=network.target

[Service]
User=$(id -un)
WorkingDirectory=$PWD
Environment="PRUMO_HOSTS=localhost,$(hostname),$(hostname).local"
Environment="PRUMO_DOMINIO=$D"
ExecStart="$PWD/.venv/bin/uvicorn" app:app --host 0.0.0.0 --port 8800 --no-proxy-headers
Restart=always

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable $SVC
sudo systemctl restart $SVC

sudo tee /etc/nginx/sites-available/$SITE >/dev/null <<EOF
server {
    listen 80;
    server_name $D;
    client_max_body_size 12m;
    location / {
        proxy_pass http://127.0.0.1:8800;
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 1900s;
    }
}
EOF
sudo ln -sf /etc/nginx/sites-available/$SITE /etc/nginx/sites-enabled/$SITE
sudo nginx -t
sudo systemctl reload nginx

echo "== 4/4 HTTPS (portas 80 e 443 ja devem estar liberadas no MikroTik)"
if sudo certbot --nginx -d "$D" --redirect --keep-until-expiring; then
  echo "PRONTO: https://$D"
else
  echo "O certificado falhou. Em casa ja funciona: http://$(hostname -I | awk '{print $1}'):8800"
  echo "Confira o MikroTik e o DuckDNS e rode: bash instalar.sh"
  exit 1
fi
