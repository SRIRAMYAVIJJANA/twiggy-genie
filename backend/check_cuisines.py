from sqlalchemy import text
from database import engine

with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT DISTINCT cuisine
        FROM restaurants
        ORDER BY cuisine
    """))

