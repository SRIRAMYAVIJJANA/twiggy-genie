from sqlalchemy import text
from database import engine

with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT veg_type, jain_friendly, COUNT(*)
        FROM dishes
        GROUP BY veg_type, jain_friendly
        ORDER BY veg_type, jain_friendly
    """))

