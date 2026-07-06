# THSS RAG Demo

Authenticated RAG chatbot for `www.thss.tsinghua.edu.cn`, backed by PostgreSQL and pgvector.

## Stack

- FastAPI web app with server-rendered login/chat pages
- PostgreSQL with pgvector for documents, chunks, vectors, and chat history
- Ethical crawler with robots.txt check and rate limiting
- Hybrid retrieval: pgvector vector search plus PostgreSQL keyword search
- OpenAI-compatible generation, with extractive fallback when no GPT55 API key is configured
- Default lightweight hash embeddings for quick setup; optional `requirements-ml.txt` enables `sentence-transformers`

## Local Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
docker compose --profile local up -d db
.venv/bin/python scripts/init_db.py
.venv/bin/python scripts/crawl.py --max-pages 30
.venv/bin/python scripts/index.py --limit 30
.venv/bin/uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/chat`.

For local transformer embeddings, install the optional ML dependencies and set `EMBEDDING_PROVIDER=sentence_transformers`:

```bash
.venv/bin/pip install -r requirements-ml.txt
```

## Model Provider

The app follows the provider variable names used by `insideTKE-will`:

```env
LLM_PROVIDER=openai_compatible
GPT55_PROXY_BASE_URL=https://api.wellau.com/v1
GPT55_PROXY_API_KEY=
GPT55_FINAL_ANSWER_MODEL=gpt-5.5
GPT55_REASONING_EFFORT=low

OPENAI_EMBEDDING_BASE_URL=https://api.openai.com/v1
OPENAI_EMBEDDING_API_KEY=
OPENAI_EMBEDDING_MODEL=text-embedding-3-large
```

Fill `GPT55_PROXY_API_KEY` to enable model-generated answers. If it is empty,
the app keeps using the extractive fallback. `OPENAI_EMBEDDING_*` is used only
when `EMBEDDING_PROVIDER=openai_compatible`; the current production `.env` keeps
`EMBEDDING_PROVIDER=hash`, so changing embedding credentials alone will not
rebuild or change the existing index.

## Production Notes

Target URL: `https://10.127.1.127:8443`

Login is temporarily disabled by default with `AUTH_ENABLED=false`. Set
`AUTH_ENABLED=true` to restore username/password protection.

Demo credentials when login is enabled:

```text
Username: demo
Password: RagDemo-2026
```

The target server uses an isolated PostgreSQL cluster for this app:

- Cluster: `16/ragdemo`
- Port: `55432`
- Bind address: `127.0.0.1`
- Data directory: `/data/postgresql/16/ragdemo`
- Database: `ragdemo_db`
- User: `ragdemo_user`
- Extensions: `vector`, `pg_trgm`

The existing PostgreSQL 17 main cluster remains on port `5432` and is not reused by this app.

The database was created with:

```bash
sudo pg_createcluster 16 ragdemo --port 55432 --datadir /data/postgresql/16/ragdemo --start
sudo -u postgres psql -p 55432 -d postgres -c "CREATE USER ragdemo_user WITH PASSWORD 'replace-with-strong-password';"
sudo -u postgres psql -p 55432 -d postgres -c "CREATE DATABASE ragdemo_db OWNER ragdemo_user;"
sudo -u postgres psql -p 55432 -d ragdemo_db -c "CREATE EXTENSION IF NOT EXISTS vector;"
sudo -u postgres psql -p 55432 -d ragdemo_db -c "CREATE EXTENSION IF NOT EXISTS pg_trgm;"
```

Set `DATABASE_URL` in `.env` to the isolated database:

```env
DATABASE_URL=postgresql+psycopg://ragdemo_user:<password>@127.0.0.1:55432/ragdemo_db
```

Create a self-signed certificate if needed:

```bash
mkdir -p deploy/certs
openssl req -x509 -newkey rsa:4096 -nodes \
  -keyout deploy/certs/server.key \
  -out deploy/certs/server.crt \
  -days 365 \
  -subj "/CN=10.127.1.127"
```

Deploy:

```bash
docker compose up -d --build app proxy
docker compose exec app python scripts/init_db.py
docker compose exec app python scripts/crawl.py
docker compose exec app python scripts/index.py
```

The current server uses a self-signed certificate with SAN entries for
`10.127.1.127`, `127.0.0.1`, and `localhost`. Browser users will need to accept
the certificate warning.

The app is also registered as a systemd service:

```bash
sudo systemctl status ragdemo.service
sudo systemctl restart ragdemo.service
```

Runtime ports:

- `8443`: public HTTPS Nginx reverse proxy
- `8000`: app loopback only, `127.0.0.1`
- `55432`: PostgreSQL loopback only, `127.0.0.1`

## Evaluation

```bash
.venv/bin/python scripts/eval_questions.py --retrieval-only 1000questions.md --top-k 5
```

The checked-in `1000questions.md` contains the first 50 visible questions from the challenge page.
