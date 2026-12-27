
from sqlalchemy import text
from database import engine

with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT DISTINCT jsonb_array_elements_text(
            allergens::jsonb
        ) AS allergen
        FROM dishes
        ORDER BY allergen
    """))

    

