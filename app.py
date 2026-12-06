"""Prumo: rede local direta ou HTTPS externo (nginx) com login."""
import ipaddress, os, shutil, sqlite3, subprocess, threading, uuid
from contextlib import closing
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import agenda
import auth
import backup

BASE = Path(__file__).parent
DATA = Path(os.environ.get("PRUMO_DATA", os.environ.get("CADERNO_DATA", BASE / "data")))
IMG = DATA / "img"
IMG.mkdir(parents=True, exist_ok=True)
DB = DATA / "caderno.db"
# nomes aceitos no cabecalho Host, alem de IPs (ex.: "raspberrypi,raspberrypi.local")
HOSTS = {h.strip() for h in os.environ.get("PRUMO_HOSTS", os.environ.get("CADERNO_HOSTS", "localhost,raspberrypi,raspberrypi.local,dietpi,dietpi.local")).split(",")}


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


with closing(db()) as c, c:
    c.execute("""CREATE TABLE IF NOT EXISTS notas(
        id INTEGER PRIMARY KEY, titulo TEXT NOT NULL, categoria TEXT NOT NULL,
        corpo TEXT NOT NULL DEFAULT '', imagens TEXT NOT NULL DEFAULT '',
        ocr TEXT NOT NULL DEFAULT '', atualizado TEXT DEFAULT (datetime('now','localtime')))""")

with closing(db()) as c:
    for r in c.execute("SELECT * FROM notas"):
        backup.espelhar(r["id"], r["titulo"], r["categoria"], r["corpo"])

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
threading.Thread(target=backup.agendador, daemon=True).start()


def local(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.is_private or a.is_loopback


DOMINIO = os.environ.get("PRUMO_DOMINIO", os.environ.get("CADERNO_DOMINIO", "")).lower()

# o que cada área liberada permite a um usuário de leitura ver
CORES = ("amarelo", "verde", "rosa", "roxo", "azul", "cinza")
CATEGORIAS = {"notas": (*CORES, "layout"), "bloco": ("bloco", "favoritos"), "agenda": ("evento", "escala"),
              "tarefas": ("tarefa",), "diario": ("diario",)}
ADMIN = {"usuario": "admin", "papel": "admin", "areas": []}


def categorias_de(u):
    return {c for a in u["areas"] for c in CATEGORIAS.get(a, ())}


def imagem_liberada(u, nome):
    if "notas" not in u["areas"]:
        return False
    with closing(db()) as c:
        return any(nome in r["imagens"].split(",") for r in c.execute(
            f"SELECT imagens FROM notas WHERE categoria IN ({','.join('?' * len(CORES))})", CORES))


def leitura_pode(u, metodo, caminho):
    """Lista do que é permitido; tudo que não estiver aqui é negado."""
    if (metodo, caminho) in (("POST", "/sair"), ("POST", "/api/eu/senha")):
        return True
    if metodo not in ("GET", "HEAD"):
        return False
    if caminho in ("/", "/api/eu", "/api/notas"):
        return True
    if caminho == "/api/agenda":
        return "agenda" in u["areas"]
    return caminho.startswith("/img/") and imagem_liberada(u, caminho[5:])


@app.middleware("http")
async def acesso(req: Request, call_next):
    host = req.url.hostname or ""
    origem = req.client.host if req.client else ""
    proxied = any(h in req.headers for h in ("x-forwarded-for", "x-forwarded-host", "forwarded"))
    tem_senha = auth.config() is not None
    if proxied:
        # de fora: somente pelo Caddy deste Pi, em HTTPS, no seu dominio e com senha definida
        ok = (tem_senha and DOMINIO and host == DOMINIO and origem in ("127.0.0.1", "::1")
              and req.headers.get("x-forwarded-proto") == "https")
        # conectar a conta Google so de dentro de casa
        ok = ok and req.url.path != "/api/backup/google"
    else:
        ok = local(origem) and (local(host) or host in HOSTS)
    if not ok:
        return JSONResponse({"detail": "Acesso não permitido por este caminho."}, 403)
    # impede que outro site aberto no seu navegador grave ou apague notas
    if req.method not in ("GET", "HEAD") and req.headers.get("x-caderno") != "1":
        return JSONResponse({"detail": "Requisicao recusada."}, 403)
    # sem senha cadastrada (só rede local), quem acessa é admin
    usuario = ADMIN
    if tem_senha and req.url.path != "/login" and not publico(req.url.path):
        usuario = auth.valida(req.cookies.get("sessao"))
        if not usuario:
            if req.url.path == "/":
                return RedirectResponse("/login", 303)
            return JSONResponse({"detail": "Faça login."}, 401)
        if usuario["papel"] != "admin" and not leitura_pode(usuario, req.method, req.scope["path"]):
            return JSONResponse({"detail": "Seu usuário é somente leitura."}, 403)
    req.state.usuario = usuario
    resp = await call_next(req)
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


# arquivos do app instalável: o navegador os busca sem cookie, então não pedem login
PUBLICOS = {"/manifest.webmanifest", "/sw.js", "/favicon.ico"}
publico = lambda c: c in PUBLICOS or (c.startswith("/icons/") and "/" not in c[7:] and ".." not in c)


@app.get("/manifest.webmanifest")
def manifesto():
    return FileResponse(BASE / "static" / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker():
    return FileResponse(BASE / "static" / "sw.js", media_type="text/javascript")


@app.get("/favicon.ico")
def favicon():
    return FileResponse(BASE / "static" / "icons" / "favicon-32.png", media_type="image/png")


@app.get("/icons/{nome}")
def icone(nome: str):
    f = BASE / "static" / "icons" / nome
    if not publico("/icons/" + nome) or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f)


class Login(BaseModel):
    usuario: str = Field("admin", max_length=30)
    senha: str = Field(max_length=200)


@app.get("/login")
def tela_login():
    return FileResponse(BASE / "static" / "login.html")


@app.post("/login")
def fazer_login(dados: Login, req: Request):
    # o Caddy acrescenta o IP real no fim do X-Forwarded-For
    ip = req.headers.get("x-forwarded-for", req.client.host).split(",")[-1].strip()
    if auth.bloqueado(ip):
        raise HTTPException(429, "Muitas tentativas")
    token = auth.entrar(dados.usuario.strip().lower() or "admin", dados.senha, ip)
    if not token:
        raise HTTPException(401, "Usuário ou senha incorretos")
    return com_sessao(token, req)


def com_sessao(token, req):
    resp = JSONResponse({"ok": True})
    resp.set_cookie("sessao", token, max_age=auth.VALIDADE, httponly=True, samesite="strict",
                    secure=req.headers.get("x-forwarded-proto") == "https")
    return resp


@app.get("/api/eu")
def eu(req: Request):
    return {**req.state.usuario, "tem_senha": auth.config() is not None}


class TrocaSenha(BaseModel):
    atual: str = Field(max_length=200)
    nova: str = Field(max_length=200)


@app.post("/api/eu/senha")
def trocar_senha(t: TrocaSenha, req: Request):
    nome, u = req.state.usuario["usuario"], req.state.usuario
    ip = req.headers.get("x-forwarded-for", req.client.host).split(",")[-1].strip()
    if auth.bloqueado(ip):
        raise HTTPException(429, "Muitas tentativas. Aguarde 15 minutos.")
    if not auth.confere(nome, t.atual, ip):
        raise HTTPException(400, "Senha atual incorreta")
    if len(t.nova) < auth.MINIMO:
        raise HTTPException(400, f"A nova senha precisa de pelo menos {auth.MINIMO} caracteres")
    auth.salvar_usuario(nome, t.nova, u["papel"], u["areas"])
    return com_sessao(auth.abrir_sessao(nome), req)


class Usuario(BaseModel):
    senha: str = Field("", max_length=200)
    papel: str = Field("leitura", max_length=10)
    areas: list[str] = []


# as rotas abaixo só chegam aqui se o middleware reconheceu um admin
@app.get("/api/usuarios")
def listar_usuarios():
    return [{"usuario": n, "papel": u["papel"], "areas": u["areas"]} for n, u in sorted((auth.config() or {}).items())]


@app.put("/api/usuarios/{nome}")
def salvar_usuario(nome: str, u: Usuario, req: Request):
    if auth.config() is None:
        raise HTTPException(400, "Primeiro defina a senha do admin no Pi: .venv/bin/python auth.py")
    if nome == req.state.usuario["usuario"]:
        raise HTTPException(400, "Para o seu próprio usuário, use Trocar minha senha")
    try:
        auth.salvar_usuario(nome, u.senha, u.papel, u.areas)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.delete("/api/usuarios/{nome}")
def apagar_usuario(nome: str, req: Request):
    if nome == req.state.usuario["usuario"]:
        raise HTTPException(400, "Você não pode apagar o próprio usuário")
    try:
        auth.apagar_usuario(nome)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.post("/sair")
def sair(req: Request):
    auth.sessoes.pop(req.cookies.get("sessao"), None)
    resp = JSONResponse({"ok": True})
    resp.delete_cookie("sessao")
    return resp


class Nota(BaseModel):
    titulo: str = Field(min_length=1, max_length=200)
    categoria: str = Field(min_length=1, max_length=60)
    corpo: str = Field("", max_length=500_000)
    imagens: list[str] = []


def ocr(nomes):
    if not shutil.which("tesseract"):
        return ""
    out = []
    for n in nomes:
        try:
            r = subprocess.run(["tesseract", str(IMG / n), "-", "-l", "por+eng"], capture_output=True, text=True, errors="replace", timeout=60)
            out.append(r.stdout)
        except subprocess.TimeoutExpired:
            pass
    return "\n".join(out)


def validas(nomes):
    return [n for n in nomes if n == Path(n).name and (IMG / n).is_file()]


def saida(r):
    d = dict(r)
    d["imagens"] = [x for x in d["imagens"].split(",") if x]
    d.pop("ocr")
    return d


@app.get("/api/notas")
def listar(req: Request, q: str = "", categoria: str = ""):
    sql, args = "SELECT * FROM notas WHERE 1=1", []
    for termo in q.split():
        sql += " AND (titulo LIKE ? OR corpo LIKE ? OR ocr LIKE ?)"
        args += [f"%{termo}%"] * 3
    if categoria:
        sql += " AND categoria=?"
        args.append(categoria)
    with closing(db()) as c:
        linhas = [saida(r) for r in c.execute(sql + " ORDER BY atualizado DESC, id DESC", args)]
    u = req.state.usuario
    if u["papel"] != "admin":
        linhas = [x for x in linhas if x["categoria"] in categorias_de(u)]
    return linhas


@app.post("/api/notas")
def criar(n: Nota):
    imgs = validas(n.imagens)
    with closing(db()) as c, c:
        cur = c.execute("INSERT INTO notas(titulo,categoria,corpo,imagens,ocr) VALUES(?,?,?,?,?)",
                        (n.titulo, n.categoria, n.corpo, ",".join(imgs), ocr(imgs)))
    backup.arquivar_txt(cur.lastrowid)
    backup.espelhar(cur.lastrowid, n.titulo, n.categoria, n.corpo)
    return {"id": cur.lastrowid}


@app.put("/api/notas/{nid}")
def editar(nid: int, n: Nota):
    imgs = validas(n.imagens)
    with closing(db()) as c, c:
        cur = c.execute("""UPDATE notas SET titulo=?,categoria=?,corpo=?,imagens=?,ocr=?,
            atualizado=datetime('now','localtime') WHERE id=?""",
                        (n.titulo, n.categoria, n.corpo, ",".join(imgs), ocr(imgs), nid))
    if not cur.rowcount:
        raise HTTPException(404)
    backup.espelhar(nid, n.titulo, n.categoria, n.corpo)
    return {"id": nid}


@app.delete("/api/notas/{nid}")
def apagar(nid: int):
    # os arquivos de imagem ficam em data/img, por seguranca
    with closing(db()) as c, c:
        c.execute("DELETE FROM notas WHERE id=?", (nid,))
    backup.arquivar_txt(nid)
    return {"ok": True}


@app.post("/api/imagens")
async def enviar(req: Request):
    dados = bytearray()
    async for parte in req.stream():
        dados += parte
        if len(dados) > 10_000_000:
            raise HTTPException(413, "Imagem maior que 10 MB")
    tipos = {b"\x89PNG": "png", b"\xff\xd8\xff": "jpg", b"GIF8": "gif", b"RIFF": "webp"}
    ext = next((e for m, e in tipos.items() if dados.startswith(m)), None)
    if not ext:
        raise HTTPException(415, "Formato nao suportado")
    nome = f"{uuid.uuid4().hex}.{ext}"
    (IMG / nome).write_bytes(dados)
    return {"nome": nome}


class ConfBackup(BaseModel):
    automatico: bool
    hora: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    dias: int = Field(ge=1, le=365)
    remote: str = Field("", max_length=60)
    pasta: str = Field("prumo", max_length=100, pattern=r"^[A-Za-z0-9_\-/]*$")


@app.get("/api/backup")
def ver_backup():
    return {"conf": backup.ler(), "remotes": backup.remotes(), "rclone": bool(shutil.which("rclone")),
            "arquivos": [{"nome": f.name, "kb": f.stat().st_size // 1024} for f in backup.arquivos()[:10]]}


@app.put("/api/backup")
def salvar_backup(c: ConfBackup):
    # sem login: so aceita destinos ja cadastrados no rclone pelo terminal
    if c.remote and c.remote not in backup.remotes():
        raise HTTPException(400, "Destino não cadastrado no rclone")
    atual = backup.ler()
    # mudou o horario: permite rodar de novo hoje
    if c.hora != atual["hora"]:
        atual.pop("dia", None)
    backup.gravar({**atual, **c.model_dump()})
    return {"ok": True}


class Agenda(BaseModel):
    url: str = Field("", max_length=600)


@app.get("/api/agenda")
def ver_agenda(de: date, ate: date, forcar: bool = False):
    if not 0 <= (ate - de).days <= 62:
        raise HTTPException(400, "Intervalo inválido")
    return agenda.eventos(de, ate, forcar)


@app.put("/api/agenda")
def conectar_agenda(a: Agenda):
    try:
        agenda.conectar(a.url)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


class Google(BaseModel):
    token: str = Field(min_length=20, max_length=10_000)
    senha: str = Field(min_length=8, max_length=100, pattern=r"^[^\r\n]+$")


@app.post("/api/backup/google")
def google(g: Google):
    try:
        backup.conectar_google(g.token, g.senha)
    except (ValueError, OSError, subprocess.TimeoutExpired) as e:
        # nunca devolve o comando nem o token na mensagem
        raise HTTPException(400, str(e) if isinstance(e, ValueError) else "Falha ao executar o rclone")
    return {"ok": True}


@app.post("/api/backup/agora")
def backup_agora():
    return backup.executar()


@app.get("/api/backup/arquivo/{nome}")
def baixar_backup(nome: str):
    f = next((f for f in backup.arquivos() if f.name == nome), None)
    if not f:
        raise HTTPException(404)
    return FileResponse(f, filename=f.name)


@app.get("/")
def home():
    return FileResponse(BASE / "static" / "index.html")


app.mount("/img", StaticFiles(directory=IMG), name="img")
