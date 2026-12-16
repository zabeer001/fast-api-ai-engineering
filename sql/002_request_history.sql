CREATE TABLE IF NOT EXISTS ai_request_history (
 id bigserial PRIMARY KEY, event_id uuid NOT NULL UNIQUE, request_id uuid NOT NULL,
 tenant text NOT NULL, method text NOT NULL, path text NOT NULL, status integer NOT NULL,
 duration_ms double precision NOT NULL, input jsonb, output jsonb, occurred_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ai_request_history_scope ON ai_request_history(tenant,id DESC);
CREATE INDEX IF NOT EXISTS ai_request_history_trace ON ai_request_history(tenant,request_id);
