#!/bin/bash
# Troca o nome do serviço de "caderno-noc" para "prumo" sem mexer nos dados.
# Rode no servidor, na pasta do app:  bash migrar-nome.sh
set -euo pipefail
OLD=caderno-noc; NEW=prumo; U=/etc/systemd/system; NG=/etc/nginx/sites-available
[ -e $U/$OLD.service ] || { echo "Nada a migrar: não achei $OLD.service."; exit 0; }
[ ! -e $U/$NEW.service ] || { echo "Já existe $NEW.service. Nada foi feito."; exit 1; }

B=~/prumo-migracao; mkdir -p "$B"
sudo cp $U/$OLD.service "$B"/
[ -e $NG/caderno ] && sudo cp $NG/caderno "$B"/nginx-caderno
echo "Cópia das configurações antigas em $B"

sudo systemctl stop $OLD
sudo sed -e 's/^Description=.*/Description=Prumo/' -e 's/CADERNO_/PRUMO_/g' $U/$OLD.service | sudo tee $U/$NEW.service >/dev/null
[ -d $U/$OLD.service.d ] && sudo cp -r $U/$OLD.service.d $U/$NEW.service.d
sudo systemctl daemon-reload

voltar() {
  echo "Algo deu errado: voltando ao serviço antigo."
  sudo systemctl stop $NEW 2>/dev/null || true
  sudo rm -rf $U/$NEW.service $U/$NEW.service.d
  sudo systemctl daemon-reload
  sudo systemctl start $OLD
  exit 1
}
sudo systemctl enable --now $NEW || voltar
sleep 3
CODIGO=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8800/login || true)
case "$CODIGO" in 200|303) ;; *) voltar ;; esac

sudo systemctl disable $OLD
sudo mv $U/$OLD.service "$B"/$OLD.service.antigo
[ -d $U/$OLD.service.d ] && sudo mv $U/$OLD.service.d "$B"/
sudo systemctl daemon-reload

if [ -e $NG/caderno ] && [ ! -e $NG/prumo ]; then
  sudo mv $NG/caderno $NG/prumo
  sudo ln -sf $NG/prumo /etc/nginx/sites-enabled/prumo
  sudo rm -f /etc/nginx/sites-enabled/caderno
  if sudo nginx -t; then sudo systemctl reload nginx
  else
    echo "nginx recusou a mudança: restaurando o site antigo."
    sudo mv $NG/prumo $NG/caderno; sudo ln -sf $NG/caderno /etc/nginx/sites-enabled/caderno; sudo rm -f /etc/nginx/sites-enabled/prumo
    sudo systemctl reload nginx
  fi
fi
echo "PRONTO: serviço agora é '$NEW' (status: sudo systemctl status $NEW)."
echo "Seus dados, backups e o HTTPS continuam como estavam."
