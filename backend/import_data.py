
import pandas as pd
import json
from pathlib import Path
from database import engine

# Find CSV files
data_folder = Path(__file__).parent / "data"

restaurants = pd.read_csv(data_folder / "restaurants.csv")
dishes = pd.read_csv(data_folder / "dishes.csv")

# Convert missing values in allergens to empty lists.
# Store allergens as JSON text in PostgreSQL.
dishes["allergens"] = dishes["allergens"].apply(
    lambda x: json.dumps(
        [a.strip() for a in x.split(";") if a.strip()]
    ) if pd.notna(x) and x.strip() else "[]"
)

# Import restaurants first because dishes reference them.
restaurants.to_sql(
    "restaurants",
    engine,
    if_exists="append",
    index=False,
    chunksize=100
)

dishes.to_sql(
    "dishes",
    engine,
    if_exists="append",
    index=False,
    chunksize=500
)



with engine.connect() as conn:
    restaurant_count = conn.exec_driver_sql(
        "SELECT COUNT(*) FROM restaurants"
    ).scalar()

    dish_count = conn.exec_driver_sql(
        "SELECT COUNT(*) FROM dishes"
    ).scalar()

