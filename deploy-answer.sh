#!/usr/bin/env bash
set -Eeuo pipefail
cd /var/www/voice-service
python3 - <<'PY'
import json
import subprocess
import urllib.request
from pathlib import Path
details = json.loads(subprocess.check_output(['docker', 'inspect', 'voice-service-ollama-1']))[0]
address = details['NetworkSettings']['Networks']['voice-service_inference']['IPAddress']
with urllib.request.urlopen(f'http://{address}:11434/api/tags', timeout=10) as response:
    models = json.load(response)['models']
digest = next(model['digest'] for model in models if model['name'] == 'qwen3:1.7b')
assert len(digest.removeprefix('sha256:')) == 64
assert all(char in '0123456789abcdef' for char in digest.removeprefix('sha256:'))
path = Path('.env')
lines = [line for line in path.read_text().splitlines() if not line.startswith('OLLAMA_MODEL_DIGEST=')]
path.write_text('\n'.join(lines) + '\nOLLAMA_MODEL_DIGEST=' + digest + '\n')
print('Pinned model digest:', digest)
PY
docker compose config --quiet
docker compose build transcriber > answer-build.log 2>&1 || { tail -n 60 answer-build.log; exit 1; }
docker run --rm --network none --entrypoint python voice-service-transcriber -m unittest discover -s tests -v
docker compose up -d --no-deps transcriber
python3 configure-nginx.py
nginx -t
systemctl reload nginx
python3 - <<'PY'
import time
import urllib.request
for _ in range(90):
    try:
        with urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2) as response:
            print('API health:', response.read().decode())
        break
    except OSError:
        time.sleep(1)
else:
    raise SystemExit('API failed to become healthy; inspect containers and use rollback-answer.sh if needed.')
PY
docker compose ps
