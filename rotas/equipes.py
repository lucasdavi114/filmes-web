"""
Equipes de produção: CRUD da tabela Equipe_Producao e da associativa
Faz_Parte (quais registros de Pessoa_Producao formam cada equipe).
"""
import psycopg2
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from db import consultar, consultar_um, executar, like, mensagem_erro, paginar, transacao, valor
from formatos import Formulario, efeito

bp = Blueprint("equipes", __name__, url_prefix="/equipes")

ORDEM_CARGOS = "CASE pp.cargo WHEN 'Director' THEN 0 WHEN 'Writer' THEN 1 ELSE 2 END"


# -------------------------------------------------------------
# Funções usadas também pela página do filme e da pessoa
# -------------------------------------------------------------
def membros_da_equipe(id_producao):
    return consultar(
        f"""
        SELECT pp.id_pessoa_producao, pp.cargo, p.id_pessoa, p.nome
        FROM Faz_Parte fp
        JOIN Pessoa_Producao pp ON pp.id_pessoa_producao = fp.id_pessoa_producao
        JOIN Pessoa p ON p.id_pessoa = pp.id_pessoa
        WHERE fp.id_producao = %s
        ORDER BY {ORDEM_CARGOS}, p.nome
        """,
        (id_producao,),
    )


def agrupar_por_cargo(membros):
    """[{cargo: 'Director', ...}, ...] -> {'Director': [...], 'Writer': [...]}"""
    grupos = {}
    for m in membros:
        grupos.setdefault(m["cargo"], []).append(m)
    return grupos


def ler_cargo(dados):
    """Lê o cargo do formulário: 'Director', 'Writer' ou um texto digitado em 'Outro'."""
    cargo = (dados.get("cargo") or "").strip()
    if cargo == "outro":
        cargo = (dados.get("cargo_outro") or "").strip()
    if not cargo:
        return None, "Informe o cargo."
    if len(cargo) > 100:
        return None, "O cargo pode ter no máximo 100 caracteres."
    return cargo, None


def buscar_equipe(id_producao):
    equipe = consultar_um("SELECT * FROM Equipe_Producao WHERE id_producao = %s", (id_producao,))
    if not equipe:
        abort(404)
    return equipe


def _voltar(id_producao, ancora=""):
    return redirect(url_for("equipes.detalhe", id_producao=id_producao) + (f"#{ancora}" if ancora else ""))


# =============================================================
# Listagem
# =============================================================
@bp.route("/")
def lista():
    q = request.args.get("q", "").strip()
    ordem = "ep.nome_equipe" if request.args.get("ordem") == "nome" else "ep.id_producao"
    filtros, params = [], []
    if q:
        filtros.append("ep.nome_equipe ILIKE %s")
        params.append(like(q))
    where = ("WHERE " + " AND ".join(filtros)) if filtros else ""

    total = valor(f"SELECT COUNT(*) FROM Equipe_Producao ep {where}", params)
    pag = paginar(total, request.args.get("pagina", 1, type=int))
    equipes = consultar(
        f"""
        SELECT ep.id_producao, ep.nome_equipe
        FROM Equipe_Producao ep
        {where}
        ORDER BY {ordem}
        LIMIT %s OFFSET %s
        """,
        params + [pag["por_pagina"], pag["offset"]],
    )
    # Número de membros e de filmes só das equipes desta página
    if equipes:
        ids = [e["id_producao"] for e in equipes]
        membros = consultar(
            "SELECT id_producao, COUNT(*) AS qtd FROM Faz_Parte WHERE id_producao = ANY(%s) GROUP BY id_producao",
            (ids,),
        )
        filmes = consultar(
            "SELECT id_producao, COUNT(*) AS qtd FROM Filme WHERE id_producao = ANY(%s) GROUP BY id_producao",
            (ids,),
        )
        membros_por_equipe = {l["id_producao"]: l["qtd"] for l in membros}
        filmes_por_equipe = {l["id_producao"]: l["qtd"] for l in filmes}
        for e in equipes:
            e["qtd_membros"] = membros_por_equipe.get(e["id_producao"], 0)
            e["qtd_filmes"] = filmes_por_equipe.get(e["id_producao"], 0)
    return render_template("equipes/lista.html", equipes=equipes, pag=pag)


# =============================================================
# Cadastro e edição
# =============================================================
@bp.route("/novo", methods=["GET", "POST"])
def novo():
    id_filme = request.values.get("filme") or None
    filme = None
    if id_filme:
        filme = consultar_um("SELECT id_filme, titulo_filme FROM Filme WHERE id_filme = %s", (id_filme,))

    if request.method == "POST":
        f = Formulario(request.form)
        f.texto("nome_equipe", obrigatorio=True, maximo=255)
        if f.ok:
            try:
                with transacao() as t:
                    nova = t.executar(
                        "INSERT INTO Equipe_Producao (nome_equipe) VALUES (%s) RETURNING id_producao",
                        (f.valores["nome_equipe"],),
                    )
                    if filme:
                        t.executar(
                            "UPDATE Filme SET id_producao = %s WHERE id_filme = %s",
                            (nova["id_producao"], filme["id_filme"]),
                        )
                flash("Equipe cadastrada. Agora adicione os membros.", "ok")
                return _voltar(nova["id_producao"], "membros")
            except psycopg2.Error as e:
                flash(mensagem_erro(e), "erro")
        return render_template("equipes/form.html", equipe=f.valores, erros=f.erros, novo=True, filme=filme), 400

    sugestao = {"nome_equipe": f"Equipe de {filme['titulo_filme']}"} if filme else {}
    return render_template("equipes/form.html", equipe=sugestao, erros={}, novo=True, filme=filme)


@bp.route("/<int:id_producao>/editar", methods=["GET", "POST"])
def editar(id_producao):
    equipe = buscar_equipe(id_producao)
    if request.method == "POST":
        f = Formulario(request.form)
        f.texto("nome_equipe", obrigatorio=True, maximo=255)
        if f.ok:
            try:
                executar(
                    "UPDATE Equipe_Producao SET nome_equipe = %s WHERE id_producao = %s",
                    (f.valores["nome_equipe"], id_producao),
                )
                flash("Alterações salvas.", "ok")
                return _voltar(id_producao)
            except psycopg2.Error as e:
                flash(mensagem_erro(e), "erro")
        valores = dict(f.valores, id_producao=id_producao)
        return render_template("equipes/form.html", equipe=valores, erros=f.erros, novo=False), 400
    return render_template("equipes/form.html", equipe=equipe, erros={}, novo=False)


# =============================================================
# Página da equipe
# =============================================================
@bp.route("/<int:id_producao>")
def detalhe(id_producao):
    equipe = buscar_equipe(id_producao)
    membros = membros_da_equipe(id_producao)
    filmes = consultar(
        """
        SELECT f.id_filme, f.titulo_filme, f.ano_lancamento, a.nota
        FROM Filme f
        LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme
        WHERE f.id_producao = %s
        ORDER BY f.ano_lancamento DESC NULLS LAST, f.titulo_filme
        """,
        (id_producao,),
    )
    return render_template(
        "equipes/detalhe.html",
        equipe=equipe, membros=membros, creditos=agrupar_por_cargo(membros), filmes=filmes,
    )


@bp.route("/<int:id_producao>/excluir", methods=["GET", "POST"])
def excluir(id_producao):
    equipe = buscar_equipe(id_producao)
    if request.method == "POST":
        try:
            executar("DELETE FROM Equipe_Producao WHERE id_producao = %s", (id_producao,))
            flash(f"Equipe “{equipe['nome_equipe']}” excluída.", "ok")
            return redirect(url_for(".lista"))
        except psycopg2.Error as e:
            flash(mensagem_erro(e), "erro")
            return _voltar(id_producao)
    d = consultar_um(
        """
        SELECT (SELECT COUNT(*) FROM Faz_Parte WHERE id_producao = %(id)s) AS faz_parte,
               (SELECT COUNT(*) FROM Filme     WHERE id_producao = %(id)s) AS filmes
        """,
        {"id": id_producao},
    )
    efeitos = [
        efeito("Faz_Parte", d["faz_parte"], "{n} vínculo de membro é apagado.", "{n} vínculos de membros são apagados.",
               "ON DELETE CASCADE"),
        efeito("Filme", d["filmes"], "{n} filme fica sem equipe (id_producao vira NULL).",
               "{n} filmes ficam sem equipe (id_producao vira NULL).", "ON DELETE SET NULL"),
    ]
    return render_template(
        "excluir.html",
        tipo="equipe", nome=equipe["nome_equipe"], tabela="Equipe_Producao",
        sql=f"DELETE FROM Equipe_Producao WHERE id_producao = {id_producao};",
        efeitos=efeitos,
        observacao="Os filmes e as pessoas continuam cadastrados.",
        cancelar=url_for(".detalhe", id_producao=id_producao),
    )


# =============================================================
# Faz_Parte (membros da equipe)
# =============================================================
@bp.route("/<int:id_producao>/membros", methods=["POST"])
def adicionar_membro(id_producao):
    buscar_equipe(id_producao)
    id_pessoa = request.form.get("id_pessoa", type=int)
    cargo, erro = ler_cargo(request.form)
    if not id_pessoa:
        erro = "Escolha uma pessoa na lista de sugestões."
    if erro:
        flash(erro, "erro")
        return _voltar(id_producao, "membros")
    try:
        with transacao() as t:
            # Procura o registro Pessoa_Producao (pessoa + cargo); se não existir, cria
            pp = consultar_um(
                "SELECT id_pessoa_producao FROM Pessoa_Producao WHERE id_pessoa = %s AND cargo = %s",
                (id_pessoa, cargo),
            )
            if not pp:
                pp = t.executar(
                    "INSERT INTO Pessoa_Producao (id_pessoa, cargo) VALUES (%s, %s) RETURNING id_pessoa_producao",
                    (id_pessoa, cargo),
                )
            t.executar(
                "INSERT INTO Faz_Parte (id_pessoa_producao, id_producao) VALUES (%s, %s)",
                (pp["id_pessoa_producao"], id_producao),
            )
        flash("Membro adicionado à equipe.", "ok")
    except psycopg2.Error as e:
        flash(mensagem_erro(e), "erro")
    return _voltar(id_producao, "membros")


@bp.route("/<int:id_producao>/membros/<int:id_pessoa_producao>/remover", methods=["POST"])
def remover_membro(id_producao, id_pessoa_producao):
    executar(
        "DELETE FROM Faz_Parte WHERE id_pessoa_producao = %s AND id_producao = %s",
        (id_pessoa_producao, id_producao),
    )
    flash("Membro removido da equipe.", "ok")
    return _voltar(id_producao, "membros")
