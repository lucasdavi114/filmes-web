"""
Acesso ao PostgreSQL.

- Cada requisição abre uma conexão e fecha no final.
- Toda consulta passa por aqui, o que permite mostrar na tela o SQL que foi
  executado (com os valores já preenchidos).
- Os comandos de escrita (INSERT, UPDATE, DELETE) rodam dentro de uma
  transação: se algum falhar, nada é gravado (ROLLBACK).
"""
import math
from contextlib import contextmanager

import psycopg2
import psycopg2.errors
from psycopg2.extras import RealDictCursor
from flask import flash, g

from config import DATABASE_URL, DB_CONFIG, ITENS_POR_PAGINA


# -------------------------------------------------------------
# Conexão
# -------------------------------------------------------------
def conexao():
    """Abre a conexão uma única vez por requisição e reaproveita."""
    if "conn" not in g:
        try:
            if DATABASE_URL:
                g.conn = psycopg2.connect(DATABASE_URL, connect_timeout=10)
            else:
                g.conn = psycopg2.connect(**DB_CONFIG, connect_timeout=5)
        except UnicodeDecodeError as e:
            # No Windows com o PostgreSQL em português, a mensagem de erro da conexão
            # vem em WIN1252 (ex.: "autenticação"), e o psycopg2 tenta ler como UTF-8.
            # Os bytes originais ficam em e.object: decodifica do jeito certo.
            texto = ""
            if isinstance(e.object, (bytes, bytearray)):
                texto = bytes(e.object).decode("cp1252", errors="replace").strip()
            raise psycopg2.OperationalError(
                texto or "O PostgreSQL recusou a conexão. Confira DATABASE_URL ou "
                         "as variáveis PGHOST, PGPORT, PGDATABASE, PGUSER e PGPASSWORD."
            ) from None
        g.conn.set_client_encoding("UTF8")
    return g.conn


def fechar_conexao(_erro=None):
    conn = g.pop("conn", None)
    if conn is not None:
        conn.close()


def _registrar(cur):
    """Guarda o SQL executado para exibir no rodapé da página."""
    sql = cur.query.decode("utf-8") if isinstance(cur.query, bytes) else str(cur.query)
    g.setdefault("sql_pagina", []).append(sql.strip())
    return sql.strip()


# -------------------------------------------------------------
# Leitura (SELECT)
# -------------------------------------------------------------
def consultar(sql, params=None):
    """Executa um SELECT e devolve uma lista de dicionários."""
    with conexao().cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(sql, params)
        _registrar(cur)
        return cur.fetchall()


def consultar_um(sql, params=None):
    """Executa um SELECT e devolve só a primeira linha (ou None)."""
    linhas = consultar(sql, params)
    return linhas[0] if linhas else None


def valor(sql, params=None):
    """Executa um SELECT que devolve um único valor (ex.: COUNT(*))."""
    linha = consultar_um(sql, params)
    return next(iter(linha.values())) if linha else None


# -------------------------------------------------------------
# Escrita (INSERT / UPDATE / DELETE)
# -------------------------------------------------------------
class Transacao:
    def __init__(self):
        self.conn = conexao()
        self.comandos = []
        self.linhas_afetadas = 0

    def executar(self, sql, params=None):
        """Executa um comando; se ele tiver RETURNING, devolve a linha retornada."""
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            self.comandos.append(_registrar(cur))
            self.linhas_afetadas = cur.rowcount
            return cur.fetchone() if cur.description else None


@contextmanager
def transacao():
    """
    Uso:
        with transacao() as t:
            t.executar("INSERT ...", (...))
            t.executar("UPDATE ...", (...))
    Se tudo der certo faz COMMIT; se der erro faz ROLLBACK e repassa o erro.
    """
    t = Transacao()
    # Começa uma transação nova (descarta o que os SELECTs anteriores abriram)
    t.conn.rollback()
    try:
        yield t
    except Exception:
        t.conn.rollback()
        raise
    t.conn.commit()
    # Mostra o SQL na próxima página que for aberta. As mensagens ficam no cookie
    # da sessão (limite de ~4 KB), então comandos muito longos são encurtados.
    for sql in t.comandos:
        if len(sql) > 1200:
            sql = sql[:1200] + " … (comando encurtado para exibição)"
        flash(sql, "sql")


def executar(sql, params=None):
    """Atalho para um único comando de escrita."""
    with transacao() as t:
        return t.executar(sql, params)


# -------------------------------------------------------------
# Mensagens de erro do PostgreSQL em português
# -------------------------------------------------------------
TABELAS_ASSOCIATIVAS = {"atua_pkey", "produz_pkey", "pertence_pkey", "faz_parte_pkey"}


def mensagem_erro(e):
    diag = getattr(e, "diag", None)
    detalhe = (diag.message_detail or "") if diag else ""
    restricao = (diag.constraint_name or "") if diag else ""

    if isinstance(e, psycopg2.errors.UniqueViolation):
        if restricao in TABELAS_ASSOCIATIVAS:
            return "Esse vínculo já existe."
        if restricao == "filme_pkey":
            return "Já existe um filme com esse ID."
        if restricao == "genero_nome_genero_key":
            return "Já existe um gênero com esse nome."
        if restricao == "ator_id_pessoa_key":
            return "Essa pessoa já é ator/atriz."
        if restricao == "avaliacao_id_filme_key":
            return "Esse filme já tem avaliação (a relação é 1:1)."
        if restricao.endswith("_pkey"):
            return ("O PostgreSQL tentou reutilizar um ID que já existe. A sequência do SERIAL "
                    "está desatualizada: rode o arquivo sql/03_sincronizar_sequencias.sql "
                    "no pgAdmin e tente de novo.")
        return f"Valor repetido não permitido. {detalhe}"
    if isinstance(e, psycopg2.errors.ForeignKeyViolation):
        return f"O registro relacionado não existe. {detalhe}"
    if isinstance(e, psycopg2.errors.NotNullViolation):
        coluna = diag.column_name if diag else "?"
        return f"O campo {coluna} é obrigatório."
    if isinstance(e, psycopg2.errors.StringDataRightTruncation):
        return "Um dos textos é maior do que o tamanho máximo da coluna."
    if isinstance(e, psycopg2.errors.NumericValueOutOfRange):
        return "Um dos números está fora do intervalo que a coluna aceita."
    if isinstance(e, psycopg2.errors.InvalidDatetimeFormat):
        return "Data inválida."
    texto = (getattr(e, "pgerror", None) or str(e)).strip()
    return f"Erro do PostgreSQL: {texto}"


# -------------------------------------------------------------
# Utilidades para as listagens
# -------------------------------------------------------------
def like(texto, inicio=False):
    """
    Monta o padrão do ILIKE escapando % e _ digitados pelo usuário.
    like('nolan') -> '%nolan%'      like('nolan', inicio=True) -> 'nolan%'
    """
    texto = texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"{texto}%" if inicio else f"%{texto}%"


def paginar(total, pagina, por_pagina=ITENS_POR_PAGINA):
    paginas = max(1, math.ceil((total or 0) / por_pagina))
    pagina = min(max(1, pagina), paginas)
    return {
        "pagina": pagina,
        "paginas": paginas,
        "total": total or 0,
        "por_pagina": por_pagina,
        "offset": (pagina - 1) * por_pagina,
    }
