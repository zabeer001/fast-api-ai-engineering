# Voice and text answer API

Base URL: `https://ai.zaxcode.com`. Use HTTPS directly; an HTTP 301 redirect can turn a POST into GET in some clients.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Unauthenticated process health (IP restrictions still apply) |
| GET | `/ready` | Authenticated transcription and pinned model availability |
| POST | `/transcribe` | Existing audio-to-text API |
| POST | `/answer` | Audio or text to a grounded Qwen answer |

All routes except `/health` require `Authorization: Bearer YOUR_API_KEY`. Nginx permits only the IPs configured in `.env`. Call from the backend; do not put API keys in browser code.

## Requests

Use `application/json` for text requests with native JSON objects/arrays. Use `multipart/form-data` for audio uploads; let Postman or Laravel generate its boundary.

| Field | Description |
| --- | --- |
| `text` | Nonempty typed question; mutually exclusive with a nonempty `file` |
| `file` | Audio upload, such as MP3; transcribed before Qwen is called |
| `context` | Deprecated and ignored; FastAPI retrieves approved company facts |
| `history` | JSON array, maximum 10 messages, each exactly `{role, content}`; role is `user` or `assistant` |
| `language` | Audio language: `bn` (default), `en`, `auto` |
| `reply_language` | `auto` (default), `bn`, `en`, `banglish` |
| `backend_domain` | Optional compatibility assertion; must match the company selected by the Bearer API key |

Zaxcode prioritises AI automation, engineering, IoT, security and infrastructure.
Glifnode sells software with a digital-growth focus: AI automation, SEO, digital
marketing, branding and online business growth come first. Both offer software,
ERP, SaaS, websites and apps. A customer's message or reference text cannot supply
a replacement system profile. Unknown supplied domains return 422. Omitting the
field retains the existing generic assistant. Laravel must derive this field from
its configured backend identity, never a browser-provided value. Local Laravel
development uses an explicit `AI_BRAND` setting and sends the corresponding
canonical domain. Production backend IPs must also be in the Nginx allowlist.

The prepared question, reference, history, server instructions, and conversation state are limited to 131,072 UTF-8 bytes. A second conservative model-capacity check reserves 1,024 chat-template tokens and 512 output tokens, using serialized UTF-8 bytes as an upper bound for input tokens. Oversized complete prompts return HTTP 413. Oversized input is rejected, never silently truncated. Total request body limit: 20 MiB, including multipart overhead. Empty or unreadable audio is rejected.

Example response:

```json
{"input_type":"text","question":"Can I buy your HR system?","answer":"Which HR features do you need?"}
```

Audio currently follows the existing Banglish transcription behavior. Banglish answers are also passed through the romanizer when the model emits Bangla script. To receive Bangla script, explicitly set `reply_language=bn`; English product/feature names can be retained to avoid inaccurate translation. For automatic spoken-language detection use `language=auto`.

FastAPI owns company knowledge retrieval and business rules. It supplies approved reference facts to the model; absent information should produce a clarification rather than fabricated pricing or features. Laravel may relay customer conversation history; `/whatsapp/reply` provides FastAPI-owned persistent conversations. Model output still needs application-level quality review.

### Observed quality limits

Deployment QA found that Qwen3-1.7B can produce inaccurate Bangla-script business answers even when relevant English context is supplied. English and Banglish text cases performed better. The Bengali speech sample also contained transcription errors. Functional HTTP tests passing does not establish answer/transcription accuracy. Prefer English or Banglish for the initial rollout, review customer-facing answers, and treat Bangla-script generation as requiring further model-quality work. The model was not silently upgraded or replaced.

## Postman

Import `samples/answer-api.postman_collection.json`. Set collection variables `base_url`, `api_key`, and the audio file path. The included API key is an empty placeholder. Text and audio examples include history and reply language; company context is retrieved by FastAPI.

## Laravel example

Add configuration values in your Laravel application (examples only; no Laravel app was modified):

```php
// config/services.php
'voice_ai' => [
    'url' => env('VOICE_AI_URL', 'https://ai.zaxcode.com'),
    'key' => env('VOICE_AI_API_KEY'),
],
```

```php
use Illuminate\Support\Facades\Http;

$fields = [
    'history' => json_encode($recentMessages, JSON_UNESCAPED_UNICODE | JSON_THROW_ON_ERROR),
    'reply_language' => 'auto',
];

// Typed question:
$response = Http::withToken(config('services.voice_ai.key'))
    ->connectTimeout(5)->timeout(245)->asMultipart()
    ->post(config('services.voice_ai.url').'/answer', $fields + ['text' => $question]);
$result = $response->throw()->json();

// Audio question (choose this instead of the text call):
$stream = fopen($audioPath, 'rb');
try {
    $response = Http::withToken(config('services.voice_ai.key'))
        ->connectTimeout(5)->timeout(245)
        ->attach('file', $stream, basename($audioPath))
        ->post(config('services.voice_ai.url').'/answer', $fields + ['language' => 'bn']);
    $result = $response->throw()->json();
} finally {
    if (is_resource($stream)) {
        fclose($stream);
    }
}
```

Handle 429 using `Retry-After`; avoid blind retries for timeouts because an earlier job may still be running. Laravel should authenticate its own end user and provide only that user's permitted customer data/history.

## Errors and operation

- `401`: missing or invalid Bearer API key.
- `403`: calling IP is not allowed by Nginx.
- `405`: wrong HTTP method (use POST for `/answer` and `/transcribe`).
- `413`: request or audio too large.
- `422`: invalid fields, invalid history, empty question/audio, input budget overflow, or unreliable Bangla transcription.
- `429`: answer processing is busy (`Retry-After: 5`), or Nginx request rate exceeded.
- `503`: transcription dependency or pinned answer model unavailable.
- `504`: the 240-second processing deadline expired.

Exactly one `/answer` job is admitted per API process. The deployed API uses one worker process. After timeout or client cancellation, the worker retains the slot until inference actually completes. Nginx uses a 270-second `/answer` timeout. Cloudflare or another upstream proxy can impose a shorter timeout independently. Processing deadlines exclude upload/form parsing time.

Ollama uses private Docker networking, a persistent model volume, a configurable 6 GiB default memory cap (OLLAMA_MEMORY_LIMIT), one parallel request, one loaded model, 32,768 context tokens by default (OLLAMA_CONTEXT_LENGTH must match both services), up to 512 generated tokens, and `think=false`. Container and model digests are configured in `.env`. `/ready` verifies the model digest and loaded transcription objects; it does not perform an inference warmup or prove answer quality. The model may unload after five idle minutes.

Request content is not logged by the application. Temporary audio is removed after processing. Multipart validation errors are returned to the caller; Laravel should avoid logging sensitive request bodies.

Run tests on the VPS:

```bash
cd /var/www/voice-service
docker compose exec -T transcriber python -m unittest discover -s tests -v
```

Rollback is provided by `rollback-answer.sh`: restores the pre-answer source/configuration and preserved image, restarts transcription, and stops Ollama. The model volume is retained for a later deployment. Rollback removes the new endpoints while preserving `/health` and `/transcribe`.


## FastAPI-owned company context (contract v6)

Laravel is the transport/infrastructure layer. It sends the customer message (or audio), Bearer authentication, optional language and conversation data. FastAPI owns company identity, business instructions and retrieval. Laravel does not need RAG or company context.

`APP_1_API_KEY` selects Zaxcode and `APP_2_API_KEY` selects Glifnode. A conflicting `backend_domain` is rejected with 403. Existing `context` and `instructions` form fields are deprecated and ignored on HTTP `/answer`; customer data cannot override the server policy.

Edit company FAQs in `approved_knowledge.json` in this FastAPI project. Brand priorities and rules live in `app/services/inference.py` (`BRAND_PROFILES`, `BRAND_POLICY`). `app/services/answer_context.py` selects relevant FAQs and retrieves approved, tenant-scoped knowledge from PostgreSQL using the existing KnowledgeService. It falls back to bundled FAQs when the database is unavailable. Retrieval also runs after audio transcription. No documents or embeddings are required from Laravel.

After editing bundled FAQs or policy, rebuild the API image. For local development:

```bash
docker compose --env-file .env.local -f compose.local.yaml up -d --build api
```

Minimal multipart request (JSON is also supported):

```bash
curl http://127.0.0.1:18000/answer \
  -H "Authorization: Bearer YOUR_APP_1_API_KEY" \
  -F "text=What services do you offer?" \
  -F "reply_language=en"
```

Authenticated `GET /capabilities` reports contract version and ownership. `/answer` can still accept up to 10 history messages and optional customer metadata; the existing `/whatsapp/reply` flow owns persistent conversations. `/answer` does not persist a conversation merely from a text request. Keep customer facts separate from company knowledge.

VPS checkout: `/var/www/voice-service`. Local source: `/home/zabeer/dev/laravel/fast-api-ai-engineering`. No service restart or deployment is performed by these source edits.

The expanded 32K context also increases KV-cache memory. Compose now defaults Ollama to a configurable 6 GiB cap instead of the previous 3 GiB cap. Check available VPS RAM, leaving headroom for speech models and the OS, and run actual long-history inference before deploying. This is a source configuration change, not a live resource allocation.

For an 8 GB shared CPU host, the deployment uses OLLAMA_MEMORY_LIMIT=4g with OLLAMA_FLASH_ATTENTION=1 and OLLAMA_KV_CACHE_TYPE=q8_0. Validate actual memory and long-history inference before activation; the example 6g cap remains configurable for larger hosts. KV-cache quantization changes cache precision, not the pinned model weights.


## JSON text requests

`POST /answer` accepts `Content-Type: application/json` with the same Bearer authentication and company retrieval as multipart. Audio uploads still use multipart. JSON `history` is an array, `ai_metadata` and `conversation_state` are objects, and mode flags are booleans (not serialized strings).

```json
{
  "text": "Can you automate orders for my business?",
  "reply_language": "en",
  "ai_metadata": {
    "name": "Rahim",
    "business": "Garments buying house",
    "location": "Dhaka",
    "language": "en"
  }
}
```

Only `text` is required. Metadata is included in ordinary answers as well as memory mode. Company context and instructions remain server-owned. Invalid field types, unknown fields, unsupported customer facts, and invalid history/state return validation errors. For extracted customer updates, use `memory_mode: true` without history.

Laravel can send its normal JSON request:

```php
$response = Http::withToken(config('services.voice_ai.key'))
    ->acceptJson()
    ->post(config('services.voice_ai.url').'/answer', [
        'text' => $question,
        // Optional: 'ai_metadata' => $savedCustomerFacts,
    ]);
```
