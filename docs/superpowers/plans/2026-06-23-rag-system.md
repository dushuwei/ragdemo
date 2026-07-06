# RAG System Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and deploy an authenticated RAG chatbot for `www.thss.tsinghua.edu.cn`, backed by PostgreSQL plus pgvector, with citation-backed answers for Chinese and English questions.

**Architecture:** Use a Python/FastAPI monolith with server-rendered static UI for speed and a modular internal layout: crawler, parser, chunker, embedder, retriever, generator, API, and deployment scripts. PostgreSQL stores documents, chunks, crawl metadata, chat sessions, and pgvector embeddings; the API retrieves candidate chunks by hybrid search and generates final answers with source citations.

**Tech Stack:** Python 3.11+, FastAPI, Jinja2/static HTML, PostgreSQL 15/16, pgvector, SQLAlchemy/psycopg, Alembic, httpx, BeautifulSoup/lxml, sentence-transformers or OpenAI-compatible embeddings, OpenAI-compatible chat API, pytest, Docker Compose for the app/proxy, nginx/Caddy TLS on `10.127.1.127:8443`.

---

## Inputs And Assumptions

- `demo.md` is the primary specification.
- `1000questions.md` is an evaluation sample. The local file contains only 50 visible questions despite the title saying 1000 questions.
- The answer corpus must come from the live target website, not from the question file.
- PostgreSQL and pgvector are required.
- PostgreSQL is already installed on the target server. Use an isolated database user, database name, and port that do not conflict with the existing PostgreSQL instance.
- The deployed app must be protected by username/password authentication.
- Raw crawled corpus must not be republished publicly; only snippets/citations appear in answers.
- Secrets are provided through environment variables and never committed.

## File Structure

- Create `README.md`: setup, architecture, commands, deployment, credentials instructions.
- Create `LICENSE`: MIT license.
- Create `.env.example`: configuration template without secrets.
- Create `requirements.txt`: Python dependencies.
- Create `docker-compose.yml`: local development PostgreSQL plus app service, and production app/proxy services that connect to the existing isolated PostgreSQL instance.
- Create `Dockerfile`: production app image.
- Create `alembic.ini`, `migrations/env.py`, `migrations/versions/0001_initial.py`: database schema.
- Create `app/main.py`: FastAPI app factory, routes, static mounting.
- Create `app/config.py`: environment parsing and validation.
- Create `app/db.py`: database engine/session helpers.
- Create `app/models.py`: SQLAlchemy models.
- Create `app/auth.py`: login, logout, session cookie helpers.
- Create `app/templates/login.html`: login page.
- Create `app/templates/chat.html`: chat UI.
- Create `app/static/app.css`: responsive UI styling.
- Create `app/static/chat.js`: browser chat behavior.
- Create `app/crawler/robots.py`: robots.txt and crawl-delay checks.
- Create `app/crawler/sitemap.py`: seed URL discovery and fallback list traversal.
- Create `app/crawler/fetch.py`: polite HTTP fetcher with rate limits and retries.
- Create `app/crawler/parse.py`: article/list page extraction.
- Create `app/crawler/pipeline.py`: crawl orchestration and DB persistence.
- Create `app/rag/chunking.py`: Chinese-friendly chunk generation.
- Create `app/rag/embeddings.py`: embedding provider abstraction.
- Create `app/rag/indexer.py`: chunk embedding and upsert pipeline.
- Create `app/rag/retriever.py`: pgvector plus keyword retrieval.
- Create `app/rag/generator.py`: prompt assembly and answer generation.
- Create `app/rag/service.py`: end-to-end chat/RAG service.
- Create `scripts/init_db.py`: create extensions and run migrations.
- Create `scripts/crawl.py`: crawl target website.
- Create `scripts/index.py`: chunk and embed documents.
- Create `scripts/eval_questions.py`: run sample questions and save report.
- Create `tests/test_chunking.py`: chunking tests.
- Create `tests/test_parser.py`: parser tests using fixture HTML.
- Create `tests/test_retriever.py`: retrieval tests with small seeded corpus.
- Create `tests/test_auth.py`: auth route tests.
- Create `tests/test_chat_api.py`: chat endpoint tests with fake retriever/generator.

## Task 1: Project Skeleton And Configuration

**Files:**
- Create: `requirements.txt`
- Create: `.env.example`
- Create: `app/config.py`
- Create: `app/__init__.py`
- Create: `README.md`
- Create: `LICENSE`

- [ ] **Step 1: Add dependencies**

Create `requirements.txt`:

```txt
fastapi==0.115.6
uvicorn[standard]==0.34.0
jinja2==3.1.5
python-multipart==0.0.20
itsdangerous==2.2.0
sqlalchemy==2.0.36
psycopg[binary,pool]==3.2.3
alembic==1.14.0
pgvector==0.3.6
httpx==0.28.1
beautifulsoup4==4.12.3
lxml==5.3.0
readability-lxml==0.8.1
sentence-transformers==3.3.1
openai==1.59.6
tenacity==9.0.0
pydantic-settings==2.7.1
pytest==8.3.4
pytest-asyncio==0.25.0
ruff==0.8.4
```

- [ ] **Step 2: Add environment template**

Create `.env.example`:

```env
APP_ENV=local
APP_BASE_URL=https://10.127.1.127:8443
SESSION_SECRET=change-me
AUTH_USERNAME=demo
AUTH_PASSWORD=change-me

DATABASE_URL=postgresql+psycopg://ragdemo_user:change-me@127.0.0.1:55432/ragdemo_db

TARGET_SITE=https://www.thss.tsinghua.edu.cn
CRAWL_USER_AGENT=ragdemo-interview-bot/1.0 contact@example.com
CRAWL_RATE_LIMIT_SECONDS=0.75
CRAWL_MAX_PAGES=1200

EMBEDDING_PROVIDER=sentence_transformers
EMBEDDING_MODEL=BAAI/bge-m3
EMBEDDING_DIM=1024

LLM_PROVIDER=openai_compatible
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=
LLM_MODEL=gpt-4o-mini
```

- [ ] **Step 3: Implement settings**

Create `app/config.py`:

```python
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "local"
    app_base_url: str = "http://localhost:8000"
    session_secret: str = Field(min_length=16)
    auth_username: str = "demo"
    auth_password: str = Field(min_length=8)

    database_url: str

    target_site: str = "https://www.thss.tsinghua.edu.cn"
    crawl_user_agent: str = "ragdemo-interview-bot/1.0"
    crawl_rate_limit_seconds: float = 0.75
    crawl_max_pages: int = 1200

    embedding_provider: str = "sentence_transformers"
    embedding_model: str = "BAAI/bge-m3"
    embedding_dim: int = 1024

    llm_provider: str = "openai_compatible"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 4: Verify config loads with missing secrets rejected**

Run:

```bash
python -c "from app.config import get_settings; get_settings()"
```

Expected: fails until `.env` is created with `SESSION_SECRET`, `AUTH_PASSWORD`, and `DATABASE_URL`.

## Task 2: Database Schema

**Files:**
- Create: `app/db.py`
- Create: `app/models.py`
- Create: `alembic.ini`
- Create: `migrations/env.py`
- Create: `migrations/versions/0001_initial.py`
- Create: `scripts/init_db.py`
- Create: `docker-compose.yml`

Production database isolation:

- Do not reuse the existing production PostgreSQL application database.
- Create a dedicated database, for example `ragdemo_db`.
- Create a dedicated user, for example `ragdemo_user`.
- Bind or expose the RAG database connection on a separate PostgreSQL port, for example `55432`, if the installed instance is configured to run multiple clusters/listeners.
- Keep `DATABASE_URL` pointed at the isolated database and port.

- [ ] **Step 1: Define schema**

Tables:

- `documents`: one row per article/page with `url`, `title`, `category`, `published_date`, `summary`, `content`, `content_hash`, `crawled_at`.
- `chunks`: one row per chunk with `document_id`, `chunk_index`, `text`, `token_estimate`, `embedding vector(1024)`, `tsv`.
- `chat_sessions`: anonymous server-side session id, creation timestamp.
- `chat_messages`: session id, role, content, citations JSON, timestamps.

Indexes:

- Unique `documents.url`.
- Unique `(document_id, chunk_index)`.
- HNSW or IVFFLAT vector index on `chunks.embedding`.
- GIN full-text index on `chunks.tsv`.

- [ ] **Step 2: Add pgvector migration**

Migration must execute:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

- [ ] **Step 3: Create isolated production database**

Run on the target server, using the dedicated RAG PostgreSQL port. The example uses `55432`; replace it only if the installed isolated RAG database listener uses a different non-conflicting port:

```bash
sudo -u postgres psql -p 55432 -c "CREATE USER ragdemo_user WITH PASSWORD 'replace-with-strong-password';"
sudo -u postgres psql -p 55432 -c "CREATE DATABASE ragdemo_db OWNER ragdemo_user;"
sudo -u postgres psql -p 55432 -d ragdemo_db -c "CREATE EXTENSION IF NOT EXISTS vector;"
sudo -u postgres psql -p 55432 -d ragdemo_db -c "CREATE EXTENSION IF NOT EXISTS pg_trgm;"
```

Expected: `ragdemo_user`, `ragdemo_db`, and port `55432` exist separately from all existing users/databases/ports. Use the same dedicated port in these commands and `DATABASE_URL`.

- [ ] **Step 4: Verify local development database startup**

Run:

```bash
docker compose up -d db
python scripts/init_db.py
```

Expected: database starts, extensions exist, and all tables are created.

## Task 3: Ethical Full-Site Crawler

**Files:**
- Create: `app/crawler/robots.py`
- Create: `app/crawler/sitemap.py`
- Create: `app/crawler/fetch.py`
- Create: `app/crawler/parse.py`
- Create: `app/crawler/pipeline.py`
- Create: `scripts/crawl.py`
- Create: `tests/test_parser.py`

- [ ] **Step 1: Write parser tests**

Test that article HTML extraction returns:

- title
- publication date
- category
- body text with navigation/footer removed
- image URLs if present
- canonical source URL

- [ ] **Step 2: Implement parser**

Parsing rules:

- Prefer semantic article containers and known THSS content areas.
- Fall back to `readability-lxml` when exact selectors fail.
- Normalize whitespace.
- Preserve Chinese punctuation.
- Drop pages with less than 80 body characters unless they are faculty/profile pages.

- [ ] **Step 3: Implement URL discovery**

Discovery strategy:

- Fetch `robots.txt` and sitemap URLs if available.
- Traverse same-host links from the homepage.
- Prioritize list pages for `新闻动态`, `学生动态`, `学院风采`, `科研成果`, `招聘信息`.
- Stop at `CRAWL_MAX_PAGES`.

- [ ] **Step 4: Implement polite fetcher**

Fetcher requirements:

- User-Agent from `.env`.
- Respect robots disallow rules.
- Limit to roughly 1-2 requests per second.
- Retry transient `429`, `500`, `502`, `503`, `504`.
- Store failed URLs with reason in logs.

- [ ] **Step 5: Persist documents**

Upsert by URL and content hash. Re-crawling should update changed pages and skip unchanged pages.

- [ ] **Step 6: Verify crawl**

Run:

```bash
python scripts/crawl.py --max-pages 30
```

Expected: at least 20 valid pages saved locally, no off-site URLs stored, parser tests pass.

## Task 4: Chunking And Embeddings

**Files:**
- Create: `app/rag/chunking.py`
- Create: `app/rag/embeddings.py`
- Create: `app/rag/indexer.py`
- Create: `scripts/index.py`
- Create: `tests/test_chunking.py`

- [ ] **Step 1: Write chunking tests**

Coverage:

- Chinese text is split on paragraph and punctuation boundaries.
- Chunk size targets 500-900 Chinese characters.
- Overlap is 80-120 characters.
- Title/date/category metadata is prepended to every chunk.
- Empty or duplicate chunks are removed.

- [ ] **Step 2: Implement chunker**

Chunk format:

```text
标题: <title>
栏目: <category>
日期: <published_date>
正文:
<chunk text>
```

- [ ] **Step 3: Implement embeddings provider**

Default provider:

- `sentence-transformers` model `BAAI/bge-m3`.
- Normalize embeddings before storage.
- Batch embedding to avoid memory spikes.

Fallback provider:

- OpenAI-compatible embeddings if `EMBEDDING_PROVIDER=openai_compatible`.

- [ ] **Step 4: Implement indexer**

Indexing behavior:

- Delete old chunks for changed documents.
- Insert new chunks with embeddings.
- Commit in small batches.
- Print count of documents, chunks, and skipped unchanged documents.

- [ ] **Step 5: Verify indexing**

Run:

```bash
python scripts/index.py --limit 10
```

Expected: chunks are stored with non-null vectors and vector dimension matches `EMBEDDING_DIM`.

## Task 5: Retrieval

**Files:**
- Create: `app/rag/retriever.py`
- Create: `tests/test_retriever.py`

- [ ] **Step 1: Seed retrieval test data**

Create three small test documents:

- one about a known date
- one about an award
- one unrelated document

Embed with deterministic fake vectors for unit tests.

- [ ] **Step 2: Implement hybrid retrieval**

Retrieval strategy:

- Embed query.
- Vector search top 30.
- Keyword search top 30 using PostgreSQL full-text/trigram.
- Merge by reciprocal rank fusion.
- Return top 6 chunks grouped by document.

- [ ] **Step 3: Add source metadata**

Each retrieval result must include:

- title
- URL
- category
- date
- chunk text
- relevance score

- [ ] **Step 4: Verify retrieval quality against sample questions**

Run:

```bash
python scripts/eval_questions.py --retrieval-only 1000questions.md
```

Expected: for title-based questions in the first 50 sample questions, the matching article title appears in top 5 when the page exists in the crawled corpus.

## Task 6: Generation And Citation Policy

**Files:**
- Create: `app/rag/generator.py`
- Create: `app/rag/service.py`
- Create: `tests/test_chat_api.py`

- [ ] **Step 1: Build answer prompt**

Prompt requirements:

- Answer in the same language as the user's question unless the user asks otherwise.
- Use only retrieved context.
- If context is insufficient, say that the indexed corpus does not contain enough evidence.
- Include concise citations with article title and URL.
- Prefer exact dates, names, awards, organizations, counts, and locations when asked.

- [ ] **Step 2: Implement generator**

Use OpenAI-compatible chat completions:

- Low temperature, `temperature=0.1`.
- Context block with numbered sources.
- Output JSON-compatible structure internally: `answer`, `citations`.

- [ ] **Step 3: Add no-evidence behavior**

If retrieval score is below threshold or no chunks are returned, skip LLM generation and answer:

```text
当前索引语料中没有找到足够证据回答该问题。
```

- [ ] **Step 4: Verify chat service with fake LLM**

Run:

```bash
pytest tests/test_chat_api.py -v
```

Expected: API returns answer text plus citations, and refuses unsupported questions without citations.

## Task 7: Authentication And Web UI

**Files:**
- Create: `app/auth.py`
- Create: `app/main.py`
- Create: `app/templates/login.html`
- Create: `app/templates/chat.html`
- Create: `app/static/app.css`
- Create: `app/static/chat.js`
- Create: `tests/test_auth.py`

- [ ] **Step 1: Implement login**

Authentication behavior:

- `GET /login` renders login page.
- `POST /login` validates `AUTH_USERNAME` and `AUTH_PASSWORD`.
- Successful login creates signed session cookie.
- Failed login returns HTTP 401 and a visible error.
- `POST /logout` clears cookie.
- All chat routes redirect unauthenticated users to `/login`.

- [ ] **Step 2: Implement chat UI**

UI requirements:

- Message history in the browser.
- Input box with submit button.
- Loading state.
- Answer citations rendered as clickable links.
- Works on desktop and mobile.

- [ ] **Step 3: Implement API**

Routes:

- `GET /` redirects to `/chat`.
- `GET /chat` renders chat page.
- `POST /api/chat` accepts `{ "message": "..." }`.
- `GET /healthz` returns status without exposing secrets.

- [ ] **Step 4: Verify auth**

Run:

```bash
pytest tests/test_auth.py -v
```

Expected: unauthenticated chat access redirects, valid login succeeds, invalid login fails.

## Task 8: Evaluation Script

**Files:**
- Create: `scripts/eval_questions.py`
- Create: `reports/.gitkeep`

- [ ] **Step 1: Parse sample questions**

Parse `1000questions.md` entries by:

- question number
- Chinese question
- English question
- category
- expected date from visible metadata when applicable
- article title inside Chinese quotes

- [ ] **Step 2: Run retrieval and optional generation**

Modes:

- `--retrieval-only`: report whether expected title is in top K.
- `--generate`: call chat service and save answer/citations.

- [ ] **Step 3: Save report**

Write `reports/eval-sample.jsonl` with one record per question:

```json
{"id":1,"category":"Date","question":"...","top_titles":["..."],"answer":"...","citations":["..."]}
```

- [ ] **Step 4: Verify on sample**

Run:

```bash
python scripts/eval_questions.py --retrieval-only 1000questions.md --top-k 5
```

Expected: report file is created and title-hit rate is printed.

## Task 9: Deployment

**Files:**
- Create: `Dockerfile`
- Create: `docker-compose.yml`
- Create: `deploy/nginx.conf`
- Create: `deploy/systemd/ragdemo.service`
- Modify: `README.md`

- [ ] **Step 1: Build Docker image**

`Dockerfile` must:

- install dependencies
- copy source
- run as non-root user
- expose app port `8000`
- start `uvicorn app.main:app --host 0.0.0.0 --port 8000`

- [ ] **Step 2: Configure production compose**

Services:

- `app`: FastAPI service with `.env`, connecting to the existing isolated PostgreSQL database through `DATABASE_URL`.
- `proxy`: nginx or Caddy terminating HTTPS on `8443`.

Do not start a production PostgreSQL container unless the installed database is unavailable. The target server already has PostgreSQL installed, and this project must use its own isolated user/database/port instead of sharing existing application credentials.

- [ ] **Step 3: Deploy on target server**

Commands:

```bash
ssh root@10.127.1.127
cd /opt/ragdemo
docker compose up -d --build
docker compose exec app python scripts/init_db.py
docker compose exec app python scripts/crawl.py
docker compose exec app python scripts/index.py
```

- [ ] **Step 4: Verify public access**

Run from another machine:

```bash
curl -k -I https://10.127.1.127:8443/login
curl -k https://10.127.1.127:8443/healthz
```

Expected: login returns `200`, health returns JSON, `/chat` requires login.

## Task 10: Final Documentation And Submission Package

**Files:**
- Modify: `README.md`
- Create: `docs/architecture.md`
- Create: `docs/submission.md`

- [ ] **Step 1: Document architecture**

Include:

- crawler flow
- DB schema
- chunking and embedding strategy
- retrieval flow
- generation and citation policy
- deployment topology

- [ ] **Step 2: Document setup**

Include exact commands:

```bash
cp .env.example .env
docker compose up -d db
python scripts/init_db.py
python scripts/crawl.py
python scripts/index.py
uvicorn app.main:app --reload
```

- [ ] **Step 3: Document submission info**

Create `docs/submission.md` template:

```md
# Submission

Name:
Contact:
URL: https://10.127.1.127:8443
Username:
Password:
GitHub:
Tech stack:
Known limitations:
```

- [ ] **Step 4: Run final verification**

Run:

```bash
ruff check .
pytest -q
python scripts/eval_questions.py --retrieval-only 1000questions.md --top-k 5
curl -k -I https://10.127.1.127:8443/login
```

Expected: lint passes, tests pass, evaluation report exists, deployed login is reachable.

## Risk Controls

- If the target site blocks crawling, lower request rate and seed crawl from sitemap/list pages only.
- If local embedding model is too slow on the server, switch `.env` to OpenAI-compatible embeddings without changing the database or retriever API.
- If HTTPS certificate setup is constrained by IP-only access, use a self-signed certificate and document `curl -k` verification; browser users can proceed through the certificate warning.
- If the full crawl takes too long, prioritize the five required columns and crawl newest plus archive pagination first.
- If LLM API is unavailable, retrieval-only answers can still return extracted snippets with citations, but final submission should use the configured LLM for answer synthesis.

## Execution Order

1. Project skeleton and config.
2. Database schema and local PostgreSQL.
3. Parser tests and crawler.
4. Chunking, embeddings, and indexing.
5. Hybrid retrieval.
6. Generation and citation policy.
7. Authenticated UI.
8. Evaluation script.
9. Deployment.
10. Documentation and final verification.
