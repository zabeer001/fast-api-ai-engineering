#!/usr/bin/env bash
set -Eeuo pipefail
cd /var/www/voice-service
backup_path=$(cat /root/voice-answer-latest-backup)
test -f "$backup_path/compose.yaml"
docker compose stop ollama
cp "$backup_path/main.py" "$backup_path/Dockerfile" "$backup_path/requirements.txt" "$backup_path/compose.yaml" "$backup_path/.env" "$backup_path/configure-nginx.py" .
cp "$backup_path/nginx.conf" /etc/nginx/sites-available/ai.zaxcode.com
docker tag voice-service-transcriber:before-answer voice-service-transcriber:latest
docker compose up -d --no-deps --no-build transcriber
nginx -t
systemctl reload nginx
echo 'Pre-answer deployment restored. Ollama is stopped; model storage is retained.'
