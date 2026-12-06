"""Usuários e senhas. Definir/trocar a senha: python3 auth.py [usuario]  (padrão: admin)"""
import getpass, hashlib, hmac, json, os, re, secrets, sys, threading, time
from pathlib import Path

DATA = Path(os.environ.get("PRUMO_DATA", os.environ.get("CADERNO_DATA", Path(__file__).parent / "data")))
ARQ = DATA / "login.json"
VALIDADE = 12 * 3600
AREAS = ("notas", "bloco", "agenda", "tarefas", "diario")
NOME = re.compile(r"[a-z0-9._-]{2,30}")
MINIMO = 12
sessoes = {}   # token -> (expira, usuario, versao da senha)
falhas = {}    # ip -> horarios das tentativas erradas
trava = threading.RLock()


def _hash(senha, sal):
    return hashlib.scrypt(senha.encode(), salt=sal, n=2**14, r=8, p=1).hex()


def config():
    """{usuario: {sal, hash, papel, areas}} ou None se ainda não há senha."""
    try:
        d = json.loads(ARQ.read_text())
    except FileNotFoundError:
        return None
    if "usuarios" not in d:   # formato antigo, de senha única
        d = {"usuarios": {"admin": {**d, "papel": "admin", "areas": []}}}
    return d["usuarios"]


def _gravar(usuarios):
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = ARQ.with_suffix(".tmp")
    tmp.touch(mode=0o600)
    tmp.write_text(json.dumps({"usuarios": usuarios}))
    tmp.replace(ARQ)


def salvar_usuario(nome, senha="", papel="leitura", areas=()):
    """Cria ou altera. Senha vazia mantém a atual."""
    with trava:
        todos = config() or {}
        if not NOME.fullmatch(nome):
            raise ValueError("Nome: 2 a 30 letras minúsculas, números, ponto, _ ou -")
        if papel not in ("admin", "leitura"):
            raise ValueError("Tipo inválido")
        if nome == "admin" and papel != "admin":
            raise ValueError("O usuário admin não pode virar somente leitura")
        if (senha or nome not in todos) and len(senha) < MINIMO:
            raise ValueError(f"A senha precisa de pelo menos {MINIMO} caracteres")
        u = dict(todos.get(nome, {}))
        if senha:
            sal = secrets.token_bytes(16)
            u.update(sal=sal.hex(), hash=_hash(senha, sal))
        u.update(papel=papel, areas=[a for a in AREAS if a in areas] if papel == "leitura" else [])
        todos[nome] = u
        _gravar(todos)


def apagar_usuario(nome):
    with trava:
        todos = config() or {}
        if nome == "admin":
            raise ValueError("O usuário admin não pode ser apagado")
        if todos.pop(nome, None) is not None:
            _gravar(todos)


def bloqueado(ip):
    agora = time.time()
    for k in list(falhas):
        falhas[k] = [t for t in falhas[k] if agora - t < 900]
        if not falhas[k]:
            del falhas[k]
    # 5 erros por IP ou 30 no total a cada 15 minutos
    return len(falhas.get(ip, [])) >= 5 or sum(map(len, falhas.values())) >= 30


def confere(nome, senha, ip):
    u = (config() or {}).get(nome)
    # conta a tentativa antes de conferir, para nao passar do limite em paralelo
    falhas.setdefault(ip, []).append(time.time())
    # calcula o hash mesmo sem usuario, para o tempo de resposta nao revelar nomes
    calculado = _hash(senha, bytes.fromhex(u["sal"]) if u else b"sem-usuario")
    if not u or not hmac.compare_digest(calculado, u["hash"]):
        return False
    falhas.pop(ip, None)
    return True


def abrir_sessao(nome):
    token = secrets.token_urlsafe(32)
    sessoes[token] = (time.time() + VALIDADE, nome, config()[nome]["hash"])
    return token


def entrar(nome, senha, ip):
    return abrir_sessao(nome) if confere(nome, senha, ip) else None


def valida(token):
    """Dados do usuario da sessao, ou None. Mudancas de papel valem na hora."""
    s = sessoes.get(token or "")
    if not s or s[0] <= time.time():
        return None
    u = (config() or {}).get(s[1])
    if not u or u["hash"] != s[2]:
        return None
    return {"usuario": s[1], "papel": u["papel"], "areas": u["areas"]}


if __name__ == "__main__":
    nome = sys.argv[1] if len(sys.argv) > 1 else "admin"
    s = getpass.getpass(f"Nova senha de {nome} (minimo {MINIMO}): ")
    if s != getpass.getpass("Repita: "):
        sys.exit("Senhas diferentes. Nada foi alterado.")
    atual = (config() or {}).get(nome, {})
    try:
        salvar_usuario(nome, s, atual.get("papel", "admin"), atual.get("areas", ()))
    except ValueError as e:
        sys.exit(f"{e}. Nada foi alterado.")
    print("Senha definida.")
