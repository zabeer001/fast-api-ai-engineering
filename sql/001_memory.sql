CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS ai_conversations (
 id bigserial PRIMARY KEY, tenant text NOT NULL, business_phone_id text NOT NULL, customer_id text NOT NULL,
 metadata jsonb NOT NULL DEFAULT '{}', sources jsonb NOT NULL DEFAULT '{}', created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(tenant,business_phone_id,customer_id)
);
CREATE TABLE IF NOT EXISTS ai_messages (
 id bigserial PRIMARY KEY, conversation_id bigint NOT NULL REFERENCES ai_conversations(id), external_id text NOT NULL,
 body text NOT NULL, kind text NOT NULL DEFAULT 'text', answer text, delivery jsonb NOT NULL DEFAULT '{}',
 enriched boolean NOT NULL DEFAULT false, created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(conversation_id,external_id)
);
CREATE TABLE IF NOT EXISTS ai_staff_tasks (
 id bigserial PRIMARY KEY, conversation_id bigint NOT NULL REFERENCES ai_conversations(id), kind text NOT NULL,
 status text NOT NULL DEFAULT 'open', message_id bigint REFERENCES ai_messages(id), details jsonb NOT NULL DEFAULT '{}', created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS ai_one_open_task ON ai_staff_tasks(conversation_id,kind) WHERE status='open';
CREATE TABLE IF NOT EXISTS ai_knowledge (
 id bigserial PRIMARY KEY, tenant text NOT NULL, source_key text NOT NULL, content text NOT NULL,
 embedding vector(384), embedding_model text, approved boolean NOT NULL DEFAULT false,
 UNIQUE(tenant,source_key)
);
CREATE INDEX IF NOT EXISTS ai_knowledge_tenant ON ai_knowledge(tenant);
CREATE TABLE IF NOT EXISTS ai_enrichment_jobs (
 id bigserial PRIMARY KEY, message_id bigint NOT NULL UNIQUE REFERENCES ai_messages(id),
 attempts integer NOT NULL DEFAULT 0, available_at timestamptz NOT NULL DEFAULT now()
);
