"""
Aplicação web do Trabalho Prático de Banco de Dados (base IMDb Filmes).

Para rodar:
    pip install -r requirements.txt
    python app.py
e abra http://127.0.0.1:5000 no navegador.
"""
import os
import psycopg2
from flask import Flask, render_template

import config
from db import consultar_um, fechar_conexao
from formatos import registrar_filtros
from rotas import api, avaliacoes, consultas, equipes, estudios, filmes, generos, pessoas

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.teardown_appcontext(fechar_conexao)
registrar_filtros(app)

for modulo in (filmes, pessoas, equipes, estudios, generos, avaliacoes, consultas, api):
    app.register_blueprint(modulo.bp)


# As 12 tabelas do esquema e a posição (linha, coluna) de cada uma no mapa do painel
TABELAS = [
    # nome,             tipo,          página que gerencia a tabela,   linha, coluna
    ("Genero",          "entidade",    "generos.lista",                1, 1),
    ("Pertence",        "associativa", "generos.lista",                1, 2),
    ("Filme",           "entidade",    "filmes.lista",                 1, 3),
    ("Produz",          "associativa", "estudios.lista",               1, 4),
    ("Estudio",         "entidade",    "estudios.lista",               1, 5),
    ("Atua",            "associativa", "pessoas.lista",                2, 2),
    ("Avaliacao",       "entidade",    "avaliacoes.lista",             2, 3),
    ("Equipe_Producao", "entidade",    "equipes.lista",                2, 4),
    ("Ator",            "entidade",    "pessoas.lista",                3, 2),
    ("Faz_Parte",       "associativa", "equipes.lista",                3, 4),
    ("Pessoa",          "entidade",    "pessoas.lista",                4, 2),
    ("Pessoa_Producao", "entidade",    "pessoas.lista",                4, 4),
]

# Chaves estrangeiras (tabela que referencia -> tabela referenciada)
LIGACOES = [
    ("Pertence", "Genero"), ("Pertence", "Filme"),
    ("Produz", "Filme"), ("Produz", "Estudio"),
    ("Atua", "Filme"), ("Atua", "Ator"),
    ("Avaliacao", "Filme"), ("Filme", "Equipe_Producao"),
    ("Ator", "Pessoa"), ("Pessoa_Producao", "Pessoa"),
    ("Faz_Parte", "Equipe_Producao"), ("Faz_Parte", "Pessoa_Producao"),
]


@app.route("/")
def painel():
    contagens = consultar_um(
        "SELECT " + ",\n       ".join(f"(SELECT COUNT(*) FROM {t[0]}) AS {t[0].lower()}" for t in TABELAS)
    )
    return render_template("painel.html", tabelas=TABELAS, ligacoes=LIGACOES, contagens=contagens)


# -------------------------------------------------------------
# Páginas de erro
# -------------------------------------------------------------
@app.errorhandler(psycopg2.OperationalError)
def erro_conexao(e):
    cfg = config.db_info_segura()
    return render_template("erro_conexao.html", erro=str(e).strip(), cfg=cfg), 503


@app.errorhandler(404)
def nao_encontrado(_e):
    return render_template("erro.html", titulo="Registro não encontrado",
                           mensagem="O endereço não existe ou o registro foi excluído."), 404


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG", "1") == "1",
    )
