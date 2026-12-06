"""Google Agenda (somente leitura) pelo endereço secreto no formato iCal."""
import json, os, re, threading, time, urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

import icalendar
import recurring_ical_events

BASE = Path(__file__).parent
CONF = Path(os.environ.get("PRUMO_DATA", os.environ.get("CADERNO_DATA", BASE / "data"))) / "agenda.json"
# só aceita o Google: impede que o servidor seja usado para acessar outros endereços
FORMATO = re.compile(r"https://calendar\.google\.com/calendar/ical/[A-Za-z0-9%._@\-]+/(private-[A-Za-z0-9]+|public)/basic\.ics")
VALIDADE = 600
trava = threading.Lock()
cache = {"quando": 0.0, "cal": None}


def url():
    try:
        return json.loads(CONF.read_text())["url"]
    except (OSError, ValueError, KeyError):
        return ""


def baixar(endereco):
    # as mensagens de erro nunca incluem o endereço, que é secreto
    try:
        with urllib.request.urlopen(endereco, timeout=20) as r:
            dados = r.read(20_000_001)
        if len(dados) > 20_000_000:
            raise ValueError
        return icalendar.Calendar.from_ical(dados)
    except Exception:
        raise ValueError("Não consegui ler a agenda. Confira o endereço e a internet do Pi.") from None


def conectar(endereco):
    endereco = endereco.strip()
    with trava:
        if not endereco:
            CONF.unlink(missing_ok=True)
            cache.update(quando=0.0, cal=None)
            return
        if not FORMATO.fullmatch(endereco):
            raise ValueError("Use o 'Endereço secreto no formato iCal' (termina em basic.ics).")
        cal = baixar(endereco)
        CONF.touch(mode=0o600)
        CONF.write_text(json.dumps({"url": endereco}))
        cache.update(quando=time.time(), cal=cal)


def expandir(cal, de: date, ate: date):
    """Um item por dia ocupado, no horário local do Pi. 'ate' é inclusivo."""
    saida = []
    for ev in recurring_ical_events.of(cal).between(de, ate + timedelta(days=1)):
        if str(ev.get("STATUS", "")).upper() == "CANCELLED":
            continue
        ini = ev["DTSTART"].dt
        fim = ev["DTEND"].dt if "DTEND" in ev else ini + ev["DURATION"].dt if "DURATION" in ev else ini
        hora = ""
        if isinstance(ini, datetime):
            if ini.tzinfo:
                ini, fim = ini.astimezone(), fim.astimezone()
            hora = f"{ini:%H:%M}"
            # evento que termina à meia-noite não ocupa o dia seguinte
            dia, ultimo = ini.date(), max(ini, fim - timedelta(seconds=1)).date()
        else:
            dia, ultimo = ini, max(ini, fim - timedelta(days=1))
        primeiro = dia
        dia, ultimo = max(dia, de), min(ultimo, ate)
        while dia <= ultimo:
            saida.append({"data": dia.isoformat(), "hora": hora if dia == primeiro else "",
                          "texto": str(ev.get("SUMMARY", "(sem título)"))[:300]})
            dia += timedelta(days=1)
    return sorted(saida, key=lambda e: (e["data"], e["hora"]))


def eventos(de: date, ate: date, forcar=False):
    endereco = url()
    if not endereco:
        return {"conectada": False, "eventos": [], "aviso": ""}
    aviso = ""
    with trava:
        if forcar or cache["cal"] is None or time.time() - cache["quando"] > VALIDADE:
            try:
                cache.update(cal=baixar(endereco), quando=time.time())
            except ValueError as e:
                aviso = str(e)
        cal = cache["cal"]
    return {"conectada": True, "eventos": expandir(cal, de, ate) if cal else [], "aviso": aviso}
