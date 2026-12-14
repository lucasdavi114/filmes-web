"""
Filmes: CRUD da tabela Filme.

Pela página de um filme também se manipulam as tabelas ligadas a ele:
Avaliacao (1:1), Pertence (gêneros), Produz (estúdios), Atua (elenco)
e a chave estrangeira id_producao (Equipe_Producao).
"""
from decimal import Decimal

import psycopg2
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from db import consultar, consultar_um, executar, like, mensagem_erro, paginar, transacao, valor
from formatos import ID_FILME, Formulario, efeito
from rotas.equipes import agrupar_por_cargo, membros_da_equipe

bp = Blueprint("filmes", __name__, url_prefix="/filmes")

ORDENS = {
    "recentes": ("Mais recentes", "f.ano_lancamento DESC NULLS LAST, f.titulo_filme"),
    "antigos": ("Mais antigos", "f.ano_lancamento ASC NULLS LAST, f.titulo_filme"),
    "titulo": ("Título (A–Z)", "f.titulo_filme, f.ano_lancamento"),
    "nota": ("Maior nota", "a.nota DESC NULLS LAST, f.titulo_filme"),
}

NOMES_RESERVADOS = {"novo", "api"}


def buscar_filme(id_filme):
    """Filme + avaliação (1:1) + nome da equipe, ou 404 se não existir."""
    filme = consultar_um(
        """
        SELECT f.*, a.id_avaliacao, a.nota, a.comentario, a.data_avaliacao,
               ep.nome_equipe
        FROM Filme f
        LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme
        LEFT JOIN Equipe_Producao ep ON ep.id_producao = f.id_producao
        WHERE f.id_filme = %s
        """,
        (id_filme,),
    )
    if not filme:
        abort(404)
    return filme


def _voltar(id_filme, ancora=""):
    return redirect(url_for("filmes.detalhe", id_filme=id_filme) + (f"#{ancora}" if ancora else ""))


def _ler_nota(texto):
    try:
        return Decimal(texto.replace(",", ".")) if texto else None
    except Exception:
        return None


# =============================================================
# Listagem com filtros
# =============================================================
@bp.route("/")
def lista():
    q = request.args.get("q", "").strip()
    ano_de = request.args.get("ano_de", type=int)
    ano_ate = request.args.get("ano_ate", type=int)
    id_genero = request.args.get("genero", type=int)
    id_estudio = request.args.get("estudio", type=int)
    nota_min = _ler_nota(request.args.get("nota_min", "").strip())
    sem_avaliacao = request.args.get("sem_avaliacao") == "1"
    ordem = request.args.get("ordem", "recentes")
    if ordem not in ORDENS:
        ordem = "recentes"

    filtros, params = [], []
    if q:
        filtros.append("(f.titulo_filme ILIKE %s OR f.id_filme ILIKE %s)")
        params += [like(q), like(q, inicio=True)]
    if ano_de:
        filtros.append("f.ano_lancamento >= %s")
        params.append(ano_de)
    if ano_ate:
        filtros.append("f.ano_lancamento <= %s")
        params.append(ano_ate)
    if id_genero:
        filtros.append("EXISTS (SELECT 1 FROM Pertence pe WHERE pe.id_filme = f.id_filme AND pe.id_genero = %s)")
        params.append(id_genero)
    if id_estudio:
        filtros.append("EXISTS (SELECT 1 FROM Produz pr WHERE pr.id_filme = f.id_filme AND pr.id_estudio = %s)")
        params.append(id_estudio)
    if nota_min is not None:
        filtros.append("a.nota >= %s")
        params.append(nota_min)
    if sem_avaliacao:
        filtros.append("a.id_avaliacao IS NULL")
    where = ("WHERE " + " AND ".join(filtros)) if filtros else ""

    total = valor(
        f"SELECT COUNT(*) FROM Filme f LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme {where}",
        params,
    )
    pag = paginar(total, request.args.get("pagina", 1, type=int))
    filmes = consultar(
        f"""
        SELECT f.id_filme, f.titulo_filme, f.ano_lancamento, f.duracao, a.nota
        FROM Filme f
        LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme
        {where}
        ORDER BY {ORDENS[ordem][1]}
        LIMIT %s OFFSET %s
        """,
        params + [pag["por_pagina"], pag["offset"]],
    )
    # Gêneros só dos filmes desta página (uma consulta para todos)
    if filmes:
        generos_da_pagina = consultar(
            """
            SELECT pe.id_filme, string_agg(g.nome_genero, ', ' ORDER BY g.nome_genero) AS generos
            FROM Pertence pe
            JOIN Genero g ON g.id_genero = pe.id_genero
            WHERE pe.id_filme = ANY(%s)
            GROUP BY pe.id_filme
            """,
            ([f["id_filme"] for f in filmes],),
        )
        por_filme = {l["id_filme"]: l["generos"] for l in generos_da_pagina}
        for f in filmes:
            f["generos"] = por_filme.get(f["id_filme"])

    generos = consultar("SELECT id_genero, nome_genero FROM Genero ORDER BY nome_genero")
    estudio = None
    if id_estudio:
        estudio = consultar_um("SELECT id_estudio, nome_estudio FROM Estudio WHERE id_estudio = %s", (id_estudio,))
    return render_template(
        "filmes/lista.html",
        filmes=filmes, pag=pag, generos=generos, estudio=estudio, ordens=ORDENS, ordem=ordem,
        filtros_ativos=bool(filtros),
    )


# =============================================================
# Cadastro e edição
# =============================================================
def _ler_form(dados, novo):
    f = Formulario(dados)
    if novo:
        id_filme = f.texto("id_filme", obrigatorio=True, maximo=20)
        if id_filme and (not ID_FILME.match(id_filme) or id_filme.lower() in NOMES_RESERVADOS):
            f.erros["id_filme"] = "Use só letras, números, hífen ou sublinhado (ex.: tt0816692)."
    f.texto("titulo_filme", obrigatorio=True, maximo=255)
    f.inteiro("ano_lancamento", minimo=1870, maximo=2100)
    f.duracao("duracao")
    f.texto("local_filmagem")
    f.texto("sinopse")
    f.decimal("orcamento", minimo=0, maximo=Decimal("9999999999999.99"))
    f.inteiro("id_producao", minimo=1)
    return f


@bp.route("/novo", methods=["GET", "POST"])
def novo():
    if request.method == "POST":
        f = _ler_form(request.form, novo=True)
        if f.ok:
            try:
                executar(
                    """
                    INSERT INTO Filme (id_filme, titulo_filme, ano_lancamento, duracao,
                                       local_filmagem, sinopse, orcamento, id_producao)
                    VALUES (%(id_filme)s, %(titulo_filme)s, %(ano_lancamento)s, %(duracao)s,
                            %(local_filmagem)s, %(sinopse)s, %(orcamento)s, %(id_producao)s)
                    """,
                    f.valores,
                )
                flash("Filme cadastrado. Agora você pode incluir avaliação, gêneros, estúdios e elenco.", "ok")
                return redirect(url_for(".detalhe", id_filme=f.valores["id_filme"]))
            except psycopg2.Error as e:
                flash(mensagem_erro(e), "erro")
        filme = dict(f.valores, nome_equipe=request.form.get("id_producao_texto"))
        return render_template("filmes/form.html", filme=filme, erros=f.erros, novo=True), 400
    return render_template("filmes/form.html", filme={}, erros={}, novo=True)


@bp.route("/<id_filme>/editar", methods=["GET", "POST"])
def editar(id_filme):
    filme = buscar_filme(id_filme)
    if request.method == "POST":
        f = _ler_form(request.form, novo=False)
        if f.ok:
            try:
                executar(
                    """
                    UPDATE Filme
                       SET titulo_filme = %(titulo_filme)s,
                           ano_lancamento = %(ano_lancamento)s,
                           duracao = %(duracao)s,
                           local_filmagem = %(local_filmagem)s,
                           sinopse = %(sinopse)s,
                           orcamento = %(orcamento)s,
                           id_producao = %(id_producao)s
                     WHERE id_filme = %(id_filme)s
                    """,
                    dict(f.valores, id_filme=id_filme),
                )
                flash("Alterações salvas.", "ok")
                return redirect(url_for(".detalhe", id_filme=id_filme))
            except psycopg2.Error as e:
                flash(mensagem_erro(e), "erro")
        filme = dict(f.valores, id_filme=id_filme, nome_equipe=request.form.get("id_producao_texto"))
        return render_template("filmes/form.html", filme=filme, erros=f.erros, novo=False), 400
    return render_template("filmes/form.html", filme=filme, erros={}, novo=False)


# =============================================================
# Página do filme
# =============================================================
@bp.route("/<id_filme>")
def detalhe(id_filme):
    filme = buscar_filme(id_filme)
    generos = consultar(
        """
        SELECT g.id_genero, g.nome_genero
        FROM Pertence pe
        JOIN Genero g ON g.id_genero = pe.id_genero
        WHERE pe.id_filme = %s
        ORDER BY g.nome_genero
        """,
        (id_filme,),
    )
    estudios = consultar(
        """
        SELECT e.id_estudio, e.nome_estudio, e.pais_origem
        FROM Produz pr
        JOIN Estudio e ON e.id_estudio = pr.id_estudio
        WHERE pr.id_filme = %s
        ORDER BY e.nome_estudio
        """,
        (id_filme,),
    )
    elenco = consultar(
        """
        SELECT at.id_ator, p.id_pessoa, p.nome
        FROM Atua at
        JOIN Ator a ON a.id_ator = at.id_ator
        JOIN Pessoa p ON p.id_pessoa = a.id_pessoa
        WHERE at.id_filme = %s
        ORDER BY p.nome
        """,
        (id_filme,),
    )
    membros, filmes_da_equipe = [], 0
    if filme["id_producao"]:
        membros = membros_da_equipe(filme["id_producao"])
        filmes_da_equipe = valor("SELECT COUNT(*) FROM Filme WHERE id_producao = %s", (filme["id_producao"],))
    generos_disponiveis = consultar(
        """
        SELECT id_genero, nome_genero
        FROM Genero
        WHERE id_genero NOT IN (SELECT id_genero FROM Pertence WHERE id_filme = %s)
        ORDER BY nome_genero
        """,
        (id_filme,),
    )
    return render_template(
        "filmes/detalhe.html",
        filme=filme, generos=generos, estudios=estudios, elenco=elenco,
        creditos=agrupar_por_cargo(membros), filmes_da_equipe=filmes_da_equipe,
        generos_disponiveis=generos_disponiveis,
    )


# =============================================================
# Exclusão (mostra antes o que o ON DELETE CASCADE vai apagar)
# =============================================================
@bp.route("/<id_filme>/excluir", methods=["GET", "POST"])
def excluir(id_filme):
    filme = buscar_filme(id_filme)
    if request.method == "POST":
        try:
            executar("DELETE FROM Filme WHERE id_filme = %s", (id_filme,))
            flash(f"Filme “{filme['titulo_filme']}” excluído.", "ok")
            return redirect(url_for(".lista"))
        except psycopg2.Error as e:
            flash(mensagem_erro(e), "erro")
            return _voltar(id_filme)
    d = consultar_um(
        """
        SELECT (SELECT COUNT(*) FROM Avaliacao WHERE id_filme = %(id)s) AS avaliacao,
               (SELECT COUNT(*) FROM Atua      WHERE id_filme = %(id)s) AS atua,
               (SELECT COUNT(*) FROM Produz    WHERE id_filme = %(id)s) AS produz,
               (SELECT COUNT(*) FROM Pertence  WHERE id_filme = %(id)s) AS pertence
        """,
        {"id": id_filme},
    )
    efeitos = [
        efeito("Avaliacao", d["avaliacao"], "A avaliação do filme é apagada junto.",
               "As {n} avaliações são apagadas junto.", "ON DELETE CASCADE"),
        efeito("Atua", d["atua"], "{n} participação no elenco é apagada.",
               "{n} participações no elenco são apagadas.", "ON DELETE CASCADE"),
        efeito("Produz", d["produz"], "{n} vínculo com estúdio é apagado.",
               "{n} vínculos com estúdios são apagados.", "ON DELETE CASCADE"),
        efeito("Pertence", d["pertence"], "{n} vínculo com gênero é apagado.",
               "{n} vínculos com gêneros são apagados.", "ON DELETE CASCADE"),
    ]
    return render_template(
        "excluir.html",
        tipo="filme", nome=filme["titulo_filme"], tabela="Filme",
        sql=f"DELETE FROM Filme WHERE id_filme = '{id_filme}';",
        efeitos=efeitos,
        observacao="A equipe de produção, as pessoas, os estúdios e os gêneros continuam cadastrados.",
        cancelar=url_for(".detalhe", id_filme=id_filme),
    )


# =============================================================
# Avaliacao (relacionamento 1:1 "Possui")
# =============================================================
@bp.route("/<id_filme>/avaliacao", methods=["POST"])
def salvar_avaliacao(id_filme):
    filme = buscar_filme(id_filme)
    f = Formulario(request.form)
    f.decimal("nota", minimo=0, maximo=10, obrigatorio=True)
    f.texto("comentario")
    f.data("data_avaliacao")
    if not f.ok:
        rotulos = {"nota": "Nota", "comentario": "Comentário", "data_avaliacao": "Data da avaliação"}
        for campo, msg in f.erros.items():
            flash(f"{rotulos[campo]}: {msg}", "erro")
        return _voltar(id_filme, "avaliacao")
    dados = dict(f.valores, id_filme=id_filme)
    try:
        if filme["id_avaliacao"]:
            executar(
                """
                UPDATE Avaliacao
                   SET nota = %(nota)s, comentario = %(comentario)s, data_avaliacao = %(data_avaliacao)s
                 WHERE id_filme = %(id_filme)s
                """,
                dados,
            )
            flash("Avaliação atualizada.", "ok")
        else:
            executar(
                """
                INSERT INTO Avaliacao (nota, comentario, data_avaliacao, id_filme)
                VALUES (%(nota)s, %(comentario)s, %(data_avaliacao)s, %(id_filme)s)
                """,
                dados,
            )
            flash("Avaliação cadastrada.", "ok")
    except psycopg2.Error as e:
        flash(mensagem_erro(e), "erro")
    return _voltar(id_filme, "avaliacao")


@bp.route("/<id_filme>/avaliacao/excluir", methods=["POST"])
def excluir_avaliacao(id_filme):
    executar("DELETE FROM Avaliacao WHERE id_filme = %s", (id_filme,))
    flash("Avaliação excluída.", "ok")
    return _voltar(id_filme, "avaliacao")


# =============================================================
# Pertence (gêneros do filme)
# =============================================================
@bp.route("/<id_filme>/generos", methods=["POST"])
def adicionar_genero(id_filme):
    id_genero = request.form.get("id_genero", type=int)
    if not id_genero:
        flash("Escolha um gênero na lista.", "erro")
        return _voltar(id_filme, "generos")
    try:
        executar("INSERT INTO Pertence (id_filme, id_genero) VALUES (%s, %s)", (id_filme, id_genero))
        flash("Gênero adicionado ao filme.", "ok")
    except psycopg2.Error as e:
        flash(mensagem_erro(e), "erro")
    return _voltar(id_filme, "generos")


@bp.route("/<id_filme>/generos/<int:id_genero>/remover", methods=["POST"])
def remover_genero(id_filme, id_genero):
    executar("DELETE FROM Pertence WHERE id_filme = %s AND id_genero = %s", (id_filme, id_genero))
    flash("Gênero removido do filme.", "ok")
    return _voltar(id_filme, "generos")


# =============================================================
# Produz (estúdios do filme)
# =============================================================
@bp.route("/<id_filme>/estudios", methods=["POST"])
def adicionar_estudio(id_filme):
    id_estudio = request.form.get("id_estudio", type=int)
    if not id_estudio:
        flash("Escolha um estúdio na lista de sugestões.", "erro")
        return _voltar(id_filme, "estudios")
    try:
        executar("INSERT INTO Produz (id_filme, id_estudio) VALUES (%s, %s)", (id_filme, id_estudio))
        flash("Estúdio vinculado ao filme.", "ok")
    except psycopg2.Error as e:
        flash(mensagem_erro(e), "erro")
    return _voltar(id_filme, "estudios")


@bp.route("/<id_filme>/estudios/<int:id_estudio>/remover", methods=["POST"])
def remover_estudio(id_filme, id_estudio):
    executar("DELETE FROM Produz WHERE id_filme = %s AND id_estudio = %s", (id_filme, id_estudio))
    flash("Estúdio desvinculado do filme.", "ok")
    return _voltar(id_filme, "estudios")


# =============================================================
# Atua (elenco do filme)
# =============================================================
@bp.route("/<id_filme>/elenco", methods=["POST"])
def adicionar_ator(id_filme):
    id_pessoa = request.form.get("id_pessoa", type=int)
    if not id_pessoa:
        flash("Escolha uma pessoa na lista de sugestões.", "erro")
        return _voltar(id_filme, "creditos")
    try:
        with transacao() as t:
            # Se a pessoa ainda não é Ator (especialização), cria o registro antes
            ator = consultar_um("SELECT id_ator FROM Ator WHERE id_pessoa = %s", (id_pessoa,))
            if not ator:
                ator = t.executar("INSERT INTO Ator (id_pessoa) VALUES (%s) RETURNING id_ator", (id_pessoa,))
            t.executar("INSERT INTO Atua (id_ator, id_filme) VALUES (%s, %s)", (ator["id_ator"], id_filme))
        flash("Pessoa adicionada ao elenco.", "ok")
    except psycopg2.Error as e:
        flash(mensagem_erro(e), "erro")
    return _voltar(id_filme, "creditos")


@bp.route("/<id_filme>/elenco/<int:id_ator>/remover", methods=["POST"])
def remover_ator(id_filme, id_ator):
    executar("DELETE FROM Atua WHERE id_ator = %s AND id_filme = %s", (id_ator, id_filme))
    flash("Pessoa removida do elenco.", "ok")
    return _voltar(id_filme, "creditos")


# =============================================================
# Equipe de produção do filme (chave estrangeira id_producao, 1:N)
# =============================================================
@bp.route("/<id_filme>/equipe", methods=["POST"])
def definir_equipe(id_filme):
    id_producao = request.form.get("id_producao", type=int)
    if not id_producao:
        flash("Escolha uma equipe na lista de sugestões.", "erro")
        return _voltar(id_filme, "creditos")
    try:
        executar("UPDATE Filme SET id_producao = %s WHERE id_filme = %s", (id_producao, id_filme))
        flash("Equipe de produção definida.", "ok")
    except psycopg2.Error as e:
        flash(mensagem_erro(e), "erro")
    return _voltar(id_filme, "creditos")


@bp.route("/<id_filme>/equipe/remover", methods=["POST"])
def remover_equipe(id_filme):
    executar("UPDATE Filme SET id_producao = NULL WHERE id_filme = %s", (id_filme,))
    flash("O filme ficou sem equipe de produção. A equipe continua cadastrada.", "ok")
    return _voltar(id_filme, "creditos")
