# Prumo

Notas, agenda, tarefas e diário num só lugar, hospedado por você (testado em Raspberry Pi).

- **Notas**: mural de notas adesivas com imagens (OCR), lixeira e fixação.
- **Bloco de texto**: textos com pastas, busca e formatação opcional (fontes e cores).
- **Agenda**: calendário, escala (12x36, dias fixos ou ciclo), feriados e leitura do Google Agenda.
- **Tarefas** e **Diário** com resumo do dia.
- 3 temas, usuários admin e somente leitura, backup local e no Google Drive.

FastAPI + SQLite + HTML/JS puro, sem dependências de front-end.

## Instalar (Debian/Raspberry Pi OS)
    bash instalar.sh seu.dominio.com
Antes, redirecione as portas 80 e 443 do roteador para o servidor (nunca a 8800).
Só na rede local: `.venv/bin/uvicorn app:app --host 0.0.0.0 --port 8800`.

## Usar
- Em casa: `http://IP-DO-SERVIDOR:8800`
- Trocar a senha do admin: `.venv/bin/python auth.py`

## Backup e restauração
Em Ajustes: horário, retenção, Google Drive e "Fazer backup agora".
    sudo systemctl stop caderno-noc
    mkdir -p data && tar -xzf backups/caderno-DATA.tar.gz -C data
    sudo systemctl start caderno-noc

## Google Agenda
Em Ajustes, cole o "Endereço secreto no formato iCal" (somente leitura). Fica em `data/agenda.json` e não entra no backup.

## Licenças de terceiros
Fontes embutidas: Space Grotesk e JetBrains Mono, sob SIL Open Font License 1.1.
Licença do projeto: MIT.
