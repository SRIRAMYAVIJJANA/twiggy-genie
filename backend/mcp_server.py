from mcp.server.transport_security import TransportSecuritySettings
import json
import uuid
from starlette.middleware.cors import CORSMiddleware
from sqlalchemy import text
from database import engine
from mcp.server.mcpserver import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from starlette.middleware.cors import CORSMiddleware
from mcp_auth import (
    TwiggyTokenVerifier,
    get_mcp_auth_settings
)


mcp = MCPServer(
    "Twiggy Genie",
    token_verifier=TwiggyTokenVerifier(),
    auth=get_mcp_auth_settings()
)


@mcp.tool()
def ping() -> dict:
    """Check MCP connectivity and authenticated user identity."""

    access_token = get_access_token()

    return {
        "message": "Twiggy Genie MCP server is running!",
        "user_id": access_token.subject
    }


def normalize_values(value):
    """Normalize JSON/list/comma-separated allergen values."""

    if value is None:
        return set()

    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                value = parsed
            else:
                value = [value]
        except (json.JSONDecodeError, TypeError):
            value = value.split(",")

    if not isinstance(value, (list, tuple, set)):
        value = [value]

    return {
        str(item).strip().lower()
        for item in value
        if item is not None and str(item).strip()
    }


def validate_dish_constraints(dish, claims):
    """
    Check a dish against the authenticated user's diet and allergens.
    Returns None when permitted, otherwise a descriptive error.
    """

    diet = str(claims.get("diet", "")).strip().lower()
    veg_type = str(dish.get("veg_type") or "").strip().lower()

    veg_types = {"veg", "vegetarian"}
    egg_types = {"egg", "eggetarian", "ovo-vegetarian"}

    if diet == "veg":
        if veg_type not in veg_types:
            return "This dish does not meet your vegetarian dietary preference."

    elif diet == "jain":
        if veg_type not in veg_types or dish.get("jain_friendly") is not True:
            return "This dish does not meet your Jain dietary preference."

    elif diet == "eggetarian":
        if veg_type not in veg_types | egg_types:
            return "This dish does not meet your eggetarian dietary preference."

    elif diet != "nonveg":
        return "Unable to verify your dietary profile. Please update your profile."

    user_allergens = normalize_values(claims.get("allergens"))
    dish_allergens = normalize_values(dish.get("allergens"))
    conflicts = user_allergens.intersection(dish_allergens)

    if conflicts:
        return {
            "message": "This dish contains allergens in your restricted list.",
            "conflicting_allergens": sorted(conflicts)
        }

    return None


@mcp.tool()
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    max_price_band: int | None = None,
    open_only: bool = True
) -> dict:
    """
    Search restaurants using city, cuisine, rating and price filters.
    Uses the authenticated user's saved city when no city is provided.
    """

    access_token = get_access_token()
    claims = access_token.claims or {}

    selected_city = city.strip() if city else claims.get("city")

    query = text("""
        SELECT
            id,
            name,
            city,
            cuisine,
            rating,
            is_open,
            price_band
        FROM restaurants
        WHERE
            (:city IS NULL OR LOWER(city) = LOWER(:city))
            AND (
                :cuisine IS NULL
                OR cuisine ILIKE '%' || :cuisine || '%'
            )
            AND (
                :min_rating IS NULL
                OR rating >= :min_rating
            )
            AND (
                :max_price_band IS NULL
                OR price_band <= :max_price_band
            )
            AND (
                :open_only = FALSE
                OR is_open = TRUE
            )
        ORDER BY rating DESC
        LIMIT 20
    """)

    with engine.connect() as connection:
        rows = connection.execute(
            query,
            {
                "city": selected_city,
                "cuisine": cuisine,
                "min_rating": min_rating,
                "max_price_band": max_price_band,
                "open_only": open_only
            }
        ).mappings().all()

    return {
        "restaurants": [dict(row) for row in rows],
        "count": len(rows)
    }


@mcp.tool()
def get_menu(restaurant_id: str) -> dict:
    """
    Retrieve all dishes from a restaurant.
    Does not assume dish availability.
    """

    query = text("""
        SELECT
            id,
            restaurant_id,
            name,
            veg_type,
            jain_friendly,
            spice_level,
            allergens,
            price,
            prep_minutes,
            rating
        FROM dishes
        WHERE restaurant_id = :restaurant_id
        ORDER BY name
    """)

    with engine.connect() as connection:

        restaurant = connection.execute(
            text("""
                SELECT id, name, city, is_open
                FROM restaurants
                WHERE id = :restaurant_id
            """),
            {"restaurant_id": restaurant_id}
        ).mappings().first()

        if not restaurant:
            return {
                "error": "Restaurant not found",
                "restaurant_id": restaurant_id
            }

        dishes = connection.execute(
            query,
            {"restaurant_id": restaurant_id}
        ).mappings().all()

    return {
        "restaurant": dict(restaurant),
        "dishes": [dict(dish) for dish in dishes],
        "count": len(dishes)
    }


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """
    Add a dish to the authenticated user's cart.
    """

    if quantity <= 0:
        return {"error": "Quantity must be greater than zero"}

    access_token = get_access_token()
    user_id = access_token.subject

    with engine.begin() as connection:

        dish = connection.execute(
            text("""
                SELECT
                    id,
                    name,
                    price,
                    restaurant_id,
                    veg_type,
                    jain_friendly,
                    allergens
                FROM dishes
                WHERE id = :dish_id
            """),
            {"dish_id": dish_id}
        ).mappings().first()

        if not dish:
            return {"error": "Dish not found"}

        restriction_error = validate_dish_constraints(
            dish,
            access_token.claims or {}
        )

        if restriction_error:
            return {
                "error": "Dietary restriction check failed",
                "details": restriction_error
            }

        cart = connection.execute(
            text("""
                SELECT id
                FROM carts
                WHERE user_id = :user_id
                ORDER BY id DESC
                LIMIT 1
                FOR UPDATE
            """),
            {"user_id": user_id}
        ).mappings().first()

        if cart:
            cart_id = cart["id"]
        else:
            cart_id = connection.execute(
                text("""
                    INSERT INTO carts (user_id)
                    VALUES (:user_id)
                    RETURNING id
                """),
                {"user_id": user_id}
            ).scalar_one()

        existing_item = connection.execute(
            text("""
                SELECT id, quantity
                FROM cart_items
                WHERE cart_id = :cart_id
                  AND dish_id = :dish_id
            """),
            {
                "cart_id": cart_id,
                "dish_id": dish_id
            }
        ).mappings().first()

        if existing_item:
            new_quantity = existing_item["quantity"] + quantity

            connection.execute(
                text("""
                    UPDATE cart_items
                    SET quantity = :quantity
                    WHERE id = :item_id
                """),
                {
                    "quantity": new_quantity,
                    "item_id": existing_item["id"]
                }
            )
        else:
            new_quantity = quantity

            connection.execute(
                text("""
                    INSERT INTO cart_items (
                        cart_id, dish_id, quantity
                    )
                    VALUES (
                        :cart_id, :dish_id, :quantity
                    )
                """),
                {
                    "cart_id": cart_id,
                    "dish_id": dish_id,
                    "quantity": quantity
                }
            )

    return {
        "message": "Dish added to cart",
        "user_id": user_id,
        "cart_id": cart_id,
        "dish_id": dish_id,
        "dish_name": dish["name"],
        "quantity": new_quantity,
        "unit_price": dish["price"],
        "subtotal": dish["price"] * new_quantity
    }


@mcp.tool()
def view_cart() -> dict:
    """
    View the authenticated user's cart and its total.
    """

    access_token = get_access_token()
    user_id = access_token.subject

    with engine.connect() as connection:

        cart = connection.execute(
            text("""
                SELECT id
                FROM carts
                WHERE user_id = :user_id
                ORDER BY id DESC
                LIMIT 1
            """),
            {"user_id": user_id}
        ).mappings().first()

        if not cart:
            return {
                "user_id": user_id,
                "items": [],
                "item_count": 0,
                "total_amount": 0
            }

        rows = connection.execute(
            text("""
                SELECT
                    ci.dish_id,
                    d.name AS dish_name,
                    r.name AS restaurant_name,
                    ci.quantity,
                    d.price AS unit_price,
                    ci.quantity * d.price AS subtotal
                FROM cart_items ci
                JOIN dishes d
                    ON ci.dish_id = d.id
                JOIN restaurants r
                    ON d.restaurant_id = r.id
                WHERE ci.cart_id = :cart_id
                ORDER BY d.name
            """),
            {"cart_id": cart["id"]}
        ).mappings().all()

    items = [dict(row) for row in rows]

    return {
        "user_id": user_id,
        "cart_id": cart["id"],
        "items": items,
        "item_count": len(items),
        "total_amount": sum(
            item["subtotal"] for item in items
        )
    }


@mcp.tool()
def set_cart_item_quantity(dish_id: str, quantity: int) -> dict:
    """Set a cart dish to an exact quantity; zero removes it."""

    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 0:
        return {"error": "Quantity must be a whole number greater than or equal to zero"}

    access_token = get_access_token()
    user_id = access_token.subject

    with engine.begin() as connection:
        cart = connection.execute(
            text("""
                SELECT id
                FROM carts
                WHERE user_id = :user_id
                ORDER BY id DESC
                LIMIT 1
                FOR UPDATE
            """),
            {"user_id": user_id}
        ).mappings().first()

        if not cart:
            return {"error": "Your cart is empty"}

        item = connection.execute(
            text("""
                SELECT ci.id, ci.quantity, d.name AS dish_name, d.price
                FROM cart_items ci
                JOIN dishes d ON d.id = ci.dish_id
                WHERE ci.cart_id = :cart_id AND ci.dish_id = :dish_id
                FOR UPDATE OF ci
            """),
            {"cart_id": cart["id"], "dish_id": dish_id}
        ).mappings().first()

        if not item:
            return {"error": "Dish is not in your cart"}

        if quantity == 0:
            connection.execute(
                text("DELETE FROM cart_items WHERE id = :item_id"),
                {"item_id": item["id"]}
            )
            return {
                "message": "Dish removed from cart",
                "dish_id": dish_id,
                "dish_name": item["dish_name"],
                "quantity": 0,
                "removed": True
            }

        connection.execute(
            text("""
                UPDATE cart_items
                SET quantity = :quantity
                WHERE id = :item_id
            """),
            {"quantity": quantity, "item_id": item["id"]}
        )

        return {
            "message": "Cart quantity updated",
            "dish_id": dish_id,
            "dish_name": item["dish_name"],
            "quantity": quantity,
            "unit_price": item["price"],
            "subtotal": item["price"] * quantity,
            "removed": False
        }


def get_cart_rows(connection, cart_id):

    return connection.execute(
        text("""
            SELECT
                ci.dish_id,
                d.name AS dish_name,
                d.restaurant_id,
                d.veg_type,
                d.jain_friendly,
                d.allergens,
                r.name AS restaurant_name,
                r.is_open,
                ci.quantity,
                d.price AS unit_price,
                ci.quantity * d.price AS subtotal
            FROM cart_items ci
            JOIN dishes d ON ci.dish_id = d.id
            JOIN restaurants r ON d.restaurant_id = r.id
            WHERE ci.cart_id = :cart_id
            ORDER BY ci.dish_id
            FOR UPDATE OF ci
        """),
        {"cart_id": cart_id}
    ).mappings().all()


def create_cart_snapshot(rows):

    return [
        {
            "dish_id": row["dish_id"],
            "quantity": int(row["quantity"]),
            "unit_price": int(row["unit_price"])
        }
        for row in rows
    ]


@mcp.tool()
def preview_order() -> dict:
    """Preview the authenticated user's order before confirmation."""

    access_token = get_access_token()
    user_id = access_token.subject
    claims = access_token.claims or {}

    with engine.begin() as connection:

        cart = connection.execute(
            text("""
                SELECT id
                FROM carts
                WHERE user_id = :user_id
                ORDER BY id DESC
                LIMIT 1
                FOR UPDATE
            """),
            {"user_id": user_id}
        ).mappings().first()

        if not cart:
            return {"error": "Your cart is empty"}

        rows = get_cart_rows(connection, cart["id"])

        if not rows:
            return {"error": "Your cart is empty"}

        for row in rows:
            restriction_error = validate_dish_constraints(row, claims)

            if restriction_error:
                return {
                    "error": "Your cart contains a dish that violates your dietary restrictions.",
                    "dish_name": row["dish_name"],
                    "details": restriction_error
                }

        closed = [
            row["restaurant_name"]
            for row in rows
            if not row["is_open"]
        ]

        if closed:
            return {
                "error": "Cannot order from closed restaurants",
                "restaurants": list(set(closed))
            }

        total = sum(row["subtotal"] for row in rows)

        confirmation_id = str(uuid.uuid4())

        snapshot = create_cart_snapshot(rows)

        connection.execute(
            text("""
                INSERT INTO mcp_order_confirmations (
                    confirmation_id,
                    user_id,
                    cart_id,
                    cart_snapshot,
                    total_amount,
                    expires_at
                )
                VALUES (
                    :confirmation_id,
                    :user_id,
                    :cart_id,
                    CAST(:snapshot AS JSONB),
                    :total,
                    NOW() + INTERVAL '5 minutes'
                )
            """),
            {
                "confirmation_id": confirmation_id,
                "user_id": user_id,
                "cart_id": cart["id"],
                "snapshot": json.dumps(snapshot),
                "total": total
            }
        )

    return {
        "message": "Order preview generated. Await explicit user confirmation.",
        "confirmation_id": confirmation_id,
        "expires_in_seconds": 300,
        "items": [dict(row) for row in rows],
        "total_amount": total,
        "requires_explicit_confirmation": True,
        "requires_extra_confirmation": total > 2000
    }


@mcp.tool()
def place_order(confirmation_id: str) -> dict:
    """Place an order only after the frontend has recorded human approval."""

    access_token = get_access_token()
    user_id = access_token.subject
    claims = access_token.claims or {}

    with engine.begin() as connection:
        # Lock the preview first. The approval endpoint uses the same lock order.
        confirmation = connection.execute(
            text("""
                SELECT *
                FROM mcp_order_confirmations
                WHERE confirmation_id = :confirmation_id
                  AND user_id = :user_id
                  AND used_at IS NULL
                  AND expires_at > NOW()
                FOR UPDATE
            """),
            {"confirmation_id": confirmation_id, "user_id": user_id}
        ).mappings().first()

        if not confirmation:
            return {"error": "Invalid, expired, or already used confirmation"}

        approval = connection.execute(
            text("""
                SELECT *
                FROM mcp_order_approvals
                WHERE confirmation_id = :confirmation_id
                  AND user_id = :user_id
                  AND consumed_at IS NULL
                  AND expires_at > NOW()
                FOR UPDATE
            """),
            {"confirmation_id": confirmation_id, "user_id": user_id}
        ).mappings().first()

        if not approval:
            return {
                "error": "Human approval is missing or expired. Show the order preview and ask the user to confirm."
            }

        if (
            approval["cart_id"] != confirmation["cart_id"]
            or int(approval["total_amount"]) != int(confirmation["total_amount"])
        ):
            return {"error": "Approval does not match this order preview"}

        approved_snapshot = approval["cart_snapshot"]
        confirmation_snapshot = confirmation["cart_snapshot"]
        if isinstance(approved_snapshot, str):
            approved_snapshot = json.loads(approved_snapshot)
        if isinstance(confirmation_snapshot, str):
            confirmation_snapshot = json.loads(confirmation_snapshot)
        if approved_snapshot != confirmation_snapshot:
            return {"error": "Approval does not match the previewed cart"}

        cart = connection.execute(
            text("""
                SELECT id
                FROM carts
                WHERE user_id = :user_id
                ORDER BY id DESC
                LIMIT 1
                FOR UPDATE
            """),
            {"user_id": user_id}
        ).mappings().first()

        if not cart or cart["id"] != confirmation["cart_id"]:
            return {"error": "Cart changed after preview"}

        rows = get_cart_rows(connection, cart["id"])
        if not rows:
            return {"error": "Your cart is empty"}

        for row in rows:
            restriction_error = validate_dish_constraints(row, claims)
            if restriction_error:
                return {
                    "error": "Order blocked because a dish violates your dietary restrictions.",
                    "dish_name": row["dish_name"],
                    "details": restriction_error
                }

        current_snapshot = create_cart_snapshot(rows)
        if current_snapshot != confirmation_snapshot:
            return {"error": "Cart contents changed. Please preview again."}

        if any(not row["is_open"] for row in rows):
            return {"error": "A restaurant in your cart is now closed"}

        total = sum(row["subtotal"] for row in rows)
        if total != confirmation["total_amount"] or total != approval["total_amount"]:
            return {"error": "Order total changed. Please preview again."}

        if total > 2000 and not approval["extra_confirmed"]:
            return {"error": "Additional confirmation is required for orders above ₹2,000"}

        order_id = connection.execute(
            text("""
                INSERT INTO orders (user_id, total_amount, status)
                VALUES (:user_id, :total, 'PLACED')
                RETURNING id
            """),
            {"user_id": user_id, "total": total}
        ).scalar_one()

        for row in rows:
            connection.execute(
                text("""
                    INSERT INTO order_items (
                        order_id, dish_id, dish_name, quantity, price, subtotal
                    )
                    VALUES (
                        :order_id, :dish_id, :dish_name,
                        :quantity, :price, :subtotal
                    )
                """),
                {
                    "order_id": order_id,
                    "dish_id": row["dish_id"],
                    "dish_name": row["dish_name"],
                    "quantity": row["quantity"],
                    "price": row["unit_price"],
                    "subtotal": row["subtotal"]
                }
            )

        connection.execute(
            text("DELETE FROM cart_items WHERE cart_id = :cart_id"),
            {"cart_id": cart["id"]}
        )

        connection.execute(
            text("""
                UPDATE mcp_order_confirmations
                SET used_at = NOW()
                WHERE confirmation_id = :confirmation_id
            """),
            {"confirmation_id": confirmation_id}
        )

        connection.execute(
            text("""
                UPDATE mcp_order_approvals
                SET consumed_at = NOW()
                WHERE confirmation_id = :confirmation_id
            """),
            {"confirmation_id": confirmation_id}
        )

    return {
        "message": "Order placed successfully",
        "order_id": order_id,
        "status": "PLACED",
        "total_amount": total
    }


@mcp.tool()
def track_order(order_id: int) -> dict:
    """Track an order belonging to the authenticated user."""

    access_token = get_access_token()
    user_id = access_token.subject

    with engine.connect() as connection:

        order = connection.execute(
            text("""
                SELECT id, total_amount, status, created_at
                FROM orders
                WHERE id = :order_id
                  AND user_id = :user_id
            """),
            {
                "order_id": order_id,
                "user_id": user_id
            }
        ).mappings().first()

        if not order:
            return {"error": "Order not found"}

        items = connection.execute(
            text("""
                SELECT
                    dish_id,
                    dish_name,
                    quantity,
                    price,
                    subtotal
                FROM order_items
                WHERE order_id = :order_id
            """),
            {"order_id": order_id}
        ).mappings().all()

    return {
        "order": dict(order),
        "items": [dict(item) for item in items]
    }


@mcp.tool()
def cancel_order(order_id: int) -> dict:
    """Cancel an order belonging to the authenticated user."""

    access_token = get_access_token()
    user_id = access_token.subject

    with engine.begin() as connection:

        order = connection.execute(
            text("""
                SELECT id, status
                FROM orders
                WHERE id = :order_id
                  AND user_id = :user_id
                FOR UPDATE
            """),
            {
                "order_id": order_id,
                "user_id": user_id
            }
        ).mappings().first()

        if not order:
            return {"error": "Order not found"}

        if order["status"] not in ("PLACED", "ACCEPTED"):
            return {
                "error": "This order can no longer be cancelled",
                "current_status": order["status"]
            }

        connection.execute(
            text("""
                UPDATE orders
                SET status = 'CANCELLED'
                WHERE id = :order_id
            """),
            {"order_id": order_id}
        )

    return {
        "message": "Order cancelled successfully",
        "order_id": order_id,
        "status": "CANCELLED"
    }


app = mcp.streamable_http_app(
    transport_security=TransportSecuritySettings(
        allowed_hosts=[
            "twiggy-genie-mcp-5xph.onrender.com",
            "twiggy-genie-mcp-5xph.onrender.com:*"
        ],
        allowed_origins=[
            "https://twiggy-genie-nu-eight.vercel.app",
            "http://localhost:5173",
            "http://127.0.0.1:5173"
        ]
    )
)

app = CORSMiddleware(
    app,
    allow_origins=[
        "https://twiggy-genie-nu-eight.vercel.app",
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[
        "Mcp-Session-Id",
        "Mcp-Protocol-Version"
    ]
)
