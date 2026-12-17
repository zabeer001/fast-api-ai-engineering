import json
import uuid
from starlette.concurrency import run_in_threadpool
from app.services import inference
from app.services.whatsapp_rag import load_facts, save_facts, reply_language
from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from app.core.config import settings
from app.database.session import session_scope
from app.services.customers import CustomerService
from app.services.knowledge import KnowledgeService
from app.repositories.history import HistoryRepository
from app.services.reply_policy import capability_answer
from app.schemas.whatsapp import *

router=APIRouter(prefix='/whatsapp',tags=['WhatsApp'])

def tenant(request,require_engine=True):
    value=getattr(request.state,'ai_tenant',None)
    if value not in {'api.zaxcode.com','api.glifnode.com'}:raise HTTPException(403,'Tenant-specific API key required.')
    if require_engine and not settings().whatsapp_enabled:raise HTTPException(503,'WhatsApp engine is not enabled.')
    return value

@router.post('/reply')
def reply(payload:Incoming,request:Request):
    brand=tenant(request)
    with session_scope() as session:return CustomerService(session).reply(payload,brand)

@router.post('/answer')
async def rag_answer(payload: Incoming, request: Request):
    brand = tenant(request)
    if brand != 'api.zaxcode.com':
        raise HTTPException(403, 'Zaxcode API key required.')
    if payload.kind not in {'text', 'audio'}:
        raise HTTPException(422, 'A text question or voice transcript is required.')
    facts = await run_in_threadpool(load_facts, brand, payload)
    language = reply_language(payload.text, facts.get('language'))
    customer_facts = {field: value for field, value in facts.items() if field != 'language'}
    result = await inference.answer_request(
        text=payload.text, file=None, context='', history='[]', language='auto',
        reply_language=language, backend_domain=None, instructions='',
        conversation_state='{}', business='', ai_metadata=json.dumps(customer_facts),
        memory_mode=True, whatsapp_fast=False, request=request,
    )
    await run_in_threadpool(save_facts, brand, payload, facts, language, result['memory_updates'])
    return {'answer': result['answer']}


@router.post('/transcribe')
def private_transcription(request: Request, file: UploadFile = File(...)):
    if tenant(request) != 'api.zaxcode.com':
        raise HTTPException(403, 'Zaxcode API key required.')
    return inference.transcribe_audio(file, 'auto', romanize=False)


@router.post('/metadata')
def customer_metadata(payload: Scope, request: Request):
    brand = tenant(request)
    if brand != 'api.zaxcode.com':
        raise HTTPException(403, 'Zaxcode API key required.')
    return {'ai_metadata': load_facts(brand, payload)}


@router.post('/delivered')
def delivered(payload:Delivery,request:Request):
    brand=tenant(request)
    with session_scope() as session:return CustomerService(session).delivered(payload,brand)

@router.post('/profile')
def profile(payload:Scope,request:Request):
    brand=tenant(request)
    with session_scope() as session:return CustomerService(session).profile(payload,brand)

@router.post('/knowledge')
def knowledge(payload:Knowledge,request:Request):
    brand=tenant(request)
    with session_scope() as session:return KnowledgeService(session).save(brand,payload)

@router.post('/event')
def event(payload:Event,request:Request):
    brand=tenant(request)
    with session_scope() as session:return CustomerService(session).event(payload,brand)

@router.post('/profile/update')
def update_profile(payload:ProfileUpdate,request:Request):
    brand=tenant(request)
    with session_scope() as session:return CustomerService(session).update_profile(payload,brand)

@router.post('/task/close')
def close_task(payload:CloseTask,request:Request):
    brand=tenant(request)
    with session_scope() as session:return CustomerService(session).close_task(payload,brand)

@router.post('/import')
def import_profile(payload:ImportProfile,request:Request):
    brand=tenant(request)
    with session_scope() as session:return CustomerService(session).import_profile(payload,brand)

@router.post('/identity/merge')
def merge_identity(payload:Merge,request:Request):
    brand=tenant(request)
    with session_scope() as session:return CustomerService(session).merge_identity(payload,brand)

@router.post('/request-history')
def request_history(payload:HistoryQuery,request:Request):
    brand=tenant(request,False)
    if not settings().history_enabled:return {'enabled':False,'data':{'data':[],'current_page':1,'last_page':1,'total':0}}
    request_id=None
    if payload.request_id:
        try:request_id=str(uuid.UUID(payload.request_id))
        except ValueError:raise HTTPException(422,'Invalid request ID.')
    with session_scope() as session:result=HistoryRepository(session).page(brand,payload.page,request_id,payload.errors_only)
    return {'enabled':True,'data':result}

@router.post('/software-capability')
def software_capability(payload:CapabilityQuestion,request:Request):
    tenant(request,False)
    answer=capability_answer(payload.text,{**payload.ai_metadata,'language':payload.language})
    return {'matched':answer is not None,'answer':answer}
