"""
Avaliações: listagem da tabela Avaliacao.
Como a relação com Filme é 1:1, cadastrar, editar e excluir
uma avaliação é feito na página do próprio filme.
"""
from decimal import Decimal, InvalidOperation

from flask import Blueprint, render_template, request

from db import consultar, like, paginar, valor

bp = Blueprint("avaliacoes", __name__, url_prefix="/avaliacoes")

ORDENS = {
    "maior": ("Maior nota", "a.nota DESC NULLS LAST, f.titulo_filme"),
    "menor": ("Menor nota", "a.nota ASC NULLS LAST, f.titulo_filme"),
    "id": ("ID da avaliação", "a.id_avaliacao"),
    "data": ("Data mais recente", "a.data_avaliacao DESC NULLS LAST, a.id_avaliacao"),
}


def _decimal(texto):
    try:
        return Decimal(texto.replace(",", ".")) if texto else None
    except InvalidOperation:
        return None


@bp.route("/")
def lista():
    q = request.args.get("q", "").strip()
    nota_min = _decimal(request.args.get("nota_min", "").strip())
    nota_max = _decimal(request.args.get("nota_max", "").strip())
    ordem = request.args.get("ordem", "maior")
    if ordem not in ORDENS:
        ordem = "maior"

    filtros, params = [], []
    if q:
        filtros.append("f.titulo_filme ILIKE %s")
        params.append(like(q))
    if nota_min is not None:
        filtros.append("a.nota >= %s")
        params.append(nota_min)
    if nota_max is not None:
        filtros.append("a.nota <= %s")
        params.append(nota_max)
    where = ("WHERE " + " AND ".join(filtros)) if filtros else ""

    total = valor(f"SELECT COUNT(*) FROM Avaliacao a JOIN Filme f ON f.id_filme = a.id_filme {where}", params)
    pag = paginar(total, request.args.get("pagina", 1, type=int))
    avaliacoes = consultar(
        f"""
        SELECT a.id_avaliacao, a.nota, a.comentario, a.data_avaliacao,
               f.id_filme, f.titulo_filme, f.ano_lancamento
        FROM Avaliacao a
        JOIN Filme f ON f.id_filme = a.id_filme
        {where}
        ORDER BY {ORDENS[ordem][1]}
        LIMIT %s OFFSET %s
        """,
        params + [pag["por_pagina"], pag["offset"]],
    )
    # Distribuição das notas (faixas inteiras) para o resumo no topo
    faixas = consultar(
        """
        SELECT FLOOR(nota)::int AS faixa, COUNT(*) AS qtd
        FROM Avaliacao
        WHERE nota IS NOT NULL
        GROUP BY 1
        ORDER BY 1
        """
    )
    sem_avaliacao = valor(
        "SELECT COUNT(*) FROM Filme f WHERE NOT EXISTS (SELECT 1 FROM Avaliacao a WHERE a.id_filme = f.id_filme)"
    )
    return render_template(
        "avaliacoes/lista.html",
        avaliacoes=avaliacoes, pag=pag, ordens=ORDENS, ordem=ordem, faixas=faixas, sem_avaliacao=sem_avaliacao,
    )
