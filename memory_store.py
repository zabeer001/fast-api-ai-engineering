"""Compatibility CLI. Database access is SQLAlchemy; migrations use Alembic."""
from app.database.session import session_scope as connect
from app.database.migrate import upgrade as migrate
from app.core.config import settings
def enabled():return settings().whatsapp_enabled
if __name__=="__main__":migrate()
