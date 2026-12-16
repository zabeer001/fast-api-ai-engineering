import unittest
from sqlalchemy import select,inspect,UniqueConstraint
from sqlalchemy.dialects import postgresql
from app.models.entities import Conversation,Message,Knowledge

class OrmModelTests(unittest.TestCase):
    def test_customer_json_column_maps_to_existing_metadata(self):
        column=inspect(Conversation).attrs.ai_metadata.columns[0]
        self.assertEqual(column.name,'metadata')
        self.assertEqual(Conversation.__table__.name,'ai_conversations')
    def test_customer_scope_remains_unique_across_tenants_and_business_numbers(self):
        keys=[tuple(column.name for column in constraint.columns) for constraint in Conversation.__table__.constraints if isinstance(constraint,UniqueConstraint)]
        self.assertIn(('tenant','business_phone_id','customer_id'),keys)
    def test_message_idempotency_is_scoped_to_conversation(self):
        keys=[tuple(column.name for column in constraint.columns) for constraint in Message.__table__.constraints if isinstance(constraint,UniqueConstraint)]
        self.assertIn(('conversation_id','external_id'),keys)
    def test_vector_search_uses_pgvector_cosine_distance(self):
        query=select(Knowledge.content).where(Knowledge.tenant=='api.zaxcode.com').order_by(Knowledge.embedding.cosine_distance([0.0]*384))
        self.assertIn('<=>',str(query.compile(dialect=postgresql.dialect())))
