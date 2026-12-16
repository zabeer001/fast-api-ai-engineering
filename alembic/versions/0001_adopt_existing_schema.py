"""Adopt the existing PostgreSQL schema without deleting customer data."""
from pathlib import Path
from alembic import op

revision='0001_existing_schema'
down_revision=None
branch_labels=None
depends_on=None

def upgrade():
    # Historical, idempotent DDL only. Application reads/writes use ORM repositories.
    root=Path(__file__).resolve().parents[2]
    for name in ['001_memory.sql','002_request_history.sql']:
        op.execute((root/'sql'/name).read_text())

def downgrade():
    raise RuntimeError('Automatic rollback does not delete existing customer tables.')
