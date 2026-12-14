"""
Pessoas: CRUD da tabela Pessoa e das especializações
Ator (com as participações em Atua) e Pessoa_Producao (cargos).
"""
import psycopg2
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from db import consultar, consultar_um, executar, like, mensagem_erro, paginar, transacao, valor
from formatos import Formulario, efeito
from rotas.equipes import ORDEM_CARGOS, ler_cargo

bp = Blueprint("pessoas", __name__, url_prefix="/pessoas")

TIPOS = {
    "todos": "Todas",
    "ator": "Atores",
    "diretor": "Diretores",
    "roteirista": "Roteiristas",
    "sem": "Sem especialização",
}


def buscar_pessoa(id_pessoa):
    pessoa = consultar_um(
        """
        SELECT p.id_pessoa, p.nome, p.nacionalidade, a.id_ator, a.biografia
        FROM Pessoa p
        LEFT JOIN Ator a ON a.id_pessoa = p.id_pessoa
        WHERE p.id_pessoa = %s
        """,
        (id_pessoa,),
    )
    if not pessoa:
        abort(404)
    return pessoa


def _voltar(id_pessoa, ancora=""):
    return redirect(url_for("pessoas.detalhe", id_pessoa=id_pessoa) + (f"#{ancora}" if ancora else ""))


# =============================================================
# Listagem
# =============================================================
@bp.route("/")
def lista():
    q = request.args.get("q", "").strip()
    tipo = request.args.get("tipo", "todos")
    if tipo not in TIPOS:
        tipo = "todos"

    filtros, params = [], []
    if q:
        filtros.append("p.nome ILIKE %s")
        params.append(like(q))
    if tipo == "ator":
        filtros.append("a.id_ator IS NOT NULL")
    elif tipo in ("diretor", "roteirista"):
        filtros.append(
            "EXISTS (SELECT 1 FROM Pessoa_Producao pp WHERE pp.id_pessoa = p.id_pessoa AND pp.cargo = %s)"
        )
        params.append("Director" if tipo == "diretor" else "Writer")
    elif tipo == "sem":
        filtros.append(
            "a.id_ator IS NULL AND NOT EXISTS (SELECT 1 FROM Pessoa_Producao pp WHERE pp.id_pessoa = p.id_pessoa)"
        )
    where = ("WHERE " + " AND ".join(filtros)) if filtros else ""

    total = valor(f"SELECT COUNT(*) FROM Pessoa p LEFT JOIN Ator a ON a.id_pessoa = p.id_pessoa {where}", params)
    pag = paginar(total, request.args.get("pagina", 1, type=int))
    pessoas = consultar(
        f"""
        SELECT p.id_pessoa, p.nome, p.nacionalidade, a.id_ator
        FROM Pessoa p
        LEFT JOIN Ator a ON a.id_pessoa = p.id_pessoa
        {where}
        ORDER BY p.nome, p.id_pessoa
        LIMIT %s OFFSET %s
        """,
        params + [pag["por_pagina"], pag["offset"]],
    )
    # Cargos e número de filmes só das pessoas desta página
    if pessoas:
        ids = [p["id_pessoa"] for p in pessoas]
        cargos = consultar(
            """
            SELECT id_pessoa, string_agg(cargo, ',' ORDER BY cargo) AS cargos
            FROM Pessoa_Producao
            WHERE id_pessoa = ANY(%s)
            GROUP BY id_pessoa
            """,
            (ids,),
        )
        atuacoes = consultar(
            """
            SELECT a.id_pessoa, COUNT(*) AS qtd
            FROM Atua at
            JOIN Ator a ON a.id_ator = at.id_ator
            WHERE a.id_pessoa = ANY(%s)
            GROUP BY a.id_pessoa
            """,
            (ids,),
        )
        cargos_por_pessoa = {l["id_pessoa"]: l["cargos"] for l in cargos}
        atuacoes_por_pessoa = {l["id_pessoa"]: l["qtd"] for l in atuacoes}
        for p in pessoas:
            p["cargos"] = cargos_por_pessoa.get(p["id_pessoa"])
            p["qtd_atuacoes"] = atuacoes_por_pessoa.get(p["id_pessoa"], 0)
    return render_template("pessoas/lista.html", pessoas=pessoas, pag=pag, tipos=TIPOS, tipo=tipo)


# =============================================================
# Cadastro e edição
# =============================================================
@bp.route("/novo", methods=["GET", "POST"])
def novo():
    # Se veio da página de um filme, a pessoa já entra no elenco dele
    id_filme = request.values.get("filme") or None
    filme = None
    if id_filme:
        filme = consultar_um("SELECT id_filme, titulo_filme FROM Filme WHERE id_filme = %s", (id_filme,))

    if request.method == "POST":
        f = Formulario(request.form)
        f.texto("nome", obrigatorio=True, maximo=255)
        f.texto("nacionalidade", maximo=100)
        f.texto("biografia")
        eh_ator = request.form.get("eh_ator") == "1" or filme is not None
        cargos = [c for c in request.form.getlist("cargos") if c in ("Director", "Writer")]
        outro = (request.form.get("cargo_outro") or "").strip()
        if outro:
            if len(outro) > 100:
                f.erros["cargo_outro"] = "Use no máximo 100 caracteres."
            elif outro not in cargos:
                cargos.append(outro)
        f.valores.update(eh_ator=eh_ator, cargos=cargos, cargo_outro=outro)

        # Pessoa.nome não é UNIQUE: avisa se já existe alguém com o mesmo nome
        parecidas = []
        if f.ok and request.form.get("confirmar_duplicado") != "1":
            parecidas = consultar(
                "SELECT id_pessoa, nome FROM Pessoa WHERE lower(nome) = lower(%s) ORDER BY id_pessoa",
                (f.valores["nome"],),
            )

        if f.ok and not parecidas:
            try:
                with transacao() as t:
                    pessoa = t.executar(
                        "INSERT INTO Pessoa (nome, nacionalidade) VALUES (%s, %s) RETURNING id_pessoa",
                        (f.valores["nome"], f.valores["nacionalidade"]),
                    )
                    if eh_ator:
                        ator = t.executar(
                            "INSERT INTO Ator (id_pessoa, biografia) VALUES (%s, %s) RETURNING id_ator",
                            (pessoa["id_pessoa"], f.valores["biografia"]),
                        )
                        if filme:
                            t.executar(
                                "INSERT INTO Atua (id_ator, id_filme) VALUES (%s, %s)",
                                (ator["id_ator"], filme["id_filme"]),
                            )
                    for cargo in cargos:
                        t.executar(
                            "INSERT INTO Pessoa_Producao (id_pessoa, cargo) VALUES (%s, %s)",
                            (pessoa["id_pessoa"], cargo),
                        )
                if filme:
                    flash(f"{f.valores['nome']} cadastrado(a) e incluído(a) no elenco.", "ok")
                    return redirect(url_for("filmes.detalhe", id_filme=filme["id_filme"]) + "#creditos")
                flash("Pessoa cadastrada.", "ok")
                return _voltar(pessoa["id_pessoa"])
            except psycopg2.Error as e:
                flash(mensagem_erro(e), "erro")
        return render_template(
            "pessoas/form.html", pessoa=f.valores, erros=f.erros, novo=True, filme=filme, parecidas=parecidas
        ), 400

    sugestao = {"eh_ator": bool(filme), "cargos": [], "nome": request.args.get("nome", "")}
    return render_template(
        "pessoas/form.html", pessoa=sugestao, erros={}, novo=True, filme=filme, parecidas=[],
    )


@bp.route("/<int:id_pessoa>/editar", methods=["GET", "POST"])
def editar(id_pessoa):
    pessoa = buscar_pessoa(id_pessoa)
    if request.method == "POST":
        f = Formulario(request.form)
        f.texto("nome", obrigatorio=True, maximo=255)
        f.texto("nacionalidade", maximo=100)
        if f.ok:
            try:
                executar(
                    "UPDATE Pessoa SET nome = %s, nacionalidade = %s WHERE id_pessoa = %s",
                    (f.valores["nome"], f.valores["nacionalidade"], id_pessoa),
                )
                flash("Alterações salvas.", "ok")
                return _voltar(id_pessoa)
            except psycopg2.Error as e:
                flash(mensagem_erro(e), "erro")
        valores = dict(f.valores, id_pessoa=id_pessoa)
        return render_template("pessoas/form.html", pessoa=valores, erros=f.erros, novo=False), 400
    return render_template("pessoas/form.html", pessoa=pessoa, erros={}, novo=False)


# =============================================================
# Página da pessoa
# =============================================================
@bp.route("/<int:id_pessoa>")
def detalhe(id_pessoa):
    pessoa = buscar_pessoa(id_pessoa)
    atuacoes = []
    if pessoa["id_ator"]:
        atuacoes = consultar(
            """
            SELECT f.id_filme, f.titulo_filme, f.ano_lancamento, av.nota
            FROM Atua at
            JOIN Filme f ON f.id_filme = at.id_filme
            LEFT JOIN Avaliacao av ON av.id_filme = f.id_filme
            WHERE at.id_ator = %s
            ORDER BY f.ano_lancamento DESC NULLS LAST, f.titulo_filme
            """,
            (pessoa["id_ator"],),
        )
    cargos = consultar(
        f"""
        SELECT pp.id_pessoa_producao, pp.cargo,
               (SELECT COUNT(*) FROM Faz_Parte fp
                 WHERE fp.id_pessoa_producao = pp.id_pessoa_producao) AS qtd_equipes
        FROM Pessoa_Producao pp
        WHERE pp.id_pessoa = %s
        ORDER BY {ORDEM_CARGOS}
        """,
        (id_pessoa,),
    )
    producao = consultar(
        """
        SELECT f.id_filme, f.titulo_filme, f.ano_lancamento, av.nota,
               string_agg(DISTINCT pp.cargo, ',') AS cargos,
               ep.id_producao, ep.nome_equipe
        FROM Pessoa_Producao pp
        JOIN Faz_Parte fp ON fp.id_pessoa_producao = pp.id_pessoa_producao
        JOIN Equipe_Producao ep ON ep.id_producao = fp.id_producao
        JOIN Filme f ON f.id_producao = ep.id_producao
        LEFT JOIN Avaliacao av ON av.id_filme = f.id_filme
        WHERE pp.id_pessoa = %s
        GROUP BY f.id_filme, f.titulo_filme, f.ano_lancamento, av.nota, ep.id_producao, ep.nome_equipe
        ORDER BY f.ano_lancamento DESC NULLS LAST, f.titulo_filme
        """,
        (id_pessoa,),
    )
    return render_template(
        "pessoas/detalhe.html", pessoa=pessoa, atuacoes=atuacoes, cargos=cargos, producao=producao,
    )


@bp.route("/<int:id_pessoa>/excluir", methods=["GET", "POST"])
def excluir(id_pessoa):
    pessoa = buscar_pessoa(id_pessoa)
    if request.method == "POST":
        try:
            executar("DELETE FROM Pessoa WHERE id_pessoa = %s", (id_pessoa,))
            flash(f"{pessoa['nome']} foi excluído(a).", "ok")
            return redirect(url_for(".lista"))
        except psycopg2.Error as e:
            flash(mensagem_erro(e), "erro")
            return _voltar(id_pessoa)
    d = consultar_um(
        """
        SELECT (SELECT COUNT(*) FROM Ator WHERE id_pessoa = %(id)s) AS ator,
               (SELECT COUNT(*) FROM Atua at JOIN Ator a ON a.id_ator = at.id_ator
                 WHERE a.id_pessoa = %(id)s) AS atua,
               (SELECT COUNT(*) FROM Pessoa_Producao WHERE id_pessoa = %(id)s) AS pessoa_producao,
               (SELECT COUNT(*) FROM Faz_Parte fp
                  JOIN Pessoa_Producao pp ON pp.id_pessoa_producao = fp.id_pessoa_producao
                 WHERE pp.id_pessoa = %(id)s) AS faz_parte
        """,
        {"id": id_pessoa},
    )
    efeitos = [
        efeito("Ator", d["ator"], "O registro de ator é apagado.", "Os {n} registros de ator são apagados.",
               "ON DELETE CASCADE"),
        efeito("Atua", d["atua"], "{n} participação em filme é apagada.", "{n} participações em filmes são apagadas.",
               "ON DELETE CASCADE, via Ator"),
        efeito("Pessoa_Producao", d["pessoa_producao"], "{n} cargo de produção é apagado.",
               "{n} cargos de produção são apagados.", "ON DELETE CASCADE"),
        efeito("Faz_Parte", d["faz_parte"], "{n} vínculo com equipe é apagado.", "{n} vínculos com equipes são apagados.",
               "ON DELETE CASCADE, via Pessoa_Producao"),
    ]
    return render_template(
        "excluir.html",
        tipo="pessoa", nome=pessoa["nome"], tabela="Pessoa",
        sql=f"DELETE FROM Pessoa WHERE id_pessoa = {id_pessoa};",
        efeitos=efeitos,
        observacao="Os filmes e as equipes continuam cadastrados.",
        cancelar=url_for(".detalhe", id_pessoa=id_pessoa),
    )


# =============================================================
# Especialização Ator
# =============================================================
@bp.route("/<int:id_pessoa>/ator", methods=["POST"])
def tornar_ator(id_pessoa):
    biografia = (request.form.get("biografia") or "").strip() or None
    try:
        executar("INSERT INTO Ator (id_pessoa, biografia) VALUES (%s, %s)", (id_pessoa, biografia))
        flash("Especialização Ator adicionada.", "ok")
    except psycopg2.Error as e:
        flash(mensagem_erro(e), "erro")
    return _voltar(id_pessoa, "ator")


@bp.route("/<int:id_pessoa>/ator/biografia", methods=["POST"])
def salvar_biografia(id_pessoa):
    biografia = (request.form.get("biografia") or "").strip() or None
    executar("UPDATE Ator SET biografia = %s WHERE id_pessoa = %s", (biografia, id_pessoa))
    flash("Biografia salva.", "ok")
    return _voltar(id_pessoa, "ator")


@bp.route("/<int:id_pessoa>/ator/remover", methods=["POST"])
def remover_ator(id_pessoa):
    executar("DELETE FROM Ator WHERE id_pessoa = %s", (id_pessoa,))
    flash("Especialização Ator removida (as participações em Atua foram apagadas em cascata).", "ok")
    return _voltar(id_pessoa, "ator")


@bp.route("/<int:id_pessoa>/atuacoes", methods=["POST"])
def adicionar_atuacao(id_pessoa):
    pessoa = buscar_pessoa(id_pessoa)
    id_filme = (request.form.get("id_filme") or "").strip()
    if not pessoa["id_ator"]:
        flash("Antes, adicione a especialização Ator a esta pessoa.", "erro")
    elif not id_filme:
        flash("Escolha um filme na lista de sugestões.", "erro")
    else:
        try:
            executar("INSERT INTO Atua (id_ator, id_filme) VALUES (%s, %s)", (pessoa["id_ator"], id_filme))
            flash("Participação adicionada.", "ok")
        except psycopg2.Error as e:
            flash(mensagem_erro(e), "erro")
    return _voltar(id_pessoa, "ator")


@bp.route("/<int:id_pessoa>/atuacoes/<id_filme>/remover", methods=["POST"])
def remover_atuacao(id_pessoa, id_filme):
    pessoa = buscar_pessoa(id_pessoa)
    if pessoa["id_ator"]:
        executar("DELETE FROM Atua WHERE id_ator = %s AND id_filme = %s", (pessoa["id_ator"], id_filme))
        flash("Participação removida.", "ok")
    return _voltar(id_pessoa, "ator")


# =============================================================
# Especialização Pessoa_Producao (cargos)
# =============================================================
@bp.route("/<int:id_pessoa>/cargos", methods=["POST"])
def adicionar_cargo(id_pessoa):
    buscar_pessoa(id_pessoa)
    cargo, erro = ler_cargo(request.form)
    if not erro and valor(
        "SELECT COUNT(*) FROM Pessoa_Producao WHERE id_pessoa = %s AND cargo = %s", (id_pessoa, cargo)
    ):
        erro = "Essa pessoa já tem esse cargo."
    if erro:
        flash(erro, "erro")
        return _voltar(id_pessoa, "producao")
    try:
        executar("INSERT INTO Pessoa_Producao (id_pessoa, cargo) VALUES (%s, %s)", (id_pessoa, cargo))
        flash("Cargo adicionado.", "ok")
    except psycopg2.Error as e:
        flash(mensagem_erro(e), "erro")
    return _voltar(id_pessoa, "producao")


@bp.route("/<int:id_pessoa>/cargos/<int:id_pessoa_producao>/remover", methods=["POST"])
def remover_cargo(id_pessoa, id_pessoa_producao):
    executar(
        "DELETE FROM Pessoa_Producao WHERE id_pessoa_producao = %s AND id_pessoa = %s",
        (id_pessoa_producao, id_pessoa),
    )
    flash("Cargo removido (os vínculos em Faz_Parte foram apagados em cascata).", "ok")
    return _voltar(id_pessoa, "producao")
