# Banco Filmes — Aplicação Web (Trabalho Prático de Banco de Dados)

Aplicação web em **Python + Flask + PostgreSQL (`psycopg2`)** para consultar, visualizar e manipular a base normalizada **IMDb Filmes (1960–2024)** do Trabalho Prático de Banco de Dados.

Permite cadastrar, editar e excluir registros nas **12 tabelas** do esquema, executar as **10 consultas do relatório** com parâmetros editáveis e rodar consultas `SELECT` no **Console SQL** (somente leitura), exibindo no rodapé de cada tela o SQL exato executado no PostgreSQL.

---

## 1. Como rodar localmente

### Pré-requisitos
- Python 3.10+ instalado
- PostgreSQL em execução com o banco `Filmes` criado (`sql/01_schema.sql`) e populado (`importacao/importar_dados.py`)

### Passos
1. Crie e ative o ambiente virtual:
   ```bash
   python -m venv venv
   # Linux/macOS:
   source venv/bin/activate
   # Windows (PowerShell):
   .\venv\Scripts\Activate.ps1
   ```
2. Instale as dependências:
   ```bash
   pip install -r requirements.txt
   ```
3. Configure as variáveis de conexão:
   ```bash
   cp .env.example .env
   ```
   Edite `.env` com seu usuário, senha e nome do banco PostgreSQL (ou defina `DATABASE_URL`).
4. Inicie a aplicação:
   ```bash
   python app.py
   ```
5. Acesse no navegador: `http://127.0.0.1:5000`

---

## 2. Publicação direta no GitHub Pages (100% estática, sem servidor)

A pasta `docs/` contém a **versão web interativa estática** pronta para o **GitHub Pages**, com os dados reais dos **33.600 filmes** e das **12 tabelas** já exportados do PostgreSQL (`docs/data/resumo.json` e `docs/data/filmes.json`).

### Como ativar no GitHub (2 passos)
1. Crie um repositório vazio em [github.com/new](https://github.com/new) chamado `filmes-web` e envie o projeto:
   ```bash
   git push -u origin main
   ```
   *(Ao pedir senha no HTTPS, cole um Personal Access Token gerado em GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic), marcando `repo`.)*
2. No repositório no GitHub, vá em **Settings → Pages**:
   - **Source**: `Deploy from a branch`
   - **Branch**: `main` · **Folder**: `/docs` → clique em **Save**

Em ~1 minuto o site estará no ar em `https://lucasdavi114.github.io/filmes-web/`.

Para atualizar os dados estáticos depois de alterar o PostgreSQL local, basta rodar:
```bash
python exportar_site_estatico.py
```

---

## 3. Publicação alternativa com backend dinâmico (GitHub + Neon + Render)

Se quiser também hospedar a versão completa com edição (CRUD) em tempo real via Flask + PostgreSQL:

### Passo 1 — Enviar o projeto para o GitHub
1. Crie um repositório vazio em [github.com/new](https://github.com/new) (por exemplo, `filmes-web`, sem inicializar com README).
2. Na pasta `filmes_web`, conecte e envie o repositório local:
   ```bash
   git remote add origin https://github.com/SEU_USUARIO/filmes-web.git
   git push -u origin main
   ```

### Passo 2 — Criar o banco PostgreSQL gratuito (Neon ou Supabase)
1. Crie uma conta gratuita no [Neon](https://neon.tech) (ou [Supabase](https://supabase.com)) e crie um novo projeto/banco PostgreSQL.
2. Copie a **Connection String** (`DATABASE_URL`, no formato `postgresql://usuario:senha@host/banco?sslmode=require`).
3. Crie as 12 tabelas rodando o conteúdo de `sql/01_schema.sql` no **SQL Editor** do Neon/Supabase (ou via `psql "$DATABASE_URL" -f sql/01_schema.sql`).
4. Opcionalmente, crie os índices de `sql/02_indices_opcionais.sql` para deixar buscas e junções mais rápidas.
5. Popule o banco a partir do seu computador usando o CSV original:
   ```bash
   DATABASE_URL="sua_connection_string_aqui" python importacao/importar_dados.py caminho/para/world_imdb_movies_top_movies_per_year.csv
   ```
   *(ou transfira um backup do seu banco local com `pg_dump` / `pg_restore`).*

### Passo 3 — Publicar o site no Render conectado ao GitHub
1. Crie uma conta gratuita no [Render](https://render.com) entrando com sua conta do GitHub.
2. Clique em **New + → Blueprint** (para usar o `render.yaml` automaticamente) ou **New + → Web Service** e selecione o repositório `filmes-web`.
3. Se usar **Web Service** manual, confira:
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120`
4. Em **Environment Variables**, adicione:
   - `DATABASE_URL`: a Connection String copiada no Passo 2
   - `SECRET_KEY`: uma chave secreta aleatória (gerada automaticamente no Blueprint)
   - `FLASK_DEBUG`: `0`
5. Clique em **Deploy**. Ao concluir, o Render gera a URL pública (ex.: `https://filmes-web.onrender.com`).

---

## 3. Funcionalidades por tela

| Tela | Tabelas | Operações |
| --- | --- | --- |
| **Painel** | Todas (12) | Mapa interativo das 12 tabelas com contagem de registros e ligações de chaves estrangeiras |
| **Filmes** | `Filme`, `Avaliacao`, `Pertence`, `Produz`, `Atua`, `Ator`, `Equipe_Producao` | Busca, filtros, ordenação, paginação, CRUD completo e gestão de todos os relacionamentos |
| **Avaliações** | `Avaliacao` | Listagem com filtro por nota e gráfico de distribuição |
| **Pessoas** | `Pessoa`, `Ator`, `Atua`, `Pessoa_Producao` | Busca, filtros por especialização, CRUD e gestão de papéis/participações |
| **Equipes de produção** | `Equipe_Producao`, `Faz_Parte` | CRUD de equipes e associação de membros com seus cargos |
| **Estúdios** | `Estudio`, `Produz` | Listagem ordenada por volume de filmes, CRUD e vínculo com obras |
| **Gêneros** | `Genero`, `Pertence` | Total de filmes, média de notas, CRUD e vínculo com obras |
| **Consultas do relatório** | Várias | 10 consultas da seção 3.3 com parâmetros editáveis, SQL exibido e tempo de execução |
| **Console SQL** | Todas | Execução de `SELECT`/`WITH`/`EXPLAIN`/`SHOW` em transação `READ ONLY` com timeout de 15 s |

---

## 4. Estrutura dos arquivos

```text
filmes_web/
├── app.py                  # Aplicação Flask, registro de blueprints e painel inicial
├── config.py               # Leitura de DATABASE_URL / variáveis de ambiente (.env)
├── db.py                   # Conexão PostgreSQL, consultas, transações e tratamento de erros
├── formatos.py             # Formatação numérica/datas e validação de formulários
├── requirements.txt        # Dependências Python (Flask, psycopg2-binary, gunicorn, python-dotenv)
├── Procfile                # Comando de inicialização para produção (gunicorn)
├── render.yaml             # Blueprint de deploy para o Render
├── .env.example            # Modelo de configuração de variáveis de ambiente
├── rotas/                  # Blueprints por entidade, consultas e API JSON
├── templates/              # Templates Jinja2
├── static/                 # CSS, JavaScript e fontes locais (licença OFL)
├── sql/
│   ├── 01_schema.sql                  # DDL das 12 tabelas
│   ├── 02_indices_opcionais.sql       # Índices opcionais nas chaves estrangeiras
│   └── 03_sincronizar_sequencias.sql  # Ajuste de sequências SERIAL
└── importacao/
    └── importar_dados.py   # Script de importação do CSV da base IMDb
```
