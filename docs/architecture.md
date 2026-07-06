# Architecture

## Flow

1. `scripts/crawl.py` discovers same-host URLs, respects `robots.txt`, fetches pages politely, parses article text, and upserts documents.
2. `scripts/index.py` chunks documents, embeds chunks, and stores vectors in PostgreSQL/pgvector.
3. `/api/chat` embeds the query, runs vector and keyword retrieval, merges results with reciprocal rank fusion, and generates an answer with citations.
4. `/login` protects the chat UI with a signed cookie.

## Database

- `documents`: source pages and article metadata
- `chunks`: chunk text, token estimate, `vector(1024)`, and `tsvector`
- `chat_sessions`, `chat_messages`: optional chat persistence schema

Production database isolation:

- PostgreSQL cluster `16/ragdemo`
- Port `55432`
- Database `ragdemo_db`
- User `ragdemo_user`
- Existing PostgreSQL 17 cluster on `5432` is left untouched.

## Retrieval

Retrieval combines pgvector cosine search and PostgreSQL keyword matching. Results are merged by document using reciprocal rank fusion, then passed to the generator with source URLs.
