from sqlalchemy import text
from database import engine

with engine.begin() as conn:
    conn.execute(text("""
        ALTER TABLE dishes
        DROP CONSTRAINT dishes_spice_level_check;
    """))

    conn.execute(text("""
        ALTER TABLE dishes
        ADD CONSTRAINT dishes_spice_level_check
        CHECK (spice_level BETWEEN 0 AND 5);
    """))
    

