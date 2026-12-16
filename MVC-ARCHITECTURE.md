# FastAPI application structure

- `app/models/`: SQLAlchemy models mapped to the existing PostgreSQL tables, including JSONB and pgvector.
- `app/repositories/`: SQLAlchemy queries, scoped lookups, locking and idempotent writes.
- `app/services/`: customer memory, reply policy, knowledge retrieval, inference, enrichment and seeding.
- `app/controllers/`: FastAPI routes and HTTP validation.
- `app/schemas/`: Pydantic request/response contracts (the API representation layer).
- `app/core/config.py`: typed environment settings.
- `app/database/`: engine/session lifecycle and migration CLI.
- `app/middleware/`: authentication, body limits and request history.
- `app/main.py`: application assembly; `main.py` is a backwards-compatible entrypoint.

API URLs remain unchanged. The recommended startup target is `uvicorn app.main:app`. Historical root modules contain compatibility exports/CLI entrypoints rather than application SQL.

## Configuration

`Settings` reads `.env`, with actual environment variables taking precedence. Local Docker uses `.env.local` through Compose; production receives its existing `.env` values. SQLAlchemy reads `AI_DATABASE_URL`. Both `postgresql://...` and `postgresql+psycopg://...` are supported and use psycopg 3. Do not print or commit environment secrets.

## Database migrations

Run `python memory_store.py` or `alembic upgrade head` inside the API container. Both use Alembic. The initial revision adopts the existing idempotent schema without deleting customer data. Raw SQL is retained only as historical migration DDL; application reads and writes use SQLAlchemy repositories. A database session is scoped to a service operation, and failures roll back its transaction.

## Local verification

```bash
docker compose --env-file .env.local -f compose.local.yaml build api
docker compose --env-file .env.local -f compose.local.yaml run --rm --no-deps -e TEXT_ONLY=false api python -m unittest discover -s tests -v
docker compose --env-file .env.local -f compose.local.yaml run --rm --no-deps api python memory_store.py
docker compose --env-file .env.local -f compose.local.yaml up -d --no-deps api
```

Speech models are mocked in the unit suite; the local serving container remains text-only. Never run production migrations or deployment commands as part of local QA.
