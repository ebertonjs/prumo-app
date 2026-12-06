<div align="center">

<img src="docs/img/logo.png" alt="Logo do Prumo" width="120">

# Prumo

**Notas, agenda, tarefas e diário num só lugar. Seu, no seu servidor.**

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Licença](https://img.shields.io/badge/licença-MIT-5eead4)
![Sem rastreamento](https://img.shields.io/badge/sem-rastreamento-a78bfa)

<img src="docs/img/notas.png" alt="Mural de notas do Prumo" width="900">

</div>

## Por que o Prumo

Um app só para o que você anota no dia a dia, sem conta em serviço de terceiros, sem anúncio e sem depender de internet para funcionar. Roda num Raspberry Pi, abre no PC e no celular, e os dados ficam com você.

- **Leve:** FastAPI + SQLite + HTML/JS puro. Sem build, sem framework de front-end.
- **Seu:** backup local e criptografado no Google Drive, com restauração simples.
- **Para qualquer rotina:** quem trabalha em turno, em escala fixa ou sem escala nenhuma.

## O que tem

| | |
|---|---|
| **Notas** | Mural de notas adesivas coloridas. Arraste, fixe, minimize, cole prints (com OCR para achar o texto) e recupere da lixeira por 30 dias. |
| **Bloco de texto** | Textos com pastas, busca que ignora acento e formatação opcional: fontes, tamanhos, cores e marca-texto. |
| **Agenda** | Calendário com compromissos, feriados nacionais, férias e folgas, repetição e leitura do Google Agenda (somente leitura). |
| **Escala** | 12x36, dias fixos da semana ou ciclo (trabalha X, folga Y), com o horário que você quiser. |
| **Tarefas** | Prazo, prioridade, passos, repetição (semanal, mensal ou a cada dia de escala) e envio para o diário. |
| **Diário** | Registros com hora automática, itens em aberto, duração e resumo do dia para copiar. |
| **Usuários** | Admin e somente leitura, com as áreas liberadas para cada pessoa. |
| **Seu jeito** | Personalize cada tela: mude a ordem dos blocos e esconda o que não usa. |

### Três temas

<img src="docs/img/temas.png" alt="Temas Fibra, Papel e Console" width="900">

**Fibra** (escuro, violeta e ciano), **Papel** (claro e quente) e **Console** (preto e âmbar).

### A linha do turno

Quem tem escala vê, no menu, se está em serviço, quanto falta para acabar e, quando não está, quando começa o próximo turno. Os registros do diário aparecem marcados na barra.

### Telas

<table>
<tr>
<td width="50%"><img src="docs/img/agenda.png" alt="Agenda"><br><sub><b>Agenda</b> com escala, feriados e férias</sub></td>
<td width="50%"><img src="docs/img/diario.png" alt="Diário"><br><sub><b>Diário</b> com itens em aberto e resumo do dia</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/img/bloco.png" alt="Bloco de texto"><br><sub><b>Bloco de texto</b> com formatação</sub></td>
<td width="50%"><img src="docs/img/tarefas.png" alt="Tarefas"><br><sub><b>Tarefas</b> com repetição e passos</sub></td>
</tr>
</table>

### No celular

<img src="docs/img/celular.png" alt="Prumo no celular" width="700">

## Instalar como app no celular

O Prumo é um app web instalável (PWA), sem loja e sem APK. No Android, abra o seu endereço no Chrome e toque em **Instalar app** (ou menu ⋮ → *Adicionar à tela inicial*). No iPhone, use o Safari: **Compartilhar → Adicionar à Tela de Início**. Ele abre em tela cheia, com ícone próprio. É preciso HTTPS.

## Instalar

Testado em Raspberry Pi OS e Debian.

```bash
git clone https://github.com/ebertonjs/prumo-app.git
cd prumo-app
bash instalar.sh seu.dominio.com
```

O script instala as dependências, cria o serviço e configura o HTTPS. Antes, redirecione as portas 80 e 443 do roteador para o servidor (nunca a 8800).

Só na rede local, sem domínio:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app:app --host 0.0.0.0 --port 8800
```

Abra `http://IP-DO-SERVIDOR:8800`. Para ver o app com dados de exemplo (só em instalação nova): `.venv/bin/python demo.py`. Para exigir login, defina a senha do admin com `.venv/bin/python auth.py`.

## Atualizar e trocar o nome do serviço

Para atualizar, copie os arquivos novos por cima e reinicie o serviço. Quem instalou antes com o nome `caderno-noc` pode migrar para `prumo`, sem perder dados nem o HTTPS, com `bash migrar-nome.sh` (se algo falhar, ele volta ao serviço antigo sozinho).

## Backup

Em **Ajustes**: horário automático, quantos dias guardar, envio ao Google Drive (criptografado) e "Fazer backup agora". Cada nota também vira um `.txt` em `data/txt/`.

Para restaurar (quem instalou antes da mudança de nome usa `caderno-noc` e `caderno-DATA` no lugar de `prumo`):

```bash
sudo systemctl stop prumo
mkdir -p data && tar -xzf backups/prumo-DATA.tar.gz -C data
sudo systemctl start prumo
```

## Google Agenda

Em **Ajustes**, cole o "Endereço secreto no formato iCal" da sua agenda. É somente leitura e fica em `data/agenda.json`, fora do backup.

## Segurança

- Escritas exigem cabeçalho próprio e sessão válida; senhas com scrypt e bloqueio após tentativas erradas.
- Usuário de leitura só enxerga as áreas liberadas, e o servidor confere isso a cada pedido.
- O texto formatado é limpo antes de ser exibido, para não executar código colado.
- Sem scripts, fontes ou imagens de terceiros: tudo vem do próprio servidor.

## Página do projeto

A página de apresentação está em `docs/index.html`. Para publicá-la, ative o GitHub Pages em *Settings → Pages* com a pasta `/docs`.

## Licenças

Código sob licença [MIT](LICENSE). Fontes embutidas: Space Grotesk e JetBrains Mono, sob SIL Open Font License 1.1.
