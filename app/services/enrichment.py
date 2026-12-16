import json,time,urllib.request,logging
from datetime import datetime,timedelta,timezone
from sqlalchemy import select,delete
from app.core.config import settings
from app.database.session import session_scope
from app.models.entities import Conversation,Message,EnrichmentJob
from app.services.customer_memory import merge


def once():
    with session_scope() as session:
        job=session.scalar(select(EnrichmentJob).where(EnrichmentJob.attempts<3,EnrichmentJob.available_at<=datetime.now(timezone.utc))
            .order_by(EnrichmentJob.id).with_for_update(skip_locked=True).limit(1))
        if not job:return False
        job.attempts+=1;job.available_at=datetime.now(timezone.utc)+timedelta(minutes=2)
        message=session.get(Message,job.message_id)
        if not message:
            session.delete(job);return True
        conversation=session.get(Conversation,message.conversation_id)
        snapshot={'job_id':job.id,'message_id':message.id,'conversation_id':conversation.id,'text':message.body,
            'facts':conversation.ai_metadata,'tenant':conversation.tenant}
    config=settings()
    key=config.app_1_api_key if snapshot['tenant']=='api.zaxcode.com' else config.app_2_api_key
    payload=json.dumps({'text':snapshot['text'],'ai_metadata':snapshot['facts'],'backend_domain':snapshot['tenant']}).encode()
    request=urllib.request.Request(config.internal_url+'/extract-customer-facts',data=payload,headers={'Content-Type':'application/json','Authorization':'Bearer '+key})
    try:
        with urllib.request.urlopen(request,timeout=35) as response:updates=json.load(response).get('memory_updates',{})
        with session_scope() as session:
            conversation=session.scalar(select(Conversation).where(Conversation.id==snapshot['conversation_id']).with_for_update())
            message=session.get(Message,snapshot['message_id']);job=session.get(EnrichmentJob,snapshot['job_id'])
            if not conversation or not message:return True
            if not message.enriched:
                conversation.ai_metadata,conversation.sources=merge(conversation.ai_metadata,conversation.sources,updates,message.body,message.id)
                message.enriched=True
            if job:session.delete(job)
    except Exception:logging.getLogger(__name__).warning('Customer enrichment deferred.')
    return True


def run():
    while True:
        if settings().whatsapp_enabled:
            try:once()
            except Exception:logging.getLogger(__name__).warning('Enrichment database unavailable.')
        time.sleep(5)
