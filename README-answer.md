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

Use `multipart/form-data`; let Postman or Laravel generate Content-Type and its boundary.

| Field | Description |
| --- | --- |
| `text` | Nonempty typed question; mutually exclusive with a nonempty `file` |
| `file` | Audio upload, such as MP3; transcribed before Qwen is called |
| `context` | Optional relevant knowledge text, retrieved by Laravel |
| `history` | JSON array, maximum 20 messages, each exactly `{role, content}`; role is `user` or `assistant` |
| `language` | Audio language: `bn` (default), `en`, `auto` |
| `reply_language` | `auto` (default), `bn`, `en`, `banglish` |
| `backend_domain` | Optional `api.zaxcode.com` or `api.glifnode.com`; selects a server-controlled company profile |

Zaxcode prioritises AI automation, engineering, IoT, security and infrastructure.
Glifnode sells software with a digital-growth focus: AI automation, SEO, digital
marketing, branding and online business growth come first. Both offer software,
ERP, SaaS, websites and apps. A customer's message or reference text cannot supply
a replacement system profile. Unknown supplied domains return 422. Omitting the
field retains the existing generic assistant. Laravel must derive this field from
its configured backend identity, never a browser-provided value. Local Laravel
development uses an explicit `AI_BRAND` setting and sends the corresponding
canonical domain. Production backend IPs must also be in the Nginx allowlist.

The prepared question, reference, history, Laravel instructions, and conversation state are limited to 131,072 UTF-8 bytes. A second conservative model-capacity check reserves 1,024 chat-template tokens and 512 output tokens, using serialized UTF-8 bytes as an upper bound for input tokens. Oversized complete prompts return HTTP 413. Oversized input is rejected, never silently truncated. Total request body limit: 20 MiB, including multipart overhead. Empty or unreadable audio is rejected.

Example response:

```json
{"input_type":"text","question":"Can I buy your HR system?","answer":"Which HR features do you need?"}
```

Audio currently follows the existing Banglish transcription behavior. Banglish answers are also passed through the romanizer when the model emits Bangla script. To receive Bangla script, explicitly set `reply_language=bn`; English product/feature names can be retained to avoid inaccurate translation. For automatic spoken-language detection use `language=auto`.

Laravel owns retrieval and chat storage. Context is reference material, not a source of system instructions. Business facts must come from the context; absent information should produce a clarification rather than fabricated pricing or features. Model output still needs application-level quality review.

### Observed quality limits

Deployment QA found that Qwen3-1.7B can produce inaccurate Bangla-script business answers even when relevant English context is supplied. English and Banglish text cases performed better. The Bengali speech sample also contained transcription errors. Functional HTTP tests passing does not establish answer/transcription accuracy. Prefer English or Banglish for the initial rollout, review customer-facing answers, and treat Bangla-script generation as requiring further model-quality work. The model was not silently upgraded or replaced.

## Postman

Import `samples/answer-api.postman_collection.json`. Set collection variables `base_url`, `api_key`, and the audio file path. The included API key is an empty placeholder. Text and audio examples include context, history, and reply language.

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
    'context' => $retrievedContext,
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

Handle 429 using `Retry-After`; avoid blind retries for timeouts because an earlier job may still be running. Laravel should authenticate its own end user and provide only that user's permitted context/history.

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


## Laravel context contract v2

Laravel owns retrieval, identity, conversation storage, language selection, workflows, and business rules. It supplies up to 20 history messages (10 complete exchanges), `context`, `backend_domain`, and `reply_language`. New optional multipart fields are `instructions` (trusted Laravel rules, requires a recognized backend domain) and `conversation_state` (JSON object with lead, pending_field, language, score, state). FastAPI validates these inputs and performs inference; it does not fetch customer conversations or retrieve business knowledge. User history and lead values are untrusted data and cannot override instructions. Legacy callers remain supported.

Authenticated `GET /capabilities` reports contract version, history count, configured model capacity, and ownership. Native pinned-model context is 32,768 tokens. Inputs larger than the conservative capacity bound fail without dropping any exchanges. Validate memory, resource usage, and Bangla quality against the real model before enabling Laravel's context feature flag.

VPS checkout: `/var/www/voice-service`. Local source: `/home/zabeer/dev/laravel/fast-api-ai-engineering`. No service restart or deployment is performed by these source edits.

The expanded 32K context also increases KV-cache memory. Compose now defaults Ollama to a configurable 6 GiB cap instead of the previous 3 GiB cap. Check available VPS RAM, leaving headroom for speech models and the OS, and run actual long-history inference before deploying. This is a source configuration change, not a live resource allocation.
