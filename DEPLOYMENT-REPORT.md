# Voice-answer deployment — 30 November 2026

## Live service

- `https://ai.zaxcode.com/answer`: POST, text or audio to answer.
- `https://ai.zaxcode.com/ready`: authenticated readiness.
- `/health` and `/transcribe` remain available.
- Existing Bearer API keys and IP allowlist are preserved.
- Model: `qwen3:1.7b`, Q4_K_M, thinking disabled, 8,192 context tokens, maximum 512 generated tokens.
- Model manifest: `8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7`.
- Ollama container image: `ollama/ollama@sha256:7e8c7ba387b11b09dcce1eff1118b1ab433564ed263434a7730c209f2ee346f4`.
- No Ollama port is published. Its Docker network is private; model storage is persistent; memory limit is 3 GiB.

## Verification

- 35 unit tests passed, including all original tests and new routing, validation, model-digest, script conversion, error, timeout, and concurrency tests.
- 16 public HTTPS functional checks passed: readiness, auth, input validation, English/Banglish/Bangla response generation, missing information, follow-up history, misleading reference instructions, English MP3, original transcription compatibility, concurrent busy response, and Bengali MP3 to Banglish.
- Additional internal HTTP checks confirmed 413 for oversized bodies and 422 for invalid language/history or excessive question bytes. A disallowed source IP received 403.
- Both real MP3 tests completed the transcription-to-Qwen pipeline. The original `/transcribe` response shape remains `{text, language}`.
- Nginx validation passed. All health-checked application containers were healthy; queue and scheduler remained running.
- Rollback preserves the pre-answer container image and source/configuration backup at `/root/voice-answer-backup-20261130112843`. Run `bash /var/www/voice-service/rollback-answer.sh` if needed.

## Measurements and quality

- Final sample text requests: 1.58–13.75 seconds; English/Banglish examples: approximately 3–4.5 seconds after warmup. Earlier cold English request: approximately 10 seconds.
- English MP3 to answer: 5.89 seconds. Existing transcription-only call: 3.42 seconds. Bengali MP3 to answer: 19.58 seconds.
- Final loaded Ollama usage: approximately 2.5 GiB against a 3 GiB limit; peak cgroup usage reached the cap, including reclaimable cache. OOM and OOM-kill counters remained zero. Host available memory at final check: approximately 1.8 GiB.
- These are sample measurements, not throughput/latency guarantees. The service admits one answer request at a time.
- English/Banglish examples, missing-price behavior, follow-up handling, and the tested reference-instruction attack passed qualitative review after prompt fixes.
- **Bangla-script answer quality did not pass qualitative review:** some responses invented unrelated features. The Bengali audio example also contained transcription errors. Those requests passed the pipeline/status checks only. Do not treat this as production acceptance of Bangla accuracy; prefer English/Banglish initially and review business answers.

## Handoff

See `README-answer.md` for field definitions, limits, error behavior, and Laravel examples. Import `samples/answer-api.postman_collection.json`; set `api_key` locally. Laravel integration code was not changed. The temporary resource monitor has been stopped.
