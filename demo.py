"""Carrega dados de exemplo (fictícios) para testar ou demonstrar o Prumo.
Uso:  .venv/bin/python demo.py     (só em instalação nova: recusa se já houver notas)"""
import json
import sqlite3
from contextlib import closing
from datetime import date, timedelta

import app  # cria o banco se ainda não existir

hoje = date.today()
d = lambda n=0: (hoje + timedelta(days=n)).isoformat()
J = lambda o: json.dumps(o, ensure_ascii=False)
RICO = ('<!--rico-->' '<span style="font-size:xx-large;font-weight:bold">Reunião de segunda</span><br><br>Pauta:<br>'
        '• <span style="color:#ef4444;font-weight:bold">Fechar o orçamento</span> até quarta<br>• Revisar o contrato<br>'
        '• <span style="background-color:#fde047;color:#111827">Ligar para o cliente da obra</span>')
linhas = [
    ("Escala", "escala", J({"texto": "Escala", "tipo": "12x36", "base": d(), "ini": "19:00", "fim": "07:00", "dias": [], "trab": 6, "desc": 1, "extra": [], "folga": [], "periodos": []})),
    ("Passagem recebida", "diario", J({"texto": "Passagem recebida do turno anterior", "data": d(), "hora": "19:05", "aberta": False, "pendente": False})),
    ("Reunião com o cliente", "diario", J({"texto": "Reunião com o cliente da obra", "data": d(), "hora": "20:30", "aberta": False, "pendente": False})),
    ("Fornecedor", "diario", J({"texto": "Ligação do fornecedor sobre o prazo", "data": d(), "hora": "21:15", "aberta": True, "pendente": False})),
    ("Proposta", "diario", J({"texto": "Enviar proposta revisada", "data": d(), "hora": "21:40", "aberta": False, "pendente": True})),
    ("Orçamento", "tarefa", J({"texto": "Fechar o orçamento de dezembro", "prazo": d(2), "prio": "alta", "rep": "", "feita": False, "passos": [{"texto": "Reunir notas fiscais", "feito": True}, {"texto": "Conferir valores", "feito": False}]})),
    ("Condomínio", "tarefa", J({"texto": "Pagar o condomínio", "prazo": d(3), "prio": "normal", "rep": "mes", "feita": False, "passos": []})),
    ("Escala do mês", "tarefa", J({"texto": "Revisar a escala do mês", "prazo": d(5), "prio": "normal", "rep": "semana", "feita": False, "passos": []})),
    ("Contador", "tarefa", J({"texto": "Ligar para o contador", "prazo": "", "prio": "baixa", "rep": "", "feita": False, "passos": []})),
    ("Almoço", "evento", J({"texto": "Almoço com a equipe", "data": d(1), "hora": "12:00", "rep": ""})),
    ("Consulta", "evento", J({"texto": "Consulta de rotina", "data": d(3), "hora": "15:30", "rep": ""})),
    ("Ideias para o projeto", "amarelo", "Ideias para o projeto:\n- painel simples\n- lembrete semanal\n- backup no Drive"),
    ("Compras", "verde", "Compras\n• café\n• filtro de papel\n• pilhas"),
    ("Aniversário da Ana", "rosa", "Aniversário da Ana\nsexta, 18h"),
    ("Wi-Fi da visita", "azul", "Wi-Fi da visita\nrede: casa-visita"),
    ("Livro", "roxo", "Livro: A Arte da Guerra\nparei no cap. 4"),
    ("Reunião de segunda", "bloco", RICO),
    ("Modelos de mensagem", "bloco", "Olá! Segue a proposta revisada.\nQualquer dúvida, estou à disposição."),
]
with closing(sqlite3.connect(app.DB)) as c, c:
    if c.execute("SELECT COUNT(*) FROM notas").fetchone()[0]:
        raise SystemExit("Já existem notas aqui; não carreguei o exemplo para não misturar com os seus dados.")
    c.executemany("INSERT INTO notas(titulo,categoria,corpo,imagens,ocr) VALUES(?,?,?,'','')", linhas)
print(f"{len(linhas)} itens de exemplo carregados.")
