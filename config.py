# =============================================================
# Configurações da aplicação
# Em produção (Render/Neon/Supabase), defina DATABASE_URL e SECRET_KEY
# nas variáveis de ambiente. Localmente, use um arquivo .env (veja .env.example).
# =============================================================
import os
from urllib.parse import urlparse

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def _normalizar_database_url(url):
    if not url:
        return None
    url = url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return url


DATABASE_URL = _normalizar_database_url(os.environ.get("DATABASE_URL"))

DB_CONFIG = {
    "host": os.environ.get("PGHOST", "127.0.0.1"),
    "port": os.environ.get("PGPORT", "5432"),
    "database": os.environ.get("PGDATABASE", "Filmes"),
    "user": os.environ.get("PGUSER", "postgres"),
    "password": os.environ.get("PGPASSWORD", ""),
}

if os.environ.get("PGSSLMODE"):
    DB_CONFIG["sslmode"] = os.environ["PGSSLMODE"]


def db_info_segura():
    """Retorna host/porta/banco/usuário sem expor a senha (para a tela de erro)."""
    if DATABASE_URL:
        p = urlparse(DATABASE_URL)
        return {
            "host": p.hostname or "?",
            "port": str(p.port or 5432),
            "database": (p.path or "").lstrip("/") or "?",
            "user": p.username or "?",
        }
    return {k: v for k, v in DB_CONFIG.items() if k != "password"}


# Quantas linhas aparecem por página nas listagens
ITENS_POR_PAGINA = int(os.environ.get("ITENS_POR_PAGINA", "25"))

# Chave usada pelo Flask para guardar as mensagens entre uma página e outra
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-trabalho-pratico-banco-de-dados-filmes")

