import os
import sys
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# 1. Configurações de conexão com o PostgreSQL
# Defina DATABASE_URL (ex.: Render, Neon, Supabase) ou PGHOST/PGPORT/PGDATABASE/PGUSER/PGPASSWORD
DATABASE_URL = os.environ.get("DATABASE_URL")
if DATABASE_URL and DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://"):]

DB_CONFIG = {
    "host": os.environ.get("PGHOST", "127.0.0.1"),
    "port": os.environ.get("PGPORT", "5432"),
    "database": os.environ.get("PGDATABASE", "Filmes"),
    "user": os.environ.get("PGUSER", "postgres"),
    "password": os.environ.get("PGPASSWORD", ""),
}

CSV_PATH = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("CSV_PATH", "world_imdb_movies_top_movies_per_year.csv")

def split_items(val):
    """Separa strings por vírgula, limpa espaços e ignora nulos."""
    if pd.isna(val) or not str(val).strip():
        return []
    return list(dict.fromkeys([x.strip() for x in str(val).split(",") if x.strip()]))

def main():
    print(f"Lendo arquivo CSV ({CSV_PATH})...")
    df = pd.read_csv(CSV_PATH)

    conn = psycopg2.connect(DATABASE_URL) if DATABASE_URL else psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    try:
        # =========================================================
        # ETAPA 1: Tabelas Independentes (Pessoa, Genero, Estudio)
        # =========================================================
        print("Extraindo entidades únicas (Pessoas, Gêneros, Estúdios)...")
        pessoas_set = set()
        generos_set = set()
        estudios_set = set()
        atores_set = set()
        prod_pessoas_set = set()

        for _, row in df.iterrows():
            for g in split_items(row["genre"]):
                generos_set.add(g)
            for e in split_items(row["production_company"]):
                estudios_set.add(e)
            for s in split_items(row["star"]):
                pessoas_set.add(s)
                atores_set.add(s)
            for d in split_items(row["director"]):
                pessoas_set.add(d)
                prod_pessoas_set.add((d, "Director"))
            for w in split_items(row["writer"]):
                pessoas_set.add(w)
                prod_pessoas_set.add((w, "Writer"))

        print(f"Inserindo {len(generos_set)} gêneros...")
        res_generos = execute_values(
            cur,
            "INSERT INTO Genero (nome_genero) VALUES %s RETURNING id_genero, nome_genero",
            [(g,) for g in sorted(generos_set)],
            page_size=5000,
            fetch=True
        )
        genero_map = {nome: id_g for id_g, nome in res_generos}

        print(f"Inserindo {len(estudios_set)} estúdios...")
        res_estudios = execute_values(
            cur,
            "INSERT INTO Estudio (nome_estudio) VALUES %s RETURNING id_estudio, nome_estudio",
            [(e,) for e in sorted(estudios_set)],
            page_size=5000,
            fetch=True
        )
        estudio_map = {nome: id_e for id_e, nome in res_estudios}

        print(f"Inserindo {len(pessoas_set)} pessoas...")
        res_pessoas = execute_values(
            cur,
            "INSERT INTO Pessoa (nome) VALUES %s RETURNING id_pessoa, nome",
            [(p,) for p in sorted(pessoas_set)],
            page_size=5000,
            fetch=True
        )
        pessoa_map = {nome: id_p for id_p, nome in res_pessoas}

        # =========================================================
        # ETAPA 2: Especializações (Ator e Pessoa_Producao)
        # =========================================================
        print(f"Inserindo {len(atores_set)} atores...")
        res_atores = execute_values(
            cur,
            "INSERT INTO Ator (id_pessoa) VALUES %s RETURNING id_ator, id_pessoa",
            [(pessoa_map[nome],) for nome in sorted(atores_set)],
            page_size=5000,
            fetch=True
        )
        id_pessoa_to_ator = {id_p: id_a for id_a, id_p in res_atores}
        ator_map = {nome: id_pessoa_to_ator[pessoa_map[nome]] for nome in atores_set}

        print(f"Inserindo {len(prod_pessoas_set)} registros em Pessoa_Producao...")
        prod_rows = [(pessoa_map[nome], cargo) for nome, cargo in sorted(prod_pessoas_set)]
        res_prod = execute_values(
            cur,
            "INSERT INTO Pessoa_Producao (id_pessoa, cargo) VALUES %s RETURNING id_pessoa_producao, id_pessoa, cargo",
            prod_rows,
            page_size=5000,
            fetch=True
        )
        id_pessoa_to_nome = {v: k for k, v in pessoa_map.items()}
        pessoaprod_map = {
            (id_pessoa_to_nome[id_p], cargo): id_pp
            for id_pp, id_p, cargo in res_prod
        }

        # =========================================================
        # ETAPA 3: Equipe_Producao, Filme e Avaliacao
        # =========================================================
        print("Preparando Equipes de Produção, Filmes e Avaliações...")
        equipes_unicas = {}
        filmes_equipe_keys = []

        for _, row in df.iterrows():
            membros = []
            for d in split_items(row["director"]):
                membros.append((d, "Director"))
            for w in split_items(row["writer"]):
                membros.append((w, "Writer"))
            
            chave_equipe = tuple(sorted(set(membros)))
            filmes_equipe_keys.append(chave_equipe if chave_equipe else None)
            if chave_equipe and chave_equipe not in equipes_unicas:
                equipes_unicas[chave_equipe] = None

        print(f"Inserindo {len(equipes_unicas)} equipes de produção...")
        chaves_ordenadas = list(equipes_unicas.keys())
        equipes_valores = []
        for idx, chave in enumerate(chaves_ordenadas, start=1):
            nomes_preview = ", ".join([m[0] for m in chave[:2]])
            if len(chave) > 2:
                nomes_preview += f" (+{len(chave) - 2})"
            equipes_valores.append((f"Equipe #{idx} ({nomes_preview})",))

        res_equipes = execute_values(
            cur,
            "INSERT INTO Equipe_Producao (nome_equipe) VALUES %s RETURNING id_producao",
            equipes_valores,
            page_size=5000,
            fetch=True
        )
        ids_producao = [r[0] for r in res_equipes]
        for chave, id_prod in zip(chaves_ordenadas, ids_producao):
            equipes_unicas[chave] = id_prod

        print("Inserindo relacionamentos em Faz_Parte...")
        faz_parte_rows = []
        for chave, id_prod in equipes_unicas.items():
            for membro in chave:
                id_pp = pessoaprod_map[membro]
                faz_parte_rows.append((id_pp, id_prod))

        execute_values(
            cur,
            "INSERT INTO Faz_Parte (id_pessoa_producao, id_producao) VALUES %s",
            faz_parte_rows,
            page_size=5000
        )

        print(f"Inserindo {len(df)} filmes e avaliações...")
        filmes_rows = []
        avaliacoes_rows = []

        for idx, row in df.iterrows():
            id_filme = str(row["id"]).strip()
            titulo = str(row["title"]).strip()
            ano = int(row["year"]) if pd.notna(row["year"]) else None
            duracao = str(row["duration"]).strip() if pd.notna(row["duration"]) else None
            local = str(row["filming_location"]).strip() if pd.notna(row["filming_location"]) else None
            orcamento = float(row["budget"]) if pd.notna(row["budget"]) else None
            
            chave_eq = filmes_equipe_keys[idx]
            id_prod = equipes_unicas[chave_eq] if chave_eq else None

            filmes_rows.append((id_filme, titulo, ano, duracao, local, None, orcamento, id_prod))

            if pd.notna(row["rating_imdb"]):
                nota = float(row["rating_imdb"])
                votos = int(row["vote"]) if pd.notna(row["vote"]) else 0
                mpa = str(row["rating_mpa"]).strip() if pd.notna(row["rating_mpa"]) else "N/A"
                comentario = f"Votos IMDb: {votos} | Classificação: {mpa}"
                avaliacoes_rows.append((nota, comentario, id_filme))

        execute_values(
            cur,
            """
            INSERT INTO Filme (
                id_filme, titulo_filme, ano_lancamento, duracao, 
                local_filmagem, sinopse, orcamento, id_producao
            ) VALUES %s
            """,
            filmes_rows,
            page_size=5000
        )

        execute_values(
            cur,
            "INSERT INTO Avaliacao (nota, comentario, id_filme) VALUES %s",
            avaliacoes_rows,
            page_size=5000
        )

        # =========================================================
        # ETAPA 4: Demais Tabelas Associativas (Atua, Produz, Pertence)
        # =========================================================
        print("Preparando tabelas associativas (Atua, Produz, Pertence)...")
        atua_rows = set()
        produz_rows = set()
        pertence_rows = set()

        for _, row in df.iterrows():
            id_filme = str(row["id"]).strip()

            for s in split_items(row["star"]):
                atua_rows.add((ator_map[s], id_filme))

            for e in split_items(row["production_company"]):
                produz_rows.add((id_filme, estudio_map[e]))

            for g in split_items(row["genre"]):
                pertence_rows.add((id_filme, genero_map[g]))

        print(f"Inserindo {len(atua_rows)} registros em Atua...")
        execute_values(cur, "INSERT INTO Atua (id_ator, id_filme) VALUES %s", list(atua_rows), page_size=5000)

        print(f"Inserindo {len(produz_rows)} registros em Produz...")
        execute_values(cur, "INSERT INTO Produz (id_filme, id_estudio) VALUES %s", list(produz_rows), page_size=5000)

        print(f"Inserindo {len(pertence_rows)} registros em Pertence...")
        execute_values(cur, "INSERT INTO Pertence (id_filme, id_genero) VALUES %s", list(pertence_rows), page_size=5000)

        conn.commit()
        print("\nImportação concluída com sucesso!")

    except Exception as e:
        conn.rollback()
        print(f"\nErro durante a importação (rollback executado): {e}")
    finally:
        cur.close()
        conn.close()

if __name__ == "__main__":
    main()