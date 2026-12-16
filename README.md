# FastAPI AI Engineering

FastAPI service for audio transcription and context-grounded text answers, with
Whisper, a Bengali-to-Banglish romanizer, and a private local Qwen model through
Ollama. Laravel can send text directly or upload audio; audio is transcribed before
answer generation.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Process health |
| GET | `/ready` | Transcription and configured model availability |
| POST | `/transcribe` | Audio to text |
| POST | `/answer` | Text or audio to answer; FastAPI retrieves company knowledge |

Requests use `multipart/form-data`, not raw JSON. All routes except `/health`
require a Bearer API key. Nginx can additionally restrict callers by IP.

See [API documentation and Laravel examples](README-answer.md) and import
[the Postman collection](samples/answer-api.postman_collection.json).
Use `language=en` or `auto` for English audio and `reply_language=en` or `auto`
for English answers.

## Configuration and deployment

1. Copy `.env.example` to `.env`. Generate two independent random API keys (for
   example, `openssl rand -hex 32`) and configure the allowed client IPs.
2. Provision the model directories under `models/`: CTranslate2 Whisper weights
   and the IndicXlit corpus/checkpoint layout expected by `romanizer/worker.py`.
   Model weights, recorded audio, and datasets are deliberately not stored in Git.
   `tools/convert-bengali-model.py` documents the Bengali Whisper conversion used
   by this deployment. Preserve upstream model/dataset licenses when downloading.
3. This deployment's Compose configuration expects an existing external Docker
   network named `nihan_ecommerce_app`. Create it if deploying standalone, or
   adjust the network name to match the Laravel application's network.
4. Run `docker compose up -d --build`. Ollama has no published host port and uses
   an internal network. Download the configured Qwen model using a temporary
   outbound network, then disconnect it; its persistent volume retains the model.
   The expected model manifest digest must match `OLLAMA_MODEL_DIGEST` in `.env`.
5. The API binds only to `127.0.0.1:8000`. Configure Nginx and TLS before exposing
   it publicly. `configure-nginx.py` is specific to the deployed domain, existing
   Let's Encrypt certificate paths, and `cloudflare-ranges.txt`; review these
   before using it on another host.

`deploy-answer.sh` and `rollback-answer.sh` are operational scripts for the
existing `/var/www/voice-service` installation, not generic first-install scripts.
The rollback script requires the pre-deployment backup on that server.

## Tests

```bash
docker compose exec -T transcriber python -m unittest discover -s tests -v
```

Tests mock speech models and the answer backend; they do not download weights or
establish inference quality. See [deployment measurements](DEPLOYMENT-REPORT.md)
for real-request observations and known language-quality limits.

## Files intentionally excluded

`.gitignore` excludes `.env` files, API credentials, private keys, model weights,
downloaded media, generated logs/results, Python caches, local environments,
ACME challenges, staging directories, and previous deployment backups.
The example environment files contain placeholders only.

The romanizer includes its upstream [IndicXlit license](romanizer/LICENSE.IndicXlit).

## SQLAlchemy and MVC

See [MVC-ARCHITECTURE.md](MVC-ARCHITECTURE.md) for application layers, environment configuration and Alembic migrations.
