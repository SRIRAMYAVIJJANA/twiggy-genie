from sqlalchemy import text
from database import engine

query = """
SELECT city, COUNT(*) AS restaurant_count
FROM restaurants
GROUP BY city
ORDER BY city;
"""

with engine.connect() as connection:
    rows = connection.execute(text(query)).fetchall()

    for row in rows:
        print(row)
        