import json
from app.core.config import ROOT
from app.database.session import session_scope
from app.repositories.knowledge import KnowledgeRepository


def seed_knowledge():
    with session_scope() as session:
        repository=KnowledgeRepository(session)
        for tenant in ['api.zaxcode.com','api.glifnode.com']:
            for item in json.loads((ROOT/'approved_knowledge.json').read_text()):
                content=' '.join([item['title'],item.get('triggers',''),item['en'],item['bn']])
                repository.save(tenant,'approved-faq:'+str(item['id']),content,True,overwrite=False)
    print('Approved business knowledge loaded without changing existing records')
