import json
import urllib.request
import urllib.error
import time

url='http://127.0.0.1:8080/convert'
cases=[('আপনারা কী সার্ভিস দেন?', 'Apnara ki service den?'), ('আমার একটা ইকমার্স ওয়েবসাইট লাগবে।', None), ('আমার order ID ১২৩, price 500 টাকা।', 'Amar order ID 123, price 500 taka.'), ('', ''), ('hello, do you have any software?', 'hello, do you have any software?')]
for text,expected in cases:
    started=time.monotonic()
    req=urllib.request.Request(url,data=json.dumps({'text':text}).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=60) as res:
        result=json.load(res)
        assert not any('\u0980' <= c <= '\u09ff' for c in result['text']), result
        if expected is not None: assert result['text']==expected, result
        print(result, 'seconds=',round(time.monotonic()-started,2))
try:
    req=urllib.request.Request(url,data=json.dumps({'text':'ক'*129}).encode(),headers={'Content-Type':'application/json'})
    urllib.request.urlopen(req,timeout=30)
    raise AssertionError('Overlong word was not rejected')
except urllib.error.HTTPError as error:
    assert error.code==422,error.code
    print('Overlong word rejected: 422')
