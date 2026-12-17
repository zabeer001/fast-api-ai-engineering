from pathlib import Path
import ipaddress

base = Path(__file__).resolve().parent
settings = dict(line.split('=', 1) for line in (base / '.env').read_text().splitlines() if '=' in line and not line.startswith('#'))
domain = settings['API_DOMAIN']
assert domain == 'ai.zaxcode.com'
ips = [str(ipaddress.ip_address(settings.get(f'ALLOWED_IP_{i}', '').strip())) for i in range(1, 65) if settings.get(f'ALLOWED_IP_{i}', '').strip()]
assert ips, 'At least one IP must be configured'
ranges = [str(ipaddress.ip_network(line)) for line in (base / 'cloudflare-ranges.txt').read_text().splitlines() if line.strip()]
assert len(ranges) >= 20
real_ip = '\n'.join(f'    set_real_ip_from {network};' for network in ranges)
allow = '\n'.join(f'        allow {address};' for address in ips)
def proxy_location(match, timeout):
    return f'''    location {match} {{
{allow}
        deny all;
        limit_req zone=voice_requests burst=3 nodelay;
        limit_req_status 429;
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Connection "";
        proxy_connect_timeout 5s;
        proxy_send_timeout {timeout}s;
        proxy_read_timeout {timeout}s;
    }}'''
config = f'''limit_req_zone $binary_remote_addr zone=voice_requests:10m rate=10r/m;
server {{
    listen 80;
    listen [::]:80;
    server_name {domain};
    location /.well-known/acme-challenge/ {{ root {base}/acme; }}
    location / {{ return 301 https://{domain}$request_uri; }}
}}
server {{
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name {domain};
    ssl_certificate /etc/letsencrypt/live/{domain}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/{domain}/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;
{real_ip}
    real_ip_header CF-Connecting-IP;
    real_ip_recursive on;
    client_max_body_size 20m;
    client_body_timeout 30s;
    access_log /var/log/nginx/voice-transcription.access.log;
    error_log /var/log/nginx/voice-transcription.error.log;
{proxy_location('= /answer', 270)}
{proxy_location('= /whatsapp/answer', 270)}
{proxy_location('= /whatsapp/reply', 270)}
{proxy_location('= /whatsapp/transcribe', 270)}
{proxy_location('/', 180)}
}}
'''
Path('/etc/nginx/sites-available/' + domain).write_text(config)
print('Rendered HTTPS configuration for', domain, 'with', len(ips), 'allowed IPs')
