"""
Gêneros: CRUD da tabela Genero e da associativa Pertence (filmes do gênero).
"""
import psycopg2
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from db import consultar, consultar_um, executar, like, mensagem_erro, paginar, transacao, valor
from formatos import Formulario, efeito

bp = Blueprint("generos", __name__, url_prefix="/generos")

ORDENS = {
    "filmes": ("Mais filmes", "qtd_filmes DESC, g.nome_genero"),
    "nota": ("Maior nota média", "media_nota DESC NULLS LAST, g.nome_genero"),
    "nome": ("Nome (A–Z)", "g.nome_genero"),
}


def buscar_genero(id_genero):
    genero = consultar_um("SELECT * FROM Genero WHERE id_genero = %s", (id_genero,))
    if not genero:
        abort(404)
    return genero


def _voltar(id_genero, ancora=""):
    return redirect(url_for("generos.detalhe", id_genero=id_genero) + (f"#{ancora}" if ancora else ""))


def _ler_form(dados):
    f = Formulario(dados)
    f.texto("nome_genero", obrigatorio=True, maximo=100)
    f.texto("descricao")
    return f


@bp.route("/")
def lista():
    q = request.args.get("q", "").strip()
    ordem = request.args.get("ordem", "filmes")
    if ordem not in ORDENS:
        ordem = "filmes"
    filtros, params = [], []
    if q:
        filtros.append("g.nome_genero ILIKE %s")
        params.append(like(q))
    where = ("WHERE " + " AND ".join(filtros)) if filtros else ""

    total = valor(f"SELECT COUNT(*) FROM Genero g {where}", params)
    pag = paginar(total, request.args.get("pagina", 1, type=int), por_pagina=50)
    generos = consultar(
        f"""
        SELECT g.id_genero, g.nome_genero, g.descricao,
               COUNT(pe.id_filme) AS qtd_filmes,
               ROUND(AVG(a.nota), 2) AS media_nota
        FROM Genero g
        LEFT JOIN Pertence pe ON pe.id_genero = g.id_genero
        LEFT JOIN Avaliacao a ON a.id_filme = pe.id_filme
        {where}
        GROUP BY g.id_genero, g.nome_genero, g.descricao
        ORDER BY {ORDENS[ordem][1]}
        LIMIT %s OFFSET %s
        """,
        params + [pag["por_pagina"], pag["offset"]],
    )
    return render_template("generos/lista.html", generos=generos, pag=pag, ordens=ORDENS, ordem=ordem)


@bp.route("/novo", methods=["GET", "POST"])
def novo():
    id_filme = request.values.get("filme") or None
    filme = None
    if id_filme:
        filme = consultar_um("SELECT id_filme, titulo_filme FROM Filme WHERE id_filme = %s", (id_filme,))

    if request.method == "POST":
        f = _ler_form(request.form)
        if f.ok:
            try:
                with transacao() as t:
                    novo_genero = t.executar(
                        "INSERT INTO Genero (nome_genero, descricao) VALUES (%s, %s) RETURNING id_genero",
                        (f.valores["nome_genero"], f.valores["descricao"]),
                    )
                    if filme:
                        t.executar(
                            "INSERT INTO Pertence (id_filme, id_genero) VALUES (%s, %s)",
                            (filme["id_filme"], novo_genero["id_genero"]),
                        )
                if filme:
                    flash("Gênero cadastrado e adicionado ao filme.", "ok")
                    return redirect(url_for("filmes.detalhe", id_filme=filme["id_filme"]) + "#generos")
                flash("Gênero cadastrado.", "ok")
                return _voltar(novo_genero["id_genero"])
            except psycopg2.Error as e:
                flash(mensagem_erro(e), "erro")
        return render_template("generos/form.html", genero=f.valores, erros=f.erros, novo=True, filme=filme), 400
    return render_template("generos/form.html", genero={}, erros={}, novo=True, filme=filme)


@bp.route("/<int:id_genero>/editar", methods=["GET", "POST"])
def editar(id_genero):
    genero = buscar_genero(id_genero)
    if request.method == "POST":
        f = _ler_form(request.form)
        if f.ok:
            try:
                executar(
                    "UPDATE Genero SET nome_genero = %s, descricao = %s WHERE id_genero = %s",
                    (f.valores["nome_genero"], f.valores["descricao"], id_genero),
                )
                flash("Alterações salvas.", "ok")
                return _voltar(id_genero)
            except psycopg2.Error as e:
                flash(mensagem_erro(e), "erro")
        valores = dict(f.valores, id_genero=id_genero)
        return render_template("generos/form.html", genero=valores, erros=f.erros, novo=False), 400
    return render_template("generos/form.html", genero=genero, erros={}, novo=False)


@bp.route("/<int:id_genero>")
def detalhe(id_genero):
    genero = buscar_genero(id_genero)
    resumo = consultar_um(
        """
        SELECT COUNT(*) AS qtd_filmes,
               MIN(f.ano_lancamento) AS primeiro_ano,
               MAX(f.ano_lancamento) AS ultimo_ano,
               ROUND(AVG(a.nota), 2) AS media_nota
        FROM Pertence pe
        JOIN Filme f ON f.id_filme = pe.id_filme
        LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme
        WHERE pe.id_genero = %s
        """,
        (id_genero,),
    )
    filmes = consultar(
        """
        SELECT f.id_filme, f.titulo_filme, f.ano_lancamento, a.nota
        FROM Pertence pe
        JOIN Filme f ON f.id_filme = pe.id_filme
        LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme
        WHERE pe.id_genero = %s
        ORDER BY a.nota DESC NULLS LAST, f.titulo_filme
        LIMIT 30
        """,
        (id_genero,),
    )
    return render_template("generos/detalhe.html", genero=genero, resumo=resumo, filmes=filmes)


@bp.route("/<int:id_genero>/excluir", methods=["GET", "POST"])
def excluir(id_genero):
    genero = buscar_genero(id_genero)
    if request.method == "POST":
        try:
            executar("DELETE FROM Genero WHERE id_genero = %s", (id_genero,))
            flash(f"Gênero “{genero['nome_genero']}” excluído.", "ok")
            return redirect(url_for(".lista"))
        except psycopg2.Error as e:
            flash(mensagem_erro(e), "erro")
            return _voltar(id_genero)
    qtd = valor("SELECT COUNT(*) FROM Pertence WHERE id_genero = %s", (id_genero,))
    efeitos = [efeito("Pertence", qtd, "{n} vínculo com filme é apagado.", "{n} vínculos com filmes são apagados.",
                      "ON DELETE CASCADE")]
    return render_template(
        "excluir.html",
        tipo="gênero", nome=genero["nome_genero"], tabela="Genero",
        sql=f"DELETE FROM Genero WHERE id_genero = {id_genero};",
        efeitos=efeitos,
        observacao="Os filmes continuam cadastrados; só perdem este gênero.",
        cancelar=url_for(".detalhe", id_genero=id_genero),
    )


@bp.route("/<int:id_genero>/filmes", methods=["POST"])
def adicionar_filme(id_genero):
    id_filme = (request.form.get("id_filme") or "").strip()
    if not id_filme:
        flash("Escolha um filme na lista de sugestões.", "erro")
        return _voltar(id_genero, "filmes")
    try:
        executar("INSERT INTO Pertence (id_filme, id_genero) VALUES (%s, %s)", (id_filme, id_genero))
        flash("Filme adicionado ao gênero.", "ok")
    except psycopg2.Error as e:
        flash(mensagem_erro(e), "erro")
    return _voltar(id_genero, "filmes")


@bp.route("/<int:id_genero>/filmes/<id_filme>/remover", methods=["POST"])
def remover_filme(id_genero, id_filme):
    executar("DELETE FROM Pertence WHERE id_filme = %s AND id_genero = %s", (id_filme, id_genero))
    flash("Filme removido do gênero.", "ok")
    return _voltar(id_genero, "filmes")
