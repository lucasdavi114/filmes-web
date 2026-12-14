"""
Estúdios: CRUD da tabela Estudio e da associativa Produz (filmes do estúdio).
"""
import psycopg2
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from db import consultar, consultar_um, executar, like, mensagem_erro, paginar, transacao, valor
from formatos import Formulario, efeito

bp = Blueprint("estudios", __name__, url_prefix="/estudios")

ORDENS = {
    "filmes": ("Mais filmes", "qtd_filmes DESC, e.nome_estudio"),
    "nome": ("Nome (A–Z)", "e.nome_estudio, e.id_estudio"),
    "id": ("ID", "e.id_estudio"),
}


def buscar_estudio(id_estudio):
    estudio = consultar_um("SELECT * FROM Estudio WHERE id_estudio = %s", (id_estudio,))
    if not estudio:
        abort(404)
    return estudio


def _voltar(id_estudio, ancora=""):
    return redirect(url_for("estudios.detalhe", id_estudio=id_estudio) + (f"#{ancora}" if ancora else ""))


def _ler_form(dados):
    f = Formulario(dados)
    f.texto("nome_estudio", obrigatorio=True, maximo=255)
    f.texto("pais_origem", maximo=100)
    return f


@bp.route("/")
def lista():
    q = request.args.get("q", "").strip()
    ordem = request.args.get("ordem", "filmes")
    if ordem not in ORDENS:
        ordem = "filmes"
    filtros, params = [], []
    if q:
        filtros.append("e.nome_estudio ILIKE %s")
        params.append(like(q))
    where = ("WHERE " + " AND ".join(filtros)) if filtros else ""

    total = valor(f"SELECT COUNT(*) FROM Estudio e {where}", params)
    pag = paginar(total, request.args.get("pagina", 1, type=int))
    estudios = consultar(
        f"""
        SELECT e.id_estudio, e.nome_estudio, e.pais_origem,
               COALESCE(c.qtd, 0) AS qtd_filmes
        FROM Estudio e
        LEFT JOIN (SELECT id_estudio, COUNT(*) AS qtd
                     FROM Produz
                    GROUP BY id_estudio) c ON c.id_estudio = e.id_estudio
        {where}
        ORDER BY {ORDENS[ordem][1]}
        LIMIT %s OFFSET %s
        """,
        params + [pag["por_pagina"], pag["offset"]],
    )
    return render_template("estudios/lista.html", estudios=estudios, pag=pag, ordens=ORDENS, ordem=ordem)


@bp.route("/novo", methods=["GET", "POST"])
def novo():
    # Se veio da página de um filme, o estúdio já é vinculado a ele
    id_filme = request.values.get("filme") or None
    filme = None
    if id_filme:
        filme = consultar_um("SELECT id_filme, titulo_filme FROM Filme WHERE id_filme = %s", (id_filme,))

    if request.method == "POST":
        f = _ler_form(request.form)
        if f.ok:
            try:
                with transacao() as t:
                    novo_estudio = t.executar(
                        "INSERT INTO Estudio (nome_estudio, pais_origem) VALUES (%s, %s) RETURNING id_estudio",
                        (f.valores["nome_estudio"], f.valores["pais_origem"]),
                    )
                    if filme:
                        t.executar(
                            "INSERT INTO Produz (id_filme, id_estudio) VALUES (%s, %s)",
                            (filme["id_filme"], novo_estudio["id_estudio"]),
                        )
                if filme:
                    flash("Estúdio cadastrado e vinculado ao filme.", "ok")
                    return redirect(url_for("filmes.detalhe", id_filme=filme["id_filme"]) + "#estudios")
                flash("Estúdio cadastrado.", "ok")
                return _voltar(novo_estudio["id_estudio"])
            except psycopg2.Error as e:
                flash(mensagem_erro(e), "erro")
        return render_template("estudios/form.html", estudio=f.valores, erros=f.erros, novo=True, filme=filme), 400

    sugestao = {"nome_estudio": request.args.get("nome", "")}
    return render_template("estudios/form.html", estudio=sugestao, erros={}, novo=True, filme=filme)


@bp.route("/<int:id_estudio>/editar", methods=["GET", "POST"])
def editar(id_estudio):
    estudio = buscar_estudio(id_estudio)
    if request.method == "POST":
        f = _ler_form(request.form)
        if f.ok:
            try:
                executar(
                    "UPDATE Estudio SET nome_estudio = %s, pais_origem = %s WHERE id_estudio = %s",
                    (f.valores["nome_estudio"], f.valores["pais_origem"], id_estudio),
                )
                flash("Alterações salvas.", "ok")
                return _voltar(id_estudio)
            except psycopg2.Error as e:
                flash(mensagem_erro(e), "erro")
        valores = dict(f.valores, id_estudio=id_estudio)
        return render_template("estudios/form.html", estudio=valores, erros=f.erros, novo=False), 400
    return render_template("estudios/form.html", estudio=estudio, erros={}, novo=False)


@bp.route("/<int:id_estudio>")
def detalhe(id_estudio):
    estudio = buscar_estudio(id_estudio)
    resumo = consultar_um(
        """
        SELECT COUNT(*) AS qtd_filmes,
               MIN(f.ano_lancamento) AS primeiro_ano,
               MAX(f.ano_lancamento) AS ultimo_ano,
               ROUND(AVG(a.nota), 2) AS media_nota
        FROM Produz pr
        JOIN Filme f ON f.id_filme = pr.id_filme
        LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme
        WHERE pr.id_estudio = %s
        """,
        (id_estudio,),
    )
    filmes = consultar(
        """
        SELECT f.id_filme, f.titulo_filme, f.ano_lancamento, a.nota
        FROM Produz pr
        JOIN Filme f ON f.id_filme = pr.id_filme
        LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme
        WHERE pr.id_estudio = %s
        ORDER BY f.ano_lancamento DESC NULLS LAST, f.titulo_filme
        LIMIT 30
        """,
        (id_estudio,),
    )
    return render_template("estudios/detalhe.html", estudio=estudio, resumo=resumo, filmes=filmes)


@bp.route("/<int:id_estudio>/excluir", methods=["GET", "POST"])
def excluir(id_estudio):
    estudio = buscar_estudio(id_estudio)
    if request.method == "POST":
        try:
            executar("DELETE FROM Estudio WHERE id_estudio = %s", (id_estudio,))
            flash(f"Estúdio “{estudio['nome_estudio']}” excluído.", "ok")
            return redirect(url_for(".lista"))
        except psycopg2.Error as e:
            flash(mensagem_erro(e), "erro")
            return _voltar(id_estudio)
    qtd = valor("SELECT COUNT(*) FROM Produz WHERE id_estudio = %s", (id_estudio,))
    efeitos = [efeito("Produz", qtd, "{n} vínculo com filme é apagado.", "{n} vínculos com filmes são apagados.",
                      "ON DELETE CASCADE")]
    return render_template(
        "excluir.html",
        tipo="estúdio", nome=estudio["nome_estudio"], tabela="Estudio",
        sql=f"DELETE FROM Estudio WHERE id_estudio = {id_estudio};",
        efeitos=efeitos,
        observacao="Os filmes continuam cadastrados; só deixam de estar ligados a este estúdio.",
        cancelar=url_for(".detalhe", id_estudio=id_estudio),
    )


@bp.route("/<int:id_estudio>/filmes", methods=["POST"])
def adicionar_filme(id_estudio):
    id_filme = (request.form.get("id_filme") or "").strip()
    if not id_filme:
        flash("Escolha um filme na lista de sugestões.", "erro")
        return _voltar(id_estudio, "filmes")
    try:
        executar("INSERT INTO Produz (id_filme, id_estudio) VALUES (%s, %s)", (id_filme, id_estudio))
        flash("Filme vinculado ao estúdio.", "ok")
    except psycopg2.Error as e:
        flash(mensagem_erro(e), "erro")
    return _voltar(id_estudio, "filmes")


@bp.route("/<int:id_estudio>/filmes/<id_filme>/remover", methods=["POST"])
def remover_filme(id_estudio, id_filme):
    executar("DELETE FROM Produz WHERE id_filme = %s AND id_estudio = %s", (id_filme, id_estudio))
    flash("Filme desvinculado do estúdio.", "ok")
    return _voltar(id_estudio, "filmes")
