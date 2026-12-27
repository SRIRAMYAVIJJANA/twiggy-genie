CREATE TABLE IF NOT EXISTS mcp_order_approvals (
    confirmation_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL
        REFERENCES mcp_user_profiles(user_id)
        ON DELETE CASCADE,
    cart_id INTEGER NOT NULL
        REFERENCES carts(id),
    cart_snapshot JSONB NOT NULL,
    total_amount NUMERIC(10, 2) NOT NULL,
    extra_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    approved_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_mcp_order_approvals_user
    ON mcp_order_approvals(user_id);

CREATE INDEX IF NOT EXISTS idx_mcp_order_approvals_expiry
    ON mcp_order_approvals(expires_at);