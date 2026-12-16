from contextlib import contextmanager
from functools import lru_cache
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from app.core.config import settings

@lru_cache(maxsize=2)
def _engine(url):
    if not url:
        raise RuntimeError('Configure AI_DATABASE_URL in the environment.')
    parsed = make_url(url)
    if parsed.get_backend_name() not in {'postgresql','postgres'}:
        raise RuntimeError('Customer intelligence requires PostgreSQL.')
    return create_engine(parsed.set(drivername='postgresql+psycopg'), pool_pre_ping=True,
        pool_size=5, max_overflow=2, pool_timeout=3,
        connect_args={'connect_timeout':3, 'options':'-c statement_timeout=3000'})


def engine():
    return _engine(settings().database_url)


@contextmanager
def session_scope():
    with Session(engine(), expire_on_commit=False) as session:
        with session.begin():
            yield session
