"""
Rotas JSON usadas pelos campos de busca com sugestões (autocomplete).
Cada uma devolve no máximo 12 itens: [{"id": ..., "texto": ..., "extra": ...}]
"""
from flask import Blueprint, jsonify, request

from db import consultar, like

bp = Blueprint("api", __name__, url_prefix="/api")

LIMITE = 12


def _termo():
    return request.args.get("q", "").strip()


@bp.route("/filmes")
def filmes():
    q = _termo()
    if len(q) < 2:
        return jsonify([])
    linhas = consultar(
        """
        SELECT f.id_filme, f.titulo_filme, f.ano_lancamento
        FROM Filme f
        WHERE f.titulo_filme ILIKE %s OR f.id_filme = %s
        ORDER BY (f.titulo_filme ILIKE %s) DESC, f.titulo_filme, f.ano_lancamento
        LIMIT %s
        """,
        (like(q), q, like(q, inicio=True), LIMITE),
    )
    return jsonify([
        {"id": l["id_filme"], "texto": l["titulo_filme"], "extra": str(l["ano_lancamento"] or "sem ano"),
         "codigo": l["id_filme"]}
        for l in linhas
    ])


@bp.route("/pessoas")
def pessoas():
    q = _termo()
    if len(q) < 2:
        return jsonify([])
    id_exato = int(q) if q.isdigit() else None
    linhas = consultar(
        """
        SELECT p.id_pessoa, p.nome, (a.id_ator IS NOT NULL) AS eh_ator
        FROM Pessoa p
        LEFT JOIN Ator a ON a.id_pessoa = p.id_pessoa
        WHERE p.nome ILIKE %s OR p.id_pessoa = %s
        ORDER BY (p.nome ILIKE %s) DESC, p.nome
        LIMIT %s
        """,
        (like(q), id_exato, like(q, inicio=True), LIMITE),
    )
    cargos = {}
    if linhas:
        for l in consultar(
            "SELECT id_pessoa, string_agg(cargo, ',' ORDER BY cargo) AS cargos FROM Pessoa_Producao "
            "WHERE id_pessoa = ANY(%s) GROUP BY id_pessoa",
            ([l["id_pessoa"] for l in linhas],),
        ):
            cargos[l["id_pessoa"]] = l["cargos"]
    nomes_cargo = {"Director": "direção", "Writer": "roteiro"}
    resultado = []
    for l in linhas:
        papeis = ["atua"] if l["eh_ator"] else []
        papeis += [nomes_cargo.get(c, c) for c in (cargos.get(l["id_pessoa"]) or "").split(",") if c]
        resultado.append({"id": l["id_pessoa"], "texto": l["nome"], "extra": ", ".join(papeis),
                          "codigo": f"#{l['id_pessoa']}"})
    return jsonify(resultado)


@bp.route("/estudios")
def estudios():
    q = _termo()
    if len(q) < 2:
        return jsonify([])
    linhas = consultar(
        """
        SELECT id_estudio, nome_estudio, pais_origem
        FROM Estudio
        WHERE nome_estudio ILIKE %s
        ORDER BY (nome_estudio ILIKE %s) DESC, nome_estudio
        LIMIT %s
        """,
        (like(q), like(q, inicio=True), LIMITE),
    )
    return jsonify([
        {"id": l["id_estudio"], "texto": l["nome_estudio"], "extra": l["pais_origem"] or "",
         "codigo": f"#{l['id_estudio']}"}
        for l in linhas
    ])


@bp.route("/equipes")
def equipes():
    q = _termo()
    if not q:
        return jsonify([])
    id_exato = int(q.lstrip("#")) if q.lstrip("#").isdigit() else None
    linhas = consultar(
        """
        SELECT id_producao, nome_equipe
        FROM Equipe_Producao
        WHERE nome_equipe ILIKE %s OR id_producao = %s
        ORDER BY (id_producao = %s) DESC, id_producao
        LIMIT %s
        """,
        (like(q), id_exato, id_exato, LIMITE),
    )
    return jsonify([
        {"id": l["id_producao"], "texto": l["nome_equipe"], "extra": "", "codigo": f"#{l['id_producao']}"}
        for l in linhas
    ])
