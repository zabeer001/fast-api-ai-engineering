from sqlalchemy import select,func,literal_column
from sqlalchemy.dialects.postgresql import insert
from app.models.entities import Knowledge

class KnowledgeRepository:
    def __init__(self,session):self.session=session
    def retrieve(self,tenant,text,vector=None,model=None):
        query=select(Knowledge.content).where(Knowledge.tenant==tenant,Knowledge.approved.is_(True))
        if vector is not None:
            query=query.where(Knowledge.embedding_model==model,Knowledge.embedding.is_not(None)).order_by(Knowledge.embedding.cosine_distance(vector))
        else:
            config=literal_column("'simple'::regconfig")
            query=query.where(func.to_tsvector(config,Knowledge.content).op('@@')(func.plainto_tsquery(config,text)))
        return '\n'.join(self.session.scalars(query.limit(2)).all())
    def save(self,tenant,key,content,approved,vector=None,model=None,overwrite=True):
        statement=insert(Knowledge).values(tenant=tenant,source_key=key,content=content,approved=approved,embedding=vector,embedding_model=model)
        if overwrite:statement=statement.on_conflict_do_update(index_elements=['tenant','source_key'],set_={field:getattr(statement.excluded,field) for field in ['content','approved','embedding','embedding_model']})
        else:statement=statement.on_conflict_do_nothing(index_elements=['tenant','source_key'])
        self.session.execute(statement)
