"""
Exporta os dados do banco PostgreSQL 'Filmes' para arquivos JSON compactos
em docs/data/, permitindo hospedar a visualização interativa 100% estática
no GitHub Pages (sem servidor Python nem banco online).
"""
import json
import os
from decimal import Decimal
import psycopg2
from psycopg2.extras import RealDictCursor

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE_DIR, "docs", "data")
os.makedirs(OUT_DIR, exist_ok=True)


def load_env_file():
    env_path = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_path):
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())


def json_default(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    return str(obj)


def query_all(cur, sql):
    cur.execute(sql)
    return [dict(r) for r in cur.fetchall()]


def main():
    load_env_file()
    conn = psycopg2.connect(
        host=os.environ.get("PGHOST", "127.0.0.1"),
        port=os.environ.get("PGPORT", "5432"),
        database=os.environ.get("PGDATABASE", "Filmes"),
        user=os.environ.get("PGUSER", "postgres"),
        password=os.environ.get("PGPASSWORD", ""),
        connect_timeout=5,
    )
    conn.set_client_encoding("UTF8")
    cur = conn.cursor(cursor_factory=RealDictCursor)

    try:
        print("1) Contagens das 12 tabelas...")
        tabelas = [
            "Genero", "Pertence", "Filme", "Produz", "Estudio",
            "Atua", "Avaliacao", "Equipe_Producao", "Ator",
            "Faz_Parte", "Pessoa", "Pessoa_Producao"
        ]
        contagens = {}
        for t in tabelas:
            cur.execute(f"SELECT COUNT(*) AS n FROM {t}")
            contagens[t] = cur.fetchone()["n"]

        print("2) Estatísticas gerais e histograma de notas...")
        cur.execute("""
            SELECT
                MIN(ano_lancamento) AS ano_min,
                MAX(ano_lancamento) AS ano_max,
                ROUND(AVG(a.nota), 2) AS media_geral,
                MIN(a.nota) AS nota_min,
                MAX(a.nota) AS nota_max,
                COUNT(f.orcamento) AS filmes_com_orcamento
            FROM Filme f
            LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme
        """)
        metricas = dict(cur.fetchone())

        histograma = query_all(cur, """
            SELECT
                FLOOR(nota)::INT AS faixa,
                COUNT(*) AS total
            FROM Avaliacao
            WHERE nota IS NOT NULL
            GROUP BY faixa
            ORDER BY faixa ASC
        """)

        print("3) Relatório 1: Evolução por década...")
        decadas = query_all(cur, """
            SELECT
                (FLOOR(f.ano_lancamento / 10) * 10)::INT AS decada,
                COUNT(f.id_filme) AS total_filmes,
                ROUND(AVG(a.nota), 2) AS media_nota,
                MIN(a.nota) AS menor_nota,
                MAX(a.nota) AS maior_nota,
                COUNT(f.orcamento) AS filmes_com_orcamento
            FROM Filme f
            LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme
            WHERE f.ano_lancamento IS NOT NULL
            GROUP BY decada
            ORDER BY decada ASC
        """)

        print("4) Relatório 2: Distribuição de qualidade por gênero (Top 20)...")
        generos = query_all(cur, """
            SELECT
                g.nome_genero,
                COUNT(f.id_filme) AS total_filmes,
                COUNT(CASE WHEN a.nota >= 8.0 THEN 1 END) AS aclamados,
                COUNT(CASE WHEN a.nota >= 6.0 AND a.nota < 8.0 THEN 1 END) AS medianos,
                COUNT(CASE WHEN a.nota < 6.0 THEN 1 END) AS abaixo_6,
                ROUND(AVG(a.nota), 2) AS media_nota
            FROM Genero g
            JOIN Pertence pe ON pe.id_genero = g.id_genero
            JOIN Filme f ON f.id_filme = pe.id_filme
            LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme
            GROUP BY g.id_genero, g.nome_genero
            HAVING COUNT(f.id_filme) >= 100
            ORDER BY total_filmes DESC
            LIMIT 20
        """)

        print("5) Relatório 3: Top 30 Diretores (>= 5 filmes)...")
        diretores = query_all(cur, """
            SELECT
                p.nome AS diretor,
                COUNT(DISTINCT f.id_filme) AS total_filmes,
                ROUND(AVG(a.nota), 2) AS media_nota,
                MAX(a.nota) AS melhor_nota,
                MIN(f.ano_lancamento) AS primeiro_filme,
                MAX(f.ano_lancamento) AS ultimo_filme
            FROM Pessoa p
            JOIN Pessoa_Producao pp ON pp.id_pessoa = p.id_pessoa
            JOIN Faz_Parte fp ON fp.id_pessoa_producao = pp.id_pessoa_producao
            JOIN Filme f ON f.id_producao = fp.id_producao
            JOIN Avaliacao a ON a.id_filme = f.id_filme
            WHERE pp.cargo = 'Director'
            GROUP BY p.id_pessoa, p.nome
            HAVING COUNT(DISTINCT f.id_filme) >= 5
            ORDER BY media_nota DESC, total_filmes DESC
            LIMIT 30
        """)

        print("6) Top 30 Estúdios...")
        estudios = query_all(cur, """
            SELECT
                e.nome_estudio,
                COUNT(f.id_filme) AS total_filmes,
                ROUND(AVG(a.nota), 2) AS media_nota,
                MIN(f.ano_lancamento) AS primeiro_ano,
                MAX(f.ano_lancamento) AS ultimo_ano
            FROM Estudio e
            JOIN Produz pr ON pr.id_estudio = e.id_estudio
            JOIN Filme f ON f.id_filme = pr.id_filme
            LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme
            GROUP BY e.id_estudio, e.nome_estudio
            ORDER BY total_filmes DESC
            LIMIT 30
        """)

        print("7) Top 30 Atores mais prolíficos...")
        atores = query_all(cur, """
            SELECT
                p.nome AS ator,
                COUNT(DISTINCT f.id_filme) AS total_filmes,
                ROUND(AVG(a.nota), 2) AS media_nota,
                MAX(a.nota) AS melhor_nota,
                MIN(f.ano_lancamento) AS primeiro_filme,
                MAX(f.ano_lancamento) AS ultimo_filme
            FROM Pessoa p
            JOIN Ator at_t ON at_t.id_pessoa = p.id_pessoa
            JOIN Atua au ON au.id_ator = at_t.id_ator
            JOIN Filme f ON f.id_filme = au.id_filme
            LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme
            GROUP BY p.id_pessoa, p.nome
            ORDER BY total_filmes DESC, media_nota DESC
            LIMIT 30
        """)

        print("8) Consultas da Seção 3.3 e Tipos Não Convencionais (Seção 4.2)...")
        consultas_sql = [
            {
                "id": "c1", "grupo": "Seção 3.3 — SQL Básico e Junções",
                "titulo": "Consulta 1 — Filmes recentes (≥ 2020) com duração",
                "tabelas": ["Filme"],
                "sql": "SELECT titulo_filme, ano_lancamento, duracao\nFROM Filme\nWHERE ano_lancamento >= 2020 AND duracao IS NOT NULL\nORDER BY ano_lancamento DESC, titulo_filme ASC\nLIMIT 10;"
            },
            {
                "id": "c3", "grupo": "Seção 3.3 — SQL Básico e Junções",
                "titulo": "Consulta 3 — Filmes aclamados (nota > 8.5)",
                "tabelas": ["Filme", "Avaliacao"],
                "sql": "SELECT f.titulo_filme, f.ano_lancamento, a.nota\nFROM Filme f\nJOIN Avaliacao a ON a.id_filme = f.id_filme\nWHERE a.nota > 8.5\nORDER BY a.nota DESC\nLIMIT 10;"
            },
            {
                "id": "c6", "grupo": "Seção 3.3 — SQL Básico e Junções",
                "titulo": "Consulta 6 — Filmes pós-2015 com seus gêneros (3 tabelas)",
                "tabelas": ["Filme", "Pertence", "Genero"],
                "sql": "SELECT f.titulo_filme, f.ano_lancamento, g.nome_genero\nFROM Filme f\nJOIN Pertence pe ON pe.id_filme = f.id_filme\nJOIN Genero g ON g.id_genero = pe.id_genero\nWHERE f.ano_lancamento > 2015\nORDER BY f.ano_lancamento DESC, f.titulo_filme ASC\nLIMIT 10;"
            },
            {
                "id": "c8", "grupo": "Seção 3.3 — SQL Básico e Junções",
                "titulo": "Consulta 8 — Filmes, estúdios e notas ≥ 8.0 (4 tabelas)",
                "tabelas": ["Filme", "Produz", "Estudio", "Avaliacao"],
                "sql": "SELECT f.titulo_filme, e.nome_estudio, av.nota\nFROM Filme f\nJOIN Produz pr ON pr.id_filme = f.id_filme\nJOIN Estudio e ON e.id_estudio = pr.id_estudio\nJOIN Avaliacao av ON av.id_filme = f.id_filme\nWHERE av.nota >= 8.0\nORDER BY av.nota DESC\nLIMIT 10;"
            },
            {
                "id": "nc1", "grupo": "Seção 4.2 — Tipos Não Convencionais",
                "titulo": "Full-Text Search (tsvector/tsquery) — Filmagens em Roma ou Milão",
                "tabelas": ["Filme"],
                "sql": "SELECT titulo_filme, ano_lancamento, local_filmagem\nFROM Filme\nWHERE to_tsvector('english', COALESCE(local_filmagem, '')) @@ to_tsquery('english', 'Italy & (Rome | Milan)')\nORDER BY ano_lancamento DESC\nLIMIT 10;"
            },
            {
                "id": "nc2", "grupo": "Seção 4.2 — Tipos Não Convencionais",
                "titulo": "Expressões Regulares + INTERVAL — Épicos com ≥ 3 horas",
                "tabelas": ["Filme", "Avaliacao"],
                "sql": "SELECT f.titulo_filme,\n       f.duracao::INTERVAL::TEXT AS duracao_intervalo,\n       (regexp_match(a.comentario, 'Votos IMDb: ([0-9]+)'))[1]::INT AS total_votos,\n       (regexp_match(a.comentario, 'Classificação: (.+)$'))[1] AS classificacao_mpa\nFROM Filme f\nJOIN Avaliacao a ON a.id_filme = f.id_filme\nWHERE f.duracao ~ '^[0-9]+h( [0-9]+m)?$'\n  AND f.duracao::INTERVAL >= INTERVAL '3 hours'\nORDER BY total_votos DESC\nLIMIT 10;"
            },
            {
                "id": "nc3", "grupo": "Seção 4.2 — Tipos Não Convencionais",
                "titulo": "Manipulação de Datas (MAKE_DATE, AGE, EXTRACT) — Filmes mais antigos",
                "tabelas": ["Filme"],
                "sql": "SELECT titulo_filme,\n       MAKE_DATE(ano_lancamento, 1, 1)::TEXT AS data_referencia,\n       EXTRACT(YEAR FROM AGE(CURRENT_DATE, MAKE_DATE(ano_lancamento, 1, 1)))::INT AS idade_anos\nFROM Filme\nWHERE ano_lancamento IS NOT NULL\nORDER BY data_referencia ASC\nLIMIT 10;"
            },
        ]
        for q in consultas_sql:
            q["resultados"] = query_all(cur, q["sql"])

        # Benchmarks reais aferidos na Entrega 5 (Seção 4.1)
        eficiencia = [
            {
                "nome": "1. Nota > 8,5",
                "forma_a": "INNER JOIN", "exec_a": 5.751, "plan_a": 0.188,
                "forma_b": "Subconsulta IN", "exec_b": 6.068, "plan_b": 0.260,
                "obs": "Mesmo plano físico (Hash Join, custo 1671,62); INNER JOIN levemente mais rápido."
            },
            {
                "nome": "2. Sem avaliação",
                "forma_a": "LEFT JOIN IS NULL", "exec_a": 30.122, "plan_a": 0.202,
                "forma_b": "NOT EXISTS", "exec_b": 11.419, "plan_b": 0.182,
                "obs": "Merge Anti Join em ambos; NOT EXISTS foi ~2,6× mais rápido na execução."
            },
            {
                "nome": "3. Atores e Diretores",
                "forma_a": "INTERSECT", "exec_a": 120.803, "plan_a": 0.598,
                "forma_b": "EXISTS duplo", "exec_b": 20.944, "plan_b": 0.420,
                "obs": "Maior ganho (~5,8×): EXISTS evitou dupla varredura em Pessoa e quicksort de 3.945 kB."
            },
            {
                "nome": "4. Horror pós-2015",
                "forma_a": "INNER JOIN (3 tab.)", "exec_a": 28.808, "plan_a": 0.938,
                "forma_b": "EXISTS correl.", "exec_b": 22.389, "plan_b": 0.401,
                "obs": "INNER JOIN evitou HashAggregate extra (721 kB); tempo B refere-se ao nó Nested Loop."
            },
            {
                "nome": "5. Acima da média",
                "forma_a": "Subconsulta escalar", "exec_a": 18.013, "plan_a": 0.313,
                "forma_b": "CTE + CROSS JOIN", "exec_b": 19.213, "plan_b": 0.215,
                "obs": "InitPlan na subconsulta escalar obteve menor custo (2850,26 vs. 3334,21)."
            },
        ]

        resumo = {
            "contagens": contagens,
            "metricas": metricas,
            "histograma": histograma,
            "decadas": decadas,
            "generos": generos,
            "diretores": diretores,
            "estudios": estudios,
            "atores": atores,
            "consultas": consultas_sql,
            "eficiencia": eficiencia,
        }
        resumo_path = os.path.join(OUT_DIR, "resumo.json")
        with open(resumo_path, "w", encoding="utf-8") as f:
            json.dump(resumo, f, ensure_ascii=False, separators=(",", ":"), default=json_default)
        print(f"   -> resumo.json salvo ({os.path.getsize(resumo_path)/1024:.1f} KB)")

        print("9) Exportando catálogo completo de filmes para busca interativa...")
        # Lookup table for genres to keep JSON compact
        cur.execute("SELECT id_genero, nome_genero FROM Genero ORDER BY nome_genero")
        all_generos = cur.fetchall()
        genero_idx = {r["id_genero"]: i for i, r in enumerate(all_generos)}
        genero_nomes = [r["nome_genero"] for r in all_generos]

        # Fetch movies with aggregated genres, first studio, directors, and top 3 actors
        cur.execute("""
            SELECT
                f.id_filme,
                f.titulo_filme,
                f.ano_lancamento,
                f.duracao,
                f.local_filmagem,
                a.nota,
                (regexp_match(a.comentario, 'Votos IMDb: ([0-9]+)'))[1]::INT AS votos,
                (regexp_match(a.comentario, 'Classificação: (.+)$'))[1] AS mpa,
                COALESCE(g_agg.gids, ARRAY[]::INT[]) AS gids,
                COALESCE(e_agg.estudios, '') AS estudios,
                COALESCE(d_agg.diretores, '') AS diretores,
                COALESCE(at_agg.atores, '') AS atores
            FROM Filme f
            LEFT JOIN Avaliacao a ON a.id_filme = f.id_filme
            LEFT JOIN LATERAL (
                SELECT ARRAY_AGG(pe.id_genero ORDER BY pe.id_genero) AS gids
                FROM Pertence pe WHERE pe.id_filme = f.id_filme
            ) g_agg ON TRUE
            LEFT JOIN LATERAL (
                SELECT STRING_AGG(e.nome_estudio, ', ' ORDER BY e.nome_estudio) AS estudios
                FROM (
                    SELECT e.nome_estudio
                    FROM Produz pr JOIN Estudio e ON e.id_estudio = pr.id_estudio
                    WHERE pr.id_filme = f.id_filme
                    LIMIT 2
                ) e
            ) e_agg ON TRUE
            LEFT JOIN LATERAL (
                SELECT STRING_AGG(DISTINCT p.nome, ', ') AS diretores
                FROM Faz_Parte fp
                JOIN Pessoa_Producao pp ON pp.id_pessoa_producao = fp.id_pessoa_producao
                JOIN Pessoa p ON p.id_pessoa = pp.id_pessoa
                WHERE fp.id_producao = f.id_producao AND pp.cargo = 'Director'
            ) d_agg ON TRUE
            LEFT JOIN LATERAL (
                SELECT STRING_AGG(sub.nome, ', ') AS atores
                FROM (
                    SELECT p.nome
                    FROM Atua au
                    JOIN Ator at_t ON at_t.id_ator = au.id_ator
                    JOIN Pessoa p ON p.id_pessoa = at_t.id_pessoa
                    WHERE au.id_filme = f.id_filme
                    LIMIT 3
                ) sub
            ) at_agg ON TRUE
            ORDER BY a.nota DESC NULLS LAST, f.ano_lancamento DESC NULLS LAST
        """)
        rows = cur.fetchall()
        # Compact array format: [id, titulo, ano, duracao, nota, votos, mpa, g_indices, estudios, diretores, atores, local]
        filmes_compact = []
        for r in rows:
            g_indices = [genero_idx[gid] for gid in (r["gids"] or []) if gid in genero_idx]
            filmes_compact.append([
                r["id_filme"],
                r["titulo_filme"],
                r["ano_lancamento"],
                r["duracao"] or "",
                float(r["nota"]) if r["nota"] is not None else None,
                r["votos"] or 0,
                r["mpa"] or "",
                g_indices,
                r["estudios"] or "",
                r["diretores"] or "",
                r["atores"] or "",
                (r["local_filmagem"] or "")[:120],
            ])

        catalogo = {
            "generos": genero_nomes,
            "campos": ["id", "titulo", "ano", "duracao", "nota", "votos", "mpa", "generos", "estudios", "diretores", "atores", "local"],
            "filmes": filmes_compact,
        }
        filmes_path = os.path.join(OUT_DIR, "filmes.json")
        with open(filmes_path, "w", encoding="utf-8") as f:
            json.dump(catalogo, f, ensure_ascii=False, separators=(",", ":"))
        print(f"   -> filmes.json salvo ({len(filmes_compact)} filmes, {os.path.getsize(filmes_path)/1024/1024:.2f} MB)")

    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    main()
