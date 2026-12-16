import uuid
from fastapi import APIRouter,HTTPException,Request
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
