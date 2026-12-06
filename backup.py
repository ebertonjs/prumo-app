"""Backup do Prumo: .tar.gz local (banco + imagens) e envio opcional pelo rclone."""
import json, os, re, shutil, sqlite3, subprocess, tarfile, tempfile, threading, time
from contextlib import closing
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).parent
DATA = Path(os.environ.get("PRUMO_DATA", os.environ.get("CADERNO_DATA", BASE / "data")))
PASTA = Path(os.environ.get("PRUMO_BACKUPS", os.environ.get("CADERNO_BACKUPS", BASE / "backups")))
CONF = DATA / "backup.json"
PADRAO = {"automatico": False, "hora": "03:30", "dias": 30, "remote": "", "pasta": "prumo"}
trava = threading.Lock()
TXT = DATA / "txt"  # espelho em texto puro de cada nota, independente do banco


def texto_puro(corpo):
    """Textos formatados guardam HTML; no .txt do backup vai só o texto."""
    if not corpo.startswith("<!--rico-->"):
        return corpo
    import re
    from html import unescape
    t = re.sub(r"(?i)<br\s*/?>|</(div|p|li|h[1-3])>", "\n", corpo[11:])
    return unescape(re.sub(r"<[^>]*>", "", t)).strip("\n")


def espelhar(nid, titulo, categoria, corpo):
    corpo = texto_puro(corpo)
    TXT.mkdir(parents=True, exist_ok=True)
    tipo = "bloco" if categoria == "bloco" else "nota"
    tmp = TXT / f"{tipo}-{nid}.tmp"
    tmp.write_text(f"{titulo}\n{'-' * 40}\n{corpo}\n", encoding="utf-8")
    tmp.replace(TXT / f"{tipo}-{nid}.txt")


def arquivar_txt(nid):
    """Nota apagada (ou id reaproveitado): o texto vai para txt/apagadas."""
    for f in (TXT / f"nota-{nid}.txt", TXT / f"bloco-{nid}.txt"):
        if f.exists():
            (TXT / "apagadas").mkdir(exist_ok=True)
            f.replace(TXT / "apagadas" / f"{datetime.now():%Y%m%d_%H%M%S_%f}-{f.name}")


def texto_unico():
    return "\n\n".join(f"===== {f.name} =====\n{f.read_text(encoding='utf-8')}" for f in sorted(TXT.glob("*.txt")))


def conectar_google(token, senha):
    """Cria no rclone os destinos prumo-drive e prumo-cripto (os antigos caderno-* continuam valendo). Nunca sobrescreve."""
    if not shutil.which("rclone"):
        raise ValueError("rclone não instalado no Pi (sudo apt install rclone)")
    if {"prumo-drive", "prumo-cripto", "caderno-drive", "caderno-cripto"} & set(remotes()):
        raise ValueError("Já conectado. Para trocar, apague os destinos com: rclone config")
    ini, fim = token.find("{"), token.rfind("}")
    try:
        t = json.loads(token[ini:fim + 1])
        assert t["access_token"] and t["refresh_token"]
    except Exception:
        raise ValueError("Código inválido: copie tudo entre { e }")

    def rodar(*args, entrada=None):
        r = subprocess.run(["rclone", *args], input=entrada, capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise ValueError("rclone: " + r.stderr.strip()[-300:])
        return r.stdout.strip()

    with trava:
        conf = Path(rodar("config", "file").splitlines()[-1])
        antes = conf.read_text() if conf.exists() else ""
        oculta = rodar("obscure", "-", entrada=senha)
        conf.parent.mkdir(parents=True, exist_ok=True)
        conf.touch(mode=0o600)
        try:
            conf.write_text(antes + f"\n[prumo-drive]\ntype = drive\nscope = drive\ntoken = {json.dumps(t)}\n"
                            f"\n[prumo-cripto]\ntype = crypt\nremote = prumo-drive:prumo\npassword = {oculta}\n")
            rodar("mkdir", "prumo-drive:prumo")  # testa o acesso ao Drive
        except Exception:
            conf.write_text(antes)
            raise
        gravar({**ler(), "remote": "prumo-cripto", "pasta": "backups", "automatico": True})


def ler():
    try:
        return {**PADRAO, "ultimo": None, **json.loads(CONF.read_text())}
    except (OSError, ValueError):
        return {**PADRAO, "ultimo": None}


def gravar(novo):
    tmp = CONF.with_suffix(".tmp")
    tmp.write_text(json.dumps(novo))
    tmp.replace(CONF)


def remotes():
    """{nome: tipo} dos destinos cadastrados no rclone deste usuario."""
    if not shutil.which("rclone"):
        return {}
    try:
        r = subprocess.run(["rclone", "listremotes", "--long"], capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired:
        return {}
    return {m[1]: m[2] for m in (re.match(r"(.+?):\s+(\S+)", l) for l in r.stdout.splitlines()) if m}


def arquivos():
    return sorted([*PASTA.glob("prumo-*.tar.gz"), *PASTA.glob("prumo-*.txt"), *PASTA.glob("caderno-*.tar.gz"), *PASTA.glob("caderno-*.txt")], key=lambda f: f.name, reverse=True)


def executar():
    with trava:
        conf, msg, ok = ler(), "", False
        try:
            PASTA.mkdir(mode=0o700, parents=True, exist_ok=True)
            base = f"prumo-{datetime.now():%Y-%m-%d_%H%M%S}"
            destino = PASTA / f"{base}.tar.gz"
            # o .txt vem primeiro: sai mesmo que o banco esteja corrompido
            texto = PASTA / f"{base}.txt"
            texto.write_text(texto_unico(), encoding="utf-8")
            texto.chmod(0o600)
            def enviar(arq):
                if conf["remote"]:
                    if conf["remote"] not in remotes():
                        raise RuntimeError(f"destino '{conf['remote']}' não existe no rclone")
                    r = subprocess.run(["rclone", "copy", str(arq), f"{conf['remote']}:{conf['pasta']}"],
                                       capture_output=True, text=True, timeout=1800)
                    if r.returncode:
                        raise RuntimeError("rclone: " + r.stderr.strip()[-300:])
            enviar(texto)
            msg = "Texto salvo" + (" e enviado" if conf["remote"] else "")
            with tempfile.TemporaryDirectory() as t:
                copia = Path(t) / "caderno.db"
                with closing(sqlite3.connect(DATA / "caderno.db")) as a, closing(sqlite3.connect(copia)) as b:
                    a.backup(b)
                parcial = destino.with_suffix(".parcial")
                with tarfile.open(parcial, "w:gz") as tar:
                    tar.add(copia, "caderno.db")
                    tar.add(DATA / "img", "img")
                    if TXT.is_dir():
                        tar.add(TXT, "txt")
                parcial.chmod(0o600)
                parcial.replace(destino)
            limite = time.time() - conf["dias"] * 86400
            for f in arquivos():
                if f not in (destino, texto) and f.stat().st_mtime < limite:
                    f.unlink()
            msg, ok = "Cópia local criada", True
            enviar(destino)
            if conf["remote"]:
                msg += " e enviada para a nuvem"
        except Exception as e:
            ok, msg = False, (msg + ". " if msg else "") + f"Falhou: {e}"
        resultado = {"quando": f"{datetime.now():%d/%m/%Y %H:%M}", "ok": ok, "msg": msg}
        gravar({**ler(), "ultimo": resultado})
        return resultado


def agendador():
    while True:
        try:
            c, agora = ler(), datetime.now()
            hoje = f"{agora:%Y-%m-%d}"
            if c["automatico"] and f"{agora:%H:%M}" >= c["hora"] and c.get("dia") != hoje:
                gravar({**c, "dia": hoje})
                executar()
        except Exception as e:
            print("agendador de backup:", e)
        time.sleep(30)


if __name__ == "__main__":
    r = executar()
    print(r["msg"])
    raise SystemExit(0 if r["ok"] else 1)
