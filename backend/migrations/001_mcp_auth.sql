CREATE TABLE IF NOT EXISTS mcp_user_profiles (
    user_id TEXT PRIMARY KEY,
    diet TEXT NOT NULL
        CHECK (diet IN ('veg', 'jain', 'eggetarian', 'nonveg')),
    allergens JSONB NOT NULL DEFAULT '[]'::jsonb,
    city TEXT NOT NULL,
    budget NUMERIC(10, 2) NOT NULL CHECK (budget >= 0),
    address TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS mcp_auth_tokens (
    token_hash CHAR(64) PRIMARY KEY,
    user_id TEXT NOT NULL
        REFERENCES mcp_user_profiles(user_id)
        ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_mcp_auth_tokens_user_id
    ON mcp_auth_tokens(user_id);

CREATE INDEX IF NOT EXISTS idx_mcp_auth_tokens_expires_at
    ON mcp_auth_tokens(expires_at);