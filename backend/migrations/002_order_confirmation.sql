CREATE TABLE IF NOT EXISTS mcp_order_confirmations (
    confirmation_id UUID PRIMARY KEY,
    user_id TEXT NOT NULL
        REFERENCES mcp_user_profiles(user_id)
        ON DELETE CASCADE,
    cart_id INTEGER NOT NULL
        REFERENCES carts(id),
    cart_snapshot JSONB NOT NULL,
    total_amount INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_mcp_order_confirmations_user
    ON mcp_order_confirmations(user_id);