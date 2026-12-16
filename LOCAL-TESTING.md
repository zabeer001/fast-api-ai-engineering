# Local model testing

This installation uses the local `fastapi-ollama-cpu:local` image, derived from the pinned runtime with unused GPU backends omitted to save disk. Keep this image when stopping the stack.

This setup uses Qwen3 1.7B, matching the VPS model digest, with an 8K context to limit laptop memory. It runs only on localhost, uses separate Docker volumes and generated local credentials, and does not connect to production or WhatsApp. Voice transcription is disabled.

Start:

```bash
docker compose --env-file .env.local -f compose.local.yaml up -d --build
docker compose --env-file .env.local -f compose.local.yaml exec ollama ollama pull qwen3:1.7b
docker compose --env-file .env.local -f compose.local.yaml exec api python memory_store.py
docker compose --env-file .env.local -f compose.local.yaml exec api python seed_knowledge.py
```

Test the raw model without application reply rules:

```bash
python3 samples/local_chat.py --raw
```

Compare against the current WhatsApp application flow:

```bash
python3 samples/local_chat.py
```

Every application test session has a fresh synthetic customer; messages within that session share saved metadata. Generated keys are in the ignored `.env.local` file. API docs: http://127.0.0.1:18000/docs. Ollama: http://127.0.0.1:11434. Voice requests return a controlled disabled response. Existing production Compose remains unchanged.

Stop without deleting model weights or local profiles:

```bash
docker compose --env-file .env.local -f compose.local.yaml down
```

The laptop has limited available memory. Raw inference may be slow or fail if other applications consume RAM. The local model has a hard memory cap; do not use these local settings for production deployment.

Database-backed HTTP history is available from the local FastAPI `/whatsapp/request-history` endpoint using its generated local API key after applying the SQL migrations. The dashboard implementation lives in Zaxcode; its migrations and frontend build need separate authorization.
