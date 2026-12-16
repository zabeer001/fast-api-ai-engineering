import json,math,urllib.request
from app.core.config import settings
from app.repositories.knowledge import KnowledgeRepository


def embedding(text):
    config=settings()
    if not config.embedding_model:return None
    request=urllib.request.Request(config.ollama_url+'/api/embed',data=json.dumps({'model':config.embedding_model,'input':text}).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=2) as response: values=json.load(response)['embeddings'][0]
    if len(values)!=384 or not all(isinstance(value,(int,float)) and math.isfinite(value) for value in values):raise ValueError('Embedding model must produce 384 finite dimensions.')
    return values


class KnowledgeService:
    def __init__(self,session):self.repository=KnowledgeRepository(session)
    def retrieve(self,tenant,text):
        try:vector=embedding(text)
        except Exception:vector=None
        return self.repository.retrieve(tenant,text,vector,settings().embedding_model)
    def save(self,tenant,payload):
        vector=embedding(payload.content)
        self.repository.save(tenant,payload.source_key,payload.content,payload.approved,vector,settings().embedding_model)
        return {'ok':True,'embedded':vector is not None}
