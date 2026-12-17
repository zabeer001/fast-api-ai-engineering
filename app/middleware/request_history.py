"""Bounded, redacted HTTP history written after the response to PostgreSQL."""
import json
import logging
import os
import re
import time
import uuid
from starlette.background import BackgroundTasks
from starlette.responses import Response
from app.core.config import settings
from app.database.session import session_scope
from app.repositories.history import HistoryRepository

CONTENT_FREE = {'/whatsapp/answer', '/whatsapp/transcribe'}

EXCLUDED = {'/health','/ready','/whatsapp/request-history','/docs','/openapi.json','/redoc'}


def enabled():
    return settings().history_enabled


def sanitize(value, depth=0):
    if depth>6: return '[depth limit]'
    if isinstance(value,dict):
        return {str(k): '[REDACTED]' if re.search(r'password|token|authorization|api.?key|secret|signature|cookie',str(k),re.I) else sanitize(v,depth+1) for k,v in list(value.items())[:50]}
    if isinstance(value,list): return [sanitize(v,depth+1) for v in value[:50]]
    if isinstance(value,str): return value if len(value)<=4000 else value[:4000]+'… [truncated]'
    return value if value is None or isinstance(value,(bool,int,float)) else '[non-text value]'


def persist(entry):
    try:
        with session_scope() as session:
            HistoryRepository(session).save(entry)
    except Exception:
        logging.getLogger('request_history').warning('Request history write failed; response was preserved.')


def install(app):
    @app.middleware('http')
    async def capture(request, call_next):
        candidate=request.headers.get('x-request-id','')
        try: request_id=str(uuid.UUID(candidate))
        except (ValueError,AttributeError): request_id=str(uuid.uuid4())
        request.state.request_id=request_id
        should_record=enabled() and request.url.path not in EXCLUDED
        data=None
        if should_record and request.url.path not in CONTENT_FREE and 'application/json' in request.headers.get('content-type',''):
            try:
                size=int(request.headers.get('content-length','0'))
                if 0<size<=65536: data=sanitize(json.loads(await request.body()))
                else:data={'omitted':'large or streaming body'}
            except (ValueError,TypeError): data={'omitted':'invalid JSON'}
        started=time.monotonic()
        response=await call_next(request)
        response.headers['X-Request-ID']=request_id
        tenant=getattr(request.state,'ai_tenant',None)
        if should_record and tenant:
            output=None
            size=int(response.headers.get('content-length','0'))
            if request.url.path not in CONTENT_FREE and 'application/json' in response.headers.get('content-type','') and 0<size<=65536:
                content=b''.join([part async for part in response.body_iterator])
                try:output=sanitize(json.loads(content))
                except (ValueError,TypeError):output={'omitted':'non-JSON response'}
                response=Response(content=content,status_code=response.status_code,headers=dict(response.headers),background=response.background)
            if request.url.path not in CONTENT_FREE:
                data=sanitize(getattr(request.state,'history_input',data))
            entry={'event_id':str(uuid.uuid4()),'request_id':request_id,'tenant':tenant,'method':request.method,
                'path':request.url.path[:500],'status':response.status_code,'duration_ms':round((time.monotonic()-started)*1000,2),'input':data,'output':output}
            background=BackgroundTasks()
            if response.background:background.add_task(response.background)
            background.add_task(persist,entry)
            response.background=background
        return response
