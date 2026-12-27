
from sqlalchemy import text
from database import engine


try:
    with engine.begin() as conn:

        # 1. Check database connection
        result = conn.execute(text("SELECT current_database()"))
        print("Connected to database:", result.scalar())

        # 2. Create carts table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS carts (
                id SERIAL PRIMARY KEY,
                user_id VARCHAR(100) NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """))
        print("carts table ready")

        # 3. Create cart_items table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS cart_items (
                id SERIAL PRIMARY KEY,
                cart_id INTEGER REFERENCES carts(id) ON DELETE CASCADE,
                dish_id VARCHAR(20) REFERENCES dishes(id),
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                UNIQUE(cart_id, dish_id)
            );
        """))
        print("cart_items table ready")

        # 4. Create orders table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS orders (
                id SERIAL PRIMARY KEY,
                user_id VARCHAR(100) NOT NULL,
                total_amount INTEGER NOT NULL,
                status VARCHAR(30) DEFAULT 'confirmed',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """))
        print("orders table ready")

        # 5. Create order_items table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS order_items (
                id SERIAL PRIMARY KEY,
                order_id INTEGER REFERENCES orders(id) ON DELETE CASCADE,
                dish_id VARCHAR(20),
                dish_name VARCHAR(255) NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                price INTEGER NOT NULL,
                subtotal INTEGER NOT NULL
            );
        """))
        print("order_items table ready")


    print("\nAll tables created successfully!")


except Exception as e:
    print("Database error:", e)
