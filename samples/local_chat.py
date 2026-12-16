"""Interactive local testing. --raw bypasses the application reply rules."""
import argparse,json,time,uuid,urllib.request,urllib.error
from pathlib import Path
parser=argparse.ArgumentParser()
parser.add_argument('--raw',action='store_true',help='Talk directly to Qwen instead of the WhatsApp application')
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
env=dict(line.split('=',1) for line in (root/'.env.local').read_text().splitlines() if '=' in line and not line.startswith('#'))
customer='local:'+uuid.uuid4().hex
print('Raw Qwen model' if args.raw else 'Local WhatsApp application (separate test database)')
print('Type a question. Type /quit to exit.')
while True:
    try: text=input('You: ').strip()
    except (EOFError,KeyboardInterrupt): break
    if text=='/quit': break
    if not text: continue
    if args.raw:
        url='http://127.0.0.1:11434/api/chat'
        payload={'model':'qwen3:1.7b','stream':False,'think':False,'keep_alive':'1m',
            'options':{'num_ctx':8192,'num_predict':160,'num_thread':2},
            'messages':[{'role':'system','content':'You are a helpful software-company assistant. Answer briefly. Address Sir. Answer a question about whether we can develop software directly. Do not invent existing products or claim a staff handover.'},{'role':'user','content':text}]}
        headers={'Content-Type':'application/json'}
    else:
        url='http://127.0.0.1:18000/whatsapp/reply'
        payload={'business_phone_id':'local-testing','customer_id':customer,'message_id':uuid.uuid4().hex,'text':text}
        headers={'Content-Type':'application/json','Authorization':'Bearer '+env['APP_1_API_KEY']}
    started=time.monotonic()
    try:
        req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers=headers)
        with urllib.request.urlopen(req,timeout=120) as response: result=json.load(response)
        print('AI:',result.get('message',{}).get('content') if args.raw else result.get('answer'))
        print(f'({time.monotonic()-started:.2f}s)')
    except urllib.error.HTTPError as error: print('HTTP',error.code,error.read().decode())
    except Exception as error: print(type(error).__name__,str(error))
