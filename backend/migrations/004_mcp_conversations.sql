CREATE TABLE IF NOT EXISTS mcp_conversations (
    conversation_id UUID PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES mcp_users(user_id) ON DELETE CASCADE,
    messages JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL DEFAULT (NOW() + INTERVAL '30 days')
);
CREATE INDEX IF NOT EXISTS idx_mcp_conversations_user_updated
    ON mcp_conversations(user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_mcp_conversations_expiry
    ON mcp_conversations(expires_at);
