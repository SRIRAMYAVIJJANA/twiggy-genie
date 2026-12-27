from sqlalchemy import text
from database import engine

with engine.begin() as conn:

    conn.execute(text("""
    CREATE TABLE IF NOT EXISTS orders (
        id SERIAL PRIMARY KEY,
        user_id VARCHAR(100) NOT NULL,
        total_amount INTEGER NOT NULL,
        status VARCHAR(30) DEFAULT 'confirmed',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
"""))
print("Cart tables created successfully!")