import json
import os
import urllib.request
import urllib.error

def post(name, body, headers, expected):
    headers = dict(headers, Authorization='Bearer ' + os.environ['APP_1_API_KEY'])
    request = urllib.request.Request('http://127.0.0.1:8000/answer', data=body, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            code, data = response.status, response.read()
    except urllib.error.HTTPError as error:
        code, data = error.code, error.read()
    assert code == expected, (name, code)
    print(json.dumps({'case': name, 'http': code, 'response': json.loads(data)}))

post('Oversized request rejected', b'x', {'Content-Length': str(21 * 1024 * 1024)}, 413)
post('Invalid language rejected', b'text=hello&language=invalid', {'Content-Type': 'application/x-www-form-urlencoded'}, 422)
post('Invalid JSON history rejected', b'text=hello&history=bad', {'Content-Type': 'application/x-www-form-urlencoded'}, 422)
post('Question byte limit enforced', b'text=' + b'a' * 6001, {'Content-Type': 'application/x-www-form-urlencoded'}, 422)
print('INTERNAL HTTP CHECKS PASSED')
