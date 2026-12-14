"""
Consultas do relatório (seção 3.3) e console SQL somente leitura.

As 10 consultas são as mesmas do trabalho, com os valores fixos
(ano, nota, cargo, LIMIT) transformados em parâmetros que podem ser
alterados na tela.
"""
import time
from decimal import Decimal, InvalidOperation

import psycopg2
from flask import Blueprint, abort, render_template, request

from db import conexao, mensagem_erro

bp = Blueprint("consultas", __name__)

LIMITE = {"nome": "limite", "rotulo": "Limite de linhas", "tipo": "int", "padrao": 10, "min": 1, "max": 1000}

SECOES = {
    "3.3.1": "Seleção e projeção",
    "3.3.2": "Junção de duas relações",
    "3.3.3": "Junção de três ou mais relações",
    "3.3.4": "Funções de agregação com junção",
}

CONSULTAS = [
    {
        "numero": 1,
        "secao": "3.3.1",
        "descricao": "Recuperar o título, o ano de lançamento e a duração dos filmes lançados a partir do ano "
                     "informado que possuem duração cadastrada, ordenados dos mais recentes para os mais antigos.",
        "tabelas": ["Filme"],
        "sql": """SELECT
    titulo_filme,
    ano_lancamento,
    duracao
FROM Filme
WHERE ano_lancamento >= %(ano)s
  AND duracao IS NOT NULL
ORDER BY ano_lancamento DESC, titulo_filme ASC
LIMIT %(limite)s;""",
        "parametros": [
            {"nome": "ano", "rotulo": "A partir do ano", "tipo": "int", "padrao": 2020, "min": 1900, "max": 2100},
            LIMITE,
        ],
    },
    {
        "numero": 2,
        "secao": "3.3.1",
        "descricao": "Recuperar os registros dos profissionais da equipe de produção que atuam no cargo "
                     "informado (por padrão, Director), ordenados pelo identificador de produção.",
        "tabelas": ["Pessoa_Producao"],
        "sql": """SELECT
    id_pessoa_producao,
    id_pessoa,
    cargo
FROM Pessoa_Producao
WHERE cargo = %(cargo)s
ORDER BY id_pessoa_producao ASC
LIMIT %(limite)s;""",
        "parametros": [
            {"nome": "cargo", "rotulo": "Cargo", "tipo": "escolha", "padrao": "Director",
             "opcoes": ["Director", "Writer"]},
            LIMITE,
        ],
    },
    {
        "numero": 3,
        "secao": "3.3.2",
        "descricao": "Recuperar o título do filme, o ano de lançamento e a nota de avaliação no IMDb "
                     "dos filmes com nota maior que o valor informado.",
        "tabelas": ["Filme", "Avaliacao"],
        "sql": """SELECT
    f.titulo_filme,
    f.ano_lancamento,
    a.nota
FROM Filme f
JOIN Avaliacao a ON a.id_filme = f.id_filme
WHERE a.nota > %(nota)s
ORDER BY a.nota DESC
LIMIT %(limite)s;""",
        "parametros": [
            {"nome": "nota", "rotulo": "Nota maior que", "tipo": "decimal", "padrao": Decimal("8.5"), "min": 0, "max": 10},
            LIMITE,
        ],
    },
    {
        "numero": 4,
        "secao": "3.3.2",
        "descricao": "Recuperar o título dos filmes e o nome da equipe de produção responsável por cada obra.",
        "tabelas": ["Filme", "Equipe_Producao"],
        "sql": """SELECT
    f.titulo_filme,
    f.ano_lancamento,
    ep.nome_equipe
FROM Filme f
JOIN Equipe_Producao ep ON ep.id_producao = f.id_producao
ORDER BY f.titulo_filme ASC
LIMIT %(limite)s;""",
        "parametros": [LIMITE],
    },
    {
        "numero": 5,
        "secao": "3.3.2",
        "descricao": "Recuperar o nome das pessoas cadastradas que possuem especialização como atores, "
                     "com seus respectivos identificadores de ator.",
        "tabelas": ["Pessoa", "Ator"],
        "sql": """SELECT
    a.id_ator,
    p.nome
FROM Pessoa p
JOIN Ator a ON a.id_pessoa = p.id_pessoa
ORDER BY p.nome ASC
LIMIT %(limite)s;""",
        "parametros": [LIMITE],
    },
    {
        "numero": 6,
        "secao": "3.3.3",
        "descricao": "Recuperar o título dos filmes lançados depois do ano informado, com seus gêneros "
                     "(junção de Filme, Pertence e Genero).",
        "tabelas": ["Filme", "Pertence", "Genero"],
        "sql": """SELECT
    f.titulo_filme,
    f.ano_lancamento,
    g.nome_genero
FROM Filme f
JOIN Pertence pe ON pe.id_filme = f.id_filme
JOIN Genero g ON g.id_genero = pe.id_genero
WHERE f.ano_lancamento > %(ano)s
ORDER BY f.ano_lancamento DESC, f.titulo_filme ASC
LIMIT %(limite)s;""",
        "parametros": [
            {"nome": "ano", "rotulo": "Lançados depois de", "tipo": "int", "padrao": 2015, "min": 1900, "max": 2100},
            LIMITE,
        ],
    },
    {
        "numero": 7,
        "secao": "3.3.3",
        "descricao": "Recuperar o nome dos atores e os títulos dos filmes em que atuaram "
                     "(junção de Pessoa, Ator, Atua e Filme).",
        "tabelas": ["Pessoa", "Ator", "Atua", "Filme"],
        "sql": """SELECT
    p.nome AS nome_ator,
    f.titulo_filme,
    f.ano_lancamento
FROM Pessoa p
JOIN Ator a ON a.id_pessoa = p.id_pessoa
JOIN Atua at ON at.id_ator = a.id_ator
JOIN Filme f ON f.id_filme = at.id_filme
ORDER BY p.nome ASC, f.ano_lancamento DESC
LIMIT %(limite)s;""",
        "parametros": [LIMITE],
    },
    {
        "numero": 8,
        "secao": "3.3.3",
        "descricao": "Recuperar o título dos filmes, os estúdios responsáveis pela produção e a nota recebida "
                     "(junção de Filme, Produz, Estudio e Avaliacao).",
        "tabelas": ["Filme", "Produz", "Estudio", "Avaliacao"],
        "sql": """SELECT
    f.titulo_filme,
    e.nome_estudio,
    av.nota
FROM Filme f
JOIN Produz pr ON pr.id_filme = f.id_filme
JOIN Estudio e ON e.id_estudio = pr.id_estudio
JOIN Avaliacao av ON av.id_filme = f.id_filme
WHERE av.nota >= %(nota)s
ORDER BY av.nota DESC
LIMIT %(limite)s;""",
        "parametros": [
            {"nome": "nota", "rotulo": "Nota mínima", "tipo": "decimal", "padrao": Decimal("8.0"), "min": 0, "max": 10},
            LIMITE,
        ],
    },
    {
        "numero": 9,
        "secao": "3.3.4",
        "descricao": "Recuperar os gêneros com maior quantidade de filmes e a média das notas dos filmes "
                     "de cada gênero (COUNT e AVG).",
        "tabelas": ["Genero", "Pertence", "Filme", "Avaliacao"],
        "sql": """SELECT
    g.nome_genero,
    COUNT(f.id_filme) AS total_filmes,
    ROUND(AVG(av.nota), 2) AS media_nota
FROM Genero g
JOIN Pertence pe ON pe.id_genero = g.id_genero
JOIN Filme f ON f.id_filme = pe.id_filme
JOIN Avaliacao av ON av.id_filme = f.id_filme
GROUP BY g.id_genero, g.nome_genero
ORDER BY total_filmes DESC
LIMIT %(limite)s;""",
        "parametros": [LIMITE],
    },
    {
        "numero": 10,
        "secao": "3.3.4",
        "descricao": "Recuperar os estúdios com maior número de filmes, com o total de produções e o ano "
                     "do filme mais recente de cada um (COUNT e MAX).",
        "tabelas": ["Estudio", "Produz", "Filme"],
        "sql": """SELECT
    e.nome_estudio,
    COUNT(f.id_filme) AS quantidade_filmes,
    MAX(f.ano_lancamento) AS ultimo_lancamento
FROM Estudio e
JOIN Produz pr ON pr.id_estudio = e.id_estudio
JOIN Filme f ON f.id_filme = pr.id_filme
GROUP BY e.id_estudio, e.nome_estudio
ORDER BY quantidade_filmes DESC
LIMIT %(limite)s;""",
        "parametros": [LIMITE],
    },
]


def _ler_parametros(consulta, args):
    valores, erros = {}, {}
    for p in consulta["parametros"]:
        bruto = (args.get(p["nome"]) or "").strip()
        if not bruto:
            valores[p["nome"]] = p["padrao"]
            continue
        try:
            if p["tipo"] == "int":
                v = int(bruto)
            elif p["tipo"] == "decimal":
                v = Decimal(bruto.replace(",", "."))
            else:
                v = bruto
                if v not in p["opcoes"]:
                    raise ValueError
        except (ValueError, InvalidOperation):
            erros[p["nome"]] = "Valor inválido."
            valores[p["nome"]] = p["padrao"]
            continue
        if "min" in p and not (p["min"] <= v <= p["max"]):
            erros[p["nome"]] = f"Use um valor entre {p['min']} e {p['max']}."
            v = p["padrao"]
        valores[p["nome"]] = v
    return valores, erros


def _rodar_somente_leitura(sql, params=None, max_linhas=500):
    """Executa dentro de uma transação READ ONLY, com limite de 15 s, e desfaz tudo no final."""
    conn = conexao()
    conn.rollback()
    try:
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute("SET LOCAL statement_timeout = '15s'")
            inicio = time.perf_counter()
            if params is None:
                cur.execute(sql)
            else:
                cur.execute(sql, params)
            ms = (time.perf_counter() - inicio) * 1000
            texto = cur.query.decode("utf-8") if isinstance(cur.query, bytes) else str(cur.query)
            if cur.description:
                colunas = [d.name for d in cur.description]
                linhas = cur.fetchmany(max_linhas + 1)
                cortado = len(linhas) > max_linhas
                numericas = {
                    i for i in range(len(colunas))
                    if any(isinstance(l[i], (int, float, Decimal)) and not isinstance(l[i], bool) for l in linhas[:50])
                }
                return {"colunas": colunas, "linhas": linhas[:max_linhas], "total": cur.rowcount,
                        "cortado": cortado, "ms": ms, "sql": texto, "numericas": numericas}
            return {"colunas": [], "linhas": [], "total": cur.rowcount, "cortado": False, "ms": ms, "sql": texto,
                    "numericas": set()}
    finally:
        conn.rollback()


# =============================================================
# Consultas do relatório
# =============================================================
@bp.route("/consultas/")
def lista():
    return render_template("consultas/lista.html", consultas=CONSULTAS, secoes=SECOES)


@bp.route("/consultas/<int:numero>")
def executar_consulta(numero):
    if not 1 <= numero <= len(CONSULTAS):
        abort(404)
    consulta = CONSULTAS[numero - 1]
    valores, erros = _ler_parametros(consulta, request.args)
    resultado, erro = None, None
    try:
        resultado = _rodar_somente_leitura(consulta["sql"], valores)
    except psycopg2.Error as e:
        erro = mensagem_erro(e)
    return render_template(
        "consultas/consulta.html",
        consulta=consulta, secoes=SECOES, valores=valores, erros=erros,
        resultado=resultado, erro=erro, total_consultas=len(CONSULTAS),
    )


# =============================================================
# Console SQL (somente leitura)
# =============================================================
COMANDOS_PERMITIDOS = ("select", "with", "explain", "show", "values", "table")

EXEMPLOS = [
    (
        "Filmes dirigidos por uma pessoa",
        """SELECT f.titulo_filme, f.ano_lancamento, av.nota
FROM Pessoa p
JOIN Pessoa_Producao pp ON pp.id_pessoa = p.id_pessoa
JOIN Faz_Parte fp ON fp.id_pessoa_producao = pp.id_pessoa_producao
JOIN Filme f ON f.id_producao = fp.id_producao
LEFT JOIN Avaliacao av ON av.id_filme = f.id_filme
WHERE p.nome = 'Christopher Nolan'
  AND pp.cargo = 'Director'
ORDER BY f.ano_lancamento;""",
    ),
    (
        "Atores com mais filmes",
        """SELECT p.nome, COUNT(*) AS filmes
FROM Atua at
JOIN Ator a ON a.id_ator = at.id_ator
JOIN Pessoa p ON p.id_pessoa = a.id_pessoa
GROUP BY p.id_pessoa, p.nome
ORDER BY filmes DESC
LIMIT 20;""",
    ),
    (
        "Filmes e nota média por década",
        """SELECT (f.ano_lancamento / 10) * 10 AS decada,
       COUNT(*) AS filmes,
       ROUND(AVG(av.nota), 2) AS media_nota
FROM Filme f
LEFT JOIN Avaliacao av ON av.id_filme = f.id_filme
GROUP BY 1
ORDER BY 1;""",
    ),
    (
        "Pessoas que dirigem e também atuam",
        """SELECT p.nome
FROM Pessoa p
JOIN Ator a ON a.id_pessoa = p.id_pessoa
JOIN Pessoa_Producao pp ON pp.id_pessoa = p.id_pessoa
WHERE pp.cargo = 'Director'
ORDER BY p.nome
LIMIT 50;""",
    ),
    (
        "Colunas da tabela Filme",
        """SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_name = 'filme'
ORDER BY ordinal_position;""",
    ),
]


def _quantos_comandos(sql):
    """Conta os comandos separados por ';' ignorando textos entre aspas e comentários."""
    comandos, atual, i, n = 0, "", 0, len(sql)
    while i < n:
        c = sql[i]
        if c in ("'", '"'):
            fim = sql.find(c, i + 1)
            while fim != -1 and fim + 1 < n and sql[fim + 1] == c:  # aspas escapadas ('')
                fim = sql.find(c, fim + 2)
            i = n if fim == -1 else fim + 1
            atual += "x"
            continue
        if sql.startswith("--", i):
            fim = sql.find("\n", i)
            i = n if fim == -1 else fim
            continue
        if sql.startswith("/*", i):
            fim = sql.find("*/", i + 2)
            i = n if fim == -1 else fim + 2
            continue
        if c == ";":
            if atual.strip():
                comandos += 1
            atual = ""
        else:
            atual += c
        i += 1
    if atual.strip():
        comandos += 1
    return comandos


def _primeira_palavra(sql):
    linhas = [l for l in sql.splitlines() if l.strip() and not l.strip().startswith("--")]
    texto = " ".join(linhas).strip().lstrip("(")
    return texto.split(None, 1)[0].lower() if texto else ""


@bp.route("/sql", methods=["GET", "POST"])
def console():
    sql = request.values.get("sql", "")
    resultado, erro = None, None
    if request.method == "POST" and sql.strip():
        if _quantos_comandos(sql) > 1:
            erro = "Envie um comando por vez."
        elif _primeira_palavra(sql) not in COMANDOS_PERMITIDOS:
            erro = ("O console é somente leitura: use SELECT (ou WITH, EXPLAIN, SHOW). "
                    "Para cadastrar, alterar ou excluir, use as telas de cada tabela.")
        else:
            try:
                resultado = _rodar_somente_leitura(sql)
            except psycopg2.Error as e:
                erro = mensagem_erro(e)
    return render_template("consultas/console.html", sql=sql, resultado=resultado, erro=erro, exemplos=EXEMPLOS)
