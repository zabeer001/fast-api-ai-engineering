import unicodedata
import json
import time
import urllib.request
import urllib.error
from pathlib import Path

base=Path('/var/www/voice-service')
keys=dict(line.split('=',1) for line in (base/'.env').read_text().splitlines() if '=' in line)
url='http://127.0.0.1:8000/transcribe'
for token in ['', 'not-a-key']:
    req=urllib.request.Request(url,data=b'',headers={'Authorization':'Bearer '+token})
    try:
        urllib.request.urlopen(req,timeout=30)
        raise AssertionError('Invalid API key was accepted')
    except urllib.error.HTTPError as error:
        assert error.code==401,error.code
print('Missing and invalid API keys rejected: 401')
for key,file,language in [('APP_1_API_KEY','samples/bangla-human.wav',None),('APP_2_API_KEY','samples/software-question.wav','en'),('APP_1_API_KEY','test-jfk.flac','auto')]:
    boundary='banglish-integration-test'
    body=(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="audio"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()+(base/file).read_bytes()+b'\r\n')
    if language:
        body+=f'--{boundary}\r\nContent-Disposition: form-data; name="language"\r\n\r\n{language}\r\n'.encode()
    body+=f'--{boundary}--\r\n'.encode()
    request=urllib.request.Request(url,data=body,headers={'Authorization':'Bearer '+keys[key], 'Content-Type':'multipart/form-data; boundary='+boundary})
    started=time.monotonic()
    with urllib.request.urlopen(request,timeout=120) as response:
        result=json.load(response)
        assert set(result)=={'text','language'},result
        assert result['text'],result
        assert not any(c.isalpha() and 'LATIN' not in unicodedata.name(c, '') for c in result['text']),result
        assert result['language']==('bn' if language is None else 'en'),result
        print(file,'language=',language or 'default',response.status,round(time.monotonic()-started,2),result)
