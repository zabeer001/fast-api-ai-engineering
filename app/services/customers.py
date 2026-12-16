import re,time
from fastapi import HTTPException
from app.repositories.customers import CustomerRepository
from app.models.entities import Message,StaffTask
from app.services.reply_policy import capture,approved,FIELDS
from app.services.knowledge import KnowledgeService

class CustomerService:
    def __init__(self,session):
        self.session=session;self.repository=CustomerRepository(session)

    def reply(self,payload,tenant):
        conversation=self.repository.scope(tenant,payload.business_phone_id,payload.customer_id)
        message=self.repository.message(conversation.id,payload.message_id,payload.text,payload.kind)
        if message.body!=payload.text:raise HTTPException(409,'Message ID already has different content.')
        if message.answer:return {'answer':message.answer,'conversation_id':conversation.id,'cached':True}
        facts=capture(payload.text,conversation.ai_metadata,payload.verified_phone)
        sources=dict(conversation.sources)
        for field,value in facts.items():
            if value!=conversation.ai_metadata.get(field):sources[field]=message.id
        answer,task_kind=approved(payload.text,facts,payload.kind)
        if answer is None and facts!=conversation.ai_metadata and not re.search(r'\?|\b(how|why|what|can|kivabe)\b',payload.text,re.I):
            answer='স্যার, আপনার দেওয়া তথ্য নোট করেছি।' if facts.get('language')=='bn' else 'Sir, I have noted the details you shared.'
        if answer is None:
            context=KnowledgeService(self.session).retrieve(tenant,payload.text+' '+facts.get('business',''))
            if context:answer=self._generate(payload.text,facts,context,tenant)
            if not answer:
                answer='স্যার, আপনার প্রশ্নটি টিমের কাছে রেখেছি। মারিয়া ম্যাডাম বিস্তারিত আলোচনা করবেন।' if facts.get('language')=='bn' else 'Sir, your question is with our team. Maria Madam will discuss the details.'
                task_kind='business_development'
        if not re.match(r'^(?:(?:Yes|Ji)[, ]+)?Sir\b|^(?:স্যার|জি স্যার)',answer,re.I):answer=('স্যার, ' if facts.get('language')=='bn' else 'Sir, ')+answer
        if task_kind:self.repository.task(conversation.id,message.id,task_kind,facts)
        conversation.ai_metadata=facts;conversation.sources=sources;message.answer=answer
        return {'answer':answer,'conversation_id':conversation.id,'task_kind':task_kind,'cached':False}

    @staticmethod
    def _generate(text,facts,context,tenant):
        from app.services import inference
        if not inference.answer_lock.acquire(blocking=False):return None
        future=inference.start_answer_worker(text,None,'',context,[],'auto',facts.get('language','bn'),time.monotonic()+8,tenant,
            'Reply in two short sentences. Address Sir. Do not claim staff were notified.',{'_whatsapp_fast':True,'ai_metadata':facts})
        try:
            result=future.result(timeout=8)
            return result.get('answer') if isinstance(result,dict) else result
        except Exception:return None

    def delivered(self,payload,tenant):
        conversation=self.repository.scope(tenant,payload.business_phone_id,payload.customer_id)
        from sqlalchemy import select
        message=self.session.scalar(select(Message).where(Message.conversation_id==conversation.id,Message.external_id==payload.message_id))
        if message:
            message.delivery={'provider_message_id':payload.provider_message_id,'status':'submitted'}
            self.repository.enqueue(message)
        return {'ok':True}

    def profile(self,payload,tenant):
        conversation=self.repository.scope(tenant,payload.business_phone_id,payload.customer_id)
        return {'ai_metadata':conversation.ai_metadata,'messages':self.repository.messages(conversation.id),'tasks':self.repository.tasks(conversation.id)}

    def event(self,payload,tenant):
        conversation=self.repository.scope(tenant,payload.business_phone_id,payload.customer_id)
        message=self.repository.record_event(conversation.id,payload)
        if payload.kind in {'text','audio'}:self.repository.enqueue(message)
        return {'ok':True}

    def update_profile(self,payload,tenant):
        if set(payload.metadata)-FIELDS or any(not isinstance(value,str) or len(value)>500 for value in payload.metadata.values()):raise HTTPException(422,'Unsupported profile fields.')
        conversation=self.repository.scope(tenant,payload.business_phone_id,payload.customer_id)
        facts=dict(conversation.ai_metadata);sources=dict(conversation.sources)
        latest=self.repository.latest_message_id(conversation.id)
        for field,value in payload.metadata.items():
            if value.strip():facts[field]=value.strip()
            else:facts.pop(field,None)
            sources[field]=latest
        conversation.ai_metadata=facts;conversation.sources=sources
        return {'ok':True}

    def close_task(self,payload,tenant):
        conversation=self.repository.scope(tenant,payload.business_phone_id,payload.customer_id)
        task=self.session.get(StaffTask,payload.task_id)
        if task and task.conversation_id==conversation.id:task.status='closed'
        return {'ok':True}

    def import_profile(self,payload,tenant):
        if set(payload.metadata)-FIELDS or any(not isinstance(value,str) or len(value)>500 for value in payload.metadata.values()):raise HTTPException(422,'Invalid imported customer fields.')
        for message in payload.messages:
            if not isinstance(message.get('external_id'),str) or not isinstance(message.get('body'),str) or len(message['body'])>20000 or not isinstance(message.get('answer',''),str):raise HTTPException(422,'Invalid imported transcript.')
        conversation=self.repository.scope(tenant,payload.business_phone_id,payload.customer_id)
        conversation.ai_metadata={**payload.metadata,**conversation.ai_metadata}
        self.repository.import_messages(conversation.id,payload.messages)
        return {'ok':True}

    def merge_identity(self,payload,tenant):
        conversations={key:self.repository.scope(tenant,payload.business_phone_id,key) for key in sorted({payload.customer_id,payload.previous_customer_id})}
        self.repository.merge(conversations[payload.customer_id],conversations[payload.previous_customer_id])
        return {'ok':True}
