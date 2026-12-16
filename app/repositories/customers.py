from sqlalchemy import select, func, delete, inspect, update
from sqlalchemy.dialects.postgresql import insert
from app.models.entities import Conversation,Message,StaffTask,EnrichmentJob


def as_dict(entity):
    return {attribute.columns[0].name:getattr(entity,attribute.key) for attribute in inspect(entity).mapper.column_attrs}

class CustomerRepository:
    def __init__(self,session): self.session=session

    def scope(self,tenant,business,customer):
        self.session.execute(insert(Conversation).values(tenant=tenant,business_phone_id=business,customer_id=customer)
            .on_conflict_do_nothing(index_elements=['tenant','business_phone_id','customer_id']))
        return self.session.scalar(select(Conversation).where(Conversation.tenant==tenant,
            Conversation.business_phone_id==business,Conversation.customer_id==customer).with_for_update())

    def message(self,conversation,external_id,body,kind):
        self.session.execute(insert(Message).values(conversation_id=conversation,external_id=external_id,body=body,kind=kind)
            .on_conflict_do_nothing(index_elements=['conversation_id','external_id']))
        return self.session.scalar(select(Message).where(Message.conversation_id==conversation,Message.external_id==external_id))

    def task(self,conversation,message,kind,facts):
        statement=insert(StaffTask).values(conversation_id=conversation,message_id=message,kind=kind,details=facts)
        statement=statement.on_conflict_do_update(index_elements=['conversation_id','kind'],index_where=StaffTask.status=='open',
            set_={'message_id':statement.excluded.message_id,'details':statement.excluded.details}).returning(StaffTask.id)
        return self.session.scalar(statement)

    def enqueue(self,message):
        if not message.enriched:
            self.session.execute(insert(EnrichmentJob).values(message_id=message.id).on_conflict_do_nothing(index_elements=['message_id']))

    def messages(self,conversation,limit=100):
        rows=self.session.scalars(select(Message).where(Message.conversation_id==conversation).order_by(Message.id.desc()).limit(limit)).all()
        return [as_dict(row) for row in rows]

    def tasks(self,conversation):
        return [as_dict(row) for row in self.session.scalars(select(StaffTask).where(StaffTask.conversation_id==conversation).order_by(StaffTask.id))]

    def latest_message_id(self,conversation):
        return self.session.scalar(select(func.coalesce(func.max(Message.id),0)).where(Message.conversation_id==conversation))

    def record_event(self,conversation,payload):
        statement=insert(Message).values(conversation_id=conversation,external_id=payload.message_id,body=payload.text,
            kind=payload.kind,answer=payload.answer,delivery={'status':'submitted','provider_message_id':payload.provider_message_id,'media':payload.media})
        self.session.execute(statement.on_conflict_do_update(index_elements=['conversation_id','external_id'],set_={'delivery':statement.excluded.delivery}))
        return self.session.scalar(select(Message).where(Message.conversation_id==conversation,Message.external_id==payload.message_id))

    def import_messages(self,conversation,messages):
        for message in messages:
            self.session.execute(insert(Message).values(conversation_id=conversation,external_id=message['external_id'],body=message['body'],
                answer=message.get('answer'),kind=message.get('kind','text'),enriched=True,delivery=message.get('delivery',{}))
                .on_conflict_do_nothing(index_elements=['conversation_id','external_id']))

    def merge(self,target,old):
        if target.id==old.id:return
        facts=dict(target.ai_metadata);sources=dict(target.sources)
        for field,value in old.ai_metadata.items():
            if field not in facts or old.sources.get(field,0)>sources.get(field,0):facts[field]=value;sources[field]=old.sources.get(field,0)
        target.ai_metadata=facts;target.sources=sources
        for message in self.session.scalars(select(Message).where(Message.conversation_id==old.id)):
            duplicate=self.session.scalar(select(Message.id).where(Message.conversation_id==target.id,Message.external_id==message.external_id))
            if not duplicate:message.conversation_id=target.id
        for task in self.session.scalars(select(StaffTask).where(StaffTask.conversation_id==old.id,StaffTask.status=='open')):
            self.task(target.id,None,task.kind,task.details);task.status='merged'
