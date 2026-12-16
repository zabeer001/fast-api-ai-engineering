from sqlalchemy import select,func,or_,delete
from sqlalchemy.dialects.postgresql import insert
from app.models.entities import RequestHistory
from app.repositories.customers import as_dict

class HistoryRepository:
    def __init__(self,session):self.session=session
    def save(self,entry):
        self.session.execute(insert(RequestHistory).values(**entry).on_conflict_do_nothing(index_elements=['event_id']))
    def page(self,tenant,page,request_id=None,errors_only=False):
        clauses=[RequestHistory.tenant==tenant]
        if request_id:clauses.append(RequestHistory.request_id==request_id)
        if errors_only:clauses.append(or_(RequestHistory.status>=400,RequestHistory.status==0))
        total=self.session.scalar(select(func.count()).select_from(RequestHistory).where(*clauses))
        rows=self.session.scalars(select(RequestHistory).where(*clauses).order_by(RequestHistory.id.desc()).limit(25).offset((page-1)*25)).all()
        return {'data':[{**as_dict(row),'source':'fastapi'} for row in rows],'current_page':page,'last_page':max(1,(total+24)//25),'total':total}
