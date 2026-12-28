
from agent.llm import extract_preferences, generate_response, detect_city
from agent.dialogue_engine import plan_mcp_action
from conversation_store import (
    load_conversation,
    save_conversation_turn,
    normalize_conversation_history,
)
from spell_checker import correct_food_spelling
from fastapi import FastAPI, HTTPException, Query, Header
from sqlalchemy import text
from database import engine
from pydantic import BaseModel, Field
from recommendation import recommend_dishes
from fastapi.middleware.cors import CORSMiddleware
from math import radians, sin, cos, sqrt, atan2
from typing import Optional, Literal
from sqlalchemy.exc import IntegrityError
from normalization import (
    normalize_city,
    normalize_diet,
    normalize_allergens,
    normalize_spice,
    normalize_price,
    normalize_cuisine,
    CITIES
)

import hashlib
import json
import secrets
import uuid
import re
import os


# ---------------- REQUEST MODELS ----------------

class EvalTokenRequest(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=1)
    budget: float = Field(ge=0)
    address: Optional[str] = None


class ProfileRequest(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=1)
    budget: float = Field(ge=0)
    address: Optional[str] = None


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class ConversationMessage(BaseModel):
    role: str
    content: str


class CartRequest(BaseModel):
    user_id: str
    dish_id: str
    quantity: int = Field(default=1, gt=0)


class ChatRequest(BaseModel):
    user_message: str
    conversation_id: Optional[str] = None
    conversation_history: list[ConversationMessage] = Field(default_factory=list)
    latitude: float | None = None
    longitude: float | None = None

class MCPPlanRequest(BaseModel):
    user_message: str = Field(min_length=1, max_length=1000)
    candidates: list[dict] = Field(default_factory=list)
    cart_items: list[dict] = Field(default_factory=list)
    conversation_history: list[ConversationMessage] = Field(default_factory=list)



class UpdateCartRequest(BaseModel):
    quantity: int = Field(gt=0)


class OrderApprovalRequest(BaseModel):
    extra_confirmed: bool = False


# ---------------- APPLICATION ----------------

app = FastAPI(title="Twiggy Genie API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://twiggy-genie-nu-eight.vercel.app",
        "https://twiggy-genie-git-fix-dessert-recommendations-twiggy-genie-9d56.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# ---------------- AUTHENTICATION HELPERS ----------------

ACCESS_TOKEN_SECONDS = 3600
REFRESH_TOKEN_SECONDS = 30 * 24 * 60 * 60


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)

    password_hash = hashlib.scrypt(
        password.encode("utf-8"),
        salt=bytes.fromhex(salt),
        n=2**14,
        r=8,
        p=1
    )

    return f"scrypt${salt}${password_hash.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, salt, expected_hash = stored_hash.split("$")

        if algorithm != "scrypt":
            return False

        actual_hash = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt),
            n=2**14,
            r=8,
            p=1
        ).hex()

        return secrets.compare_digest(actual_hash, expected_hash)

    except (ValueError, TypeError):
        return False


def generate_token():
    return secrets.token_urlsafe(32)


def get_token_hash(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def get_authenticated_user_id(authorization: Optional[str]) -> str:

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=401,
            detail="Authentication required"
        )

    token = authorization.split(" ", 1)[1].strip()

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )

    token_hash = get_token_hash(token)

    with engine.connect() as conn:
        user = conn.execute(
            text("""
                SELECT t.user_id
                FROM mcp_auth_tokens t
                JOIN mcp_users u ON u.user_id = t.user_id
                WHERE t.token_hash = :token_hash
                  AND t.revoked_at IS NULL
                  AND t.expires_at > NOW()
                  AND u.is_active = TRUE
            """),
            {"token_hash": token_hash}
        ).mappings().first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired access token"
        )

    return str(user["user_id"])


def issue_tokens(conn, user_id: str):

    access_token = generate_token()
    refresh_token = generate_token()

    conn.execute(
        text("""
            INSERT INTO mcp_auth_tokens (
                token_hash, user_id, expires_at
            )
            VALUES (
                :token_hash,
                :user_id,
                NOW() + INTERVAL '1 hour'
            )
        """),
        {
            "token_hash": get_token_hash(access_token),
            "user_id": user_id
        }
    )

    conn.execute(
        text("""
            INSERT INTO mcp_refresh_tokens (
                token_hash, user_id, expires_at
            )
            VALUES (
                :token_hash,
                :user_id,
                NOW() + INTERVAL '30 days'
            )
        """),
        {
            "token_hash": get_token_hash(refresh_token),
            "user_id": user_id
        }
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_SECONDS
    }


# ---------------- EVALUATION TOKEN ----------------

@app.post("/api/eval/token")
def create_eval_token(request: EvalTokenRequest):

    if os.getenv("ENABLE_EVAL_TOKEN", "false").lower() != "true":
        raise HTTPException(
            status_code=404,
            detail="Not found"
        )

    city = request.city.strip()

    if not city:
        raise HTTPException(
            status_code=422,
            detail="City cannot be empty"
        )

    allergens = [
        item.strip()
        for item in request.allergens
        if item.strip()
    ]

    user_id = str(uuid.uuid4())

    access_token = generate_token()
    token_hash = get_token_hash(access_token)

    # Evaluation accounts are real database users.
    # This ensures they pass the normal authentication checks.
    eval_email = f"eval-{user_id}@twiggy-genie.local"
    random_password_hash = hash_password(generate_token())

    with engine.begin() as conn:

        conn.execute(
            text("""
                INSERT INTO mcp_users (
                    user_id, email, password_hash
                )
                VALUES (
                    :user_id, :email, :password_hash
                )
            """),
            {
                "user_id": user_id,
                "email": eval_email,
                "password_hash": random_password_hash
            }
        )

        conn.execute(
            text("""
                INSERT INTO mcp_user_profiles (
                    user_id, diet, allergens, city, budget, address
                )
                VALUES (
                    :user_id, :diet,
                    CAST(:allergens AS JSONB),
                    :city, :budget, :address
                )
            """),
            {
                "user_id": user_id,
                "diet": request.diet,
                "allergens": json.dumps(allergens),
                "city": city,
                "budget": request.budget,
                "address": request.address
            }
        )

        conn.execute(
            text("""
                INSERT INTO mcp_auth_tokens (
                    token_hash, user_id, expires_at
                )
                VALUES (
                    :token_hash,
                    :user_id,
                    NOW() + INTERVAL '1 hour'
                )
            """),
            {
                "token_hash": token_hash,
                "user_id": user_id
            }
        )

    return {
        "user_id": user_id,
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_SECONDS
    }


# ---------------- GENERAL ----------------

@app.get("/")
def home():
    return {"message": "Welcome to Twiggy Genie!"}


# ---------------- RESTAURANTS ----------------

@app.get("/restaurants")
def get_restaurants(city: str = None):

    query = """
        SELECT id, name, city, cuisine, description,
               rating, is_open, price_band
        FROM restaurants
    """

    params = {}

    if city:
        query += " WHERE LOWER(city) = LOWER(:city)"
        params["city"] = city

    query += " ORDER BY rating DESC"

    with engine.connect() as conn:
        result = conn.execute(text(query), params)
        restaurants = [dict(row) for row in result.mappings()]

    return {"restaurants": restaurants}


@app.get("/restaurants/nearby")
def get_nearby_restaurants(
    latitude: float,
    longitude: float,
    radius: float = 10
):

    query = """
        SELECT DISTINCT
            r.id,
            r.name,
            r.city,
            r.cuisine,
            r.description,
            r.lat,
            r.lng,
            r.rating,
            r.is_open
        FROM restaurants r
        WHERE r.is_open = TRUE
    """

    with engine.connect() as conn:
        result = conn.execute(text(query))
        restaurants = [dict(row) for row in result.mappings()]

    nearby = []

    lat1 = radians(latitude)
    lon1 = radians(longitude)

    for restaurant in restaurants:

        lat2 = radians(float(restaurant["lat"]))
        lon2 = radians(float(restaurant["lng"]))

        dlat = lat2 - lat1
        dlon = lon2 - lon1

        a = (
            sin(dlat / 2) ** 2
            + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
        )

        distance = 6371 * 2 * atan2(
            sqrt(a),
            sqrt(1 - a)
        )

        if distance <= radius:
            restaurant["distance_km"] = round(distance, 2)
            nearby.append(restaurant)

    nearby.sort(key=lambda r: r["distance_km"])

    return {
        "count": len(nearby),
        "radius_km": radius,
        "restaurants": nearby
    }


@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str):

    with engine.connect() as conn:

        restaurant = conn.execute(
            text("SELECT id, name FROM restaurants WHERE id = :id"),
            {"id": restaurant_id}
        ).mappings().first()

        if not restaurant:
            raise HTTPException(
                status_code=404,
                detail="Restaurant not found"
            )

        result = conn.execute(
            text("""
                SELECT id, restaurant_id, name, veg_type,
                       jain_friendly, spice_level, allergens,
                       price, prep_minutes, rating
                FROM dishes
                WHERE restaurant_id = :id
                ORDER BY rating DESC
            """),
            {"id": restaurant_id}
        )

        dishes = [dict(row) for row in result.mappings()]

    return {
        "restaurant": dict(restaurant),
        "menu": dishes
    }


@app.get("/dishes/{dish_id}")
def get_dish(dish_id: str):

    with engine.connect() as conn:
        result = conn.execute(
            text("SELECT * FROM dishes WHERE id = :id"),
            {"id": dish_id}
        ).mappings().first()

    if not result:
        raise HTTPException(
            status_code=404,
            detail="Dish not found"
        )

    return dict(result)


# ---------------- RECOMMENDATIONS ----------------

@app.get("/recommendations")
def get_recommendations(
    city: str,
    diet: str = None,
    max_price: str | None = Query(default=None),
    spice_level: str | None = Query(default=None),
    excluded_allergens: list[str] | None = Query(default=None),
    jain_friendly: bool = False,
    egg_allowed: bool = True,
    open_only: bool = True,
    cuisine: str = None
):

    try:
        city = normalize_city(city)

        if not city:
            raise ValueError("City not recognized")

        diet = normalize_diet(diet) if diet else None
        allergens = normalize_allergens(excluded_allergens)
        spice_level = normalize_spice(spice_level)
        max_price = normalize_price(max_price)
        cuisine = normalize_cuisine(cuisine) if cuisine else None

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    dishes = recommend_dishes(
        city=city,
        diet=diet,
        excluded_allergens=allergens,
        max_price=max_price,
        spice_level=spice_level,
        jain_friendly=jain_friendly,
        egg_allowed=egg_allowed,
        open_only=open_only,
        cuisine=cuisine
    )

    return {
        "count": len(dishes[:10]),
        "recommendations": dishes[:10]
    }


# ---------------- MCP NATURAL-LANGUAGE PLANNING ----------------

@app.post("/mcp/plan")
def plan_cart_action(
    request: MCPPlanRequest,
    authorization: Optional[str] = Header(default=None)
):
    """Interpret a cart request; the authenticated MCP client still executes it."""
    get_authenticated_user_id(authorization)

    candidates = []
    for item in request.candidates[:20]:
        if not isinstance(item, dict):
            continue
        dish_id = item.get("id", item.get("dish_id"))
        if dish_id is None:
            continue
        candidates.append({
            "dish_id": str(dish_id),
            "dish_name": str(item.get("dish_name", item.get("name", "")))[:120],
            "restaurant_name": str(item.get("restaurant_name", ""))[:120],
            "price": item.get("price"),
        })

    cart_items = []
    for item in request.cart_items[:20]:
        if not isinstance(item, dict) or item.get("dish_id") is None:
            continue
        cart_items.append({
            "dish_id": str(item["dish_id"]),
            "dish_name": str(item.get("dish_name", ""))[:120],
            "quantity": item.get("quantity"),
        })

    history = [item.model_dump() for item in request.conversation_history[-8:]]
    plan = plan_mcp_action(
        request.user_message,
        history=history,
        candidates=candidates,
        cart_items=cart_items,
    )
    return {"action": plan}


# ---------------- CONVERSATION ----------------

@app.post("/ask")
def ask_food(
    request: ChatRequest,
    authorization: Optional[str] = Header(default=None)
):

    authenticated_user_id = get_authenticated_user_id(authorization) if authorization else None
    conversation_state = None
    if authenticated_user_id:
        conversation_id, stored_history, conversation_state = load_conversation(
            authenticated_user_id,
            request.conversation_id
        )
        history = (
            stored_history
            if stored_history is not None
            else [item.model_dump() for item in request.conversation_history]
        )
    else:
        conversation_id = request.conversation_id or str(uuid.uuid4())
        history = [item.model_dump() for item in request.conversation_history]

    history = normalize_conversation_history(history)
    original_message = request.user_message.strip()

    # First classify the untouched message. Fuzzy food-vocabulary matching
    # must not rewrite ordinary conversation (for example, a movie question)
    # before the dialogue layer receives it. Known explicit aliases remain
    # available in both modes; only approximate word matching is gated.
    initial_preferences = extract_preferences(
        original_message,
        history,
        previous_preferences=conversation_state
    )
    allow_fuzzy_food_correction = initial_preferences.get("message_type") in (
        "food_request",
        "availability"
    )
    corrected_message, spelling_corrections = correct_food_spelling(
        original_message,
        allow_fuzzy=allow_fuzzy_food_correction
    )

    def finish(payload):
        payload["conversation_id"] = conversation_id
        payload["corrected_message"] = corrected_message
        payload["spelling_corrections"] = spelling_corrections
        if authenticated_user_id:
            save_conversation_turn(
                authenticated_user_id,
                conversation_id,
                history,
                original_message,
                payload.get("message", ""),
                preferences=preferences
            )
        return payload

    # Reuse the first parse when spelling correction made no changes.
    # Re-parse only when aliases or fuzzy matching actually changed the text.
    preferences = (
        extract_preferences(
            corrected_message,
            history,
            previous_preferences=conversation_state
        )
        if spelling_corrections
        else initial_preferences
    )
    current_message_city, _ = detect_city(corrected_message)
    explicitly_requested_city = current_message_city
    explicitly_requested_location = (
        None
        if current_message_city
        else preferences.get("mentioned_location")
    )

    # Load saved account preferences. Message/history values remain
    # higher priority; the profile supplies defaults when a request
    # does not repeat those details.
    saved_profile = None

    if authenticated_user_id:
        with engine.connect() as conn:
            saved_profile = conn.execute(
                text("""
                    SELECT diet, allergens, city, budget, address
                    FROM mcp_user_profiles
                    WHERE user_id = :user_id
                """),
                {"user_id": authenticated_user_id}
            ).mappings().first()

    if saved_profile:
        profile_diet = saved_profile["diet"]

        if preferences.get("diet") is None and profile_diet:
            if profile_diet == "jain":
                preferences["jain_friendly"] = True
            else:
                preferences["diet"] = normalize_diet(profile_diet)

        profile_allergens = saved_profile["allergens"] or []
        if isinstance(profile_allergens, str):
            try:
                profile_allergens = json.loads(profile_allergens)
            except (TypeError, ValueError):
                profile_allergens = []

        preferences["allergens"] = list(dict.fromkeys(
            (preferences.get("allergens") or []) + profile_allergens
        ))

        if (
            not preferences.get("city")
            and not explicitly_requested_location
            and saved_profile["city"]
        ):
            preferences["city"] = saved_profile["city"]

        # A saved budget of 0 means "no default budget" in the profile UI.
        # Do not turn it into a hard SQL price cap of zero.
        if (
            preferences.get("max_price") is None
            and saved_profile["budget"] is not None
            and float(saved_profile["budget"]) > 0
        ):
            preferences["max_price"] = float(saved_profile["budget"])

        # A Jain profile is a standing restriction unless the user
        # explicitly changes that preference in the current message/history.
        conversation_text = " ".join(
            [request.user_message] +
            [item.get("content", "") for item in history if item.get("role") == "user"]
        ).lower()

        if (
            profile_diet == "jain"
            and not re.search(r"\b(not jain|non jain|jain not required)\b", conversation_text)
        ):
            preferences["jain_friendly"] = True

    if preferences["message_type"] not in (
        "food_request",
        "availability"
    ):

        message = generate_response(
            corrected_message,
            history,
            preferences,
            []
        )

        return finish({
            "message": message,
            "recommendations": [],
            "count": 0,
            "preferences": preferences
        })

    # An explicitly mentioned but unsupported location must not silently
    # fall back to the account's saved city or device coordinates.
    if explicitly_requested_location and not explicitly_requested_city:
        supported_cities = ", ".join(CITIES)
        return finish({
            "message": (
                f"I can help with food questions about {explicitly_requested_location}. "
                f"For live restaurant recommendations, my current restaurant database "
                f"covers {supported_cities}. I don't want to show you restaurants from "
                f"the wrong city."
            ),
            "recommendations": [],
            "count": 0,
            "preferences": preferences
        })

    try:
        city = (
            normalize_city(preferences["city"])
            if preferences["city"] else None
        )

        diet = (
            normalize_diet(preferences["diet"])
            if preferences["diet"] else None
        )

        allergens = normalize_allergens(
            preferences["allergens"]
        )

        max_price = normalize_price(
            preferences["max_price"]
        )

        spice_level = normalize_spice(
            preferences["spice_level"]
        )

        cuisine = (
            normalize_cuisine(preferences["cuisine"])
            if preferences["cuisine"] else None
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    restaurant_ids = None
    use_current_coordinates = (
        not explicitly_requested_city
        and not explicitly_requested_location
        and request.latitude is not None
        and request.longitude is not None
    )

    if use_current_coordinates:
        # A live delivery location takes priority over the saved profile city.
        city = None
        nearby_data = get_nearby_restaurants(
            latitude=request.latitude,
            longitude=request.longitude,
            radius=10
        )

        restaurant_ids = [
            restaurant["id"]
            for restaurant in nearby_data["restaurants"]
        ]

        if not restaurant_ids:
            return finish({
                "message": "I couldn't find open restaurants near this delivery location. Would you like to try another location?",
                "recommendations": [],
                "count": 0,
                "preferences": preferences
            })

    elif not city:
        return finish({
            "message": "I'd love to find something for you! Could you share your city or enable location access?",
            "recommendations": [],
            "count": 0,
            "preferences": preferences
        })

    max_delivery_minutes = preferences.get("max_delivery_minutes")

    if max_delivery_minutes is not None and not use_current_coordinates:
        return finish({
            "message": "To check that delivery-time limit accurately, please share your delivery location or enable location access.",
            "recommendations": [],
            "count": 0,
            "preferences": preferences
        })

    dishes = recommend_dishes(
        city=city,
        diet=diet,
        excluded_allergens=allergens,
        max_price=max_price,
        spice_level=spice_level,
        jain_friendly=preferences["jain_friendly"],
        egg_allowed=preferences["egg_allowed"],
        open_only=True,
        cuisine=cuisine,
        restaurant_ids=restaurant_ids,
        origin_latitude=request.latitude if use_current_coordinates else None,
        origin_longitude=request.longitude if use_current_coordinates else None,
        max_delivery_minutes=max_delivery_minutes,
        meal_period=preferences.get("meal_period"),
        food_intent=preferences["food_intent"],
        message_type=preferences["message_type"]
    )

    recommendations = dishes[:10]

    message = generate_response(
        corrected_message,
        history,
        preferences,
        recommendations
    )

    return finish({
        "message": message,
        "excluded_allergens": allergens,
        "max_delivery_minutes": max_delivery_minutes,
        "count": len(recommendations),
        "recommendations": recommendations,
        "preferences": preferences
    })




@app.get("/conversations")
def list_conversations(authorization: Optional[str] = Header(default=None)):
    """List recent, unexpired conversations belonging only to the signed-in user."""
    user_id = get_authenticated_user_id(authorization)

    with engine.connect() as connection:
        rows = connection.execute(
            text("""
                SELECT conversation_id, messages, updated_at
                FROM mcp_conversations
                WHERE user_id = :user_id
                  AND expires_at > NOW()
                ORDER BY updated_at DESC
                LIMIT 50
            """),
            {"user_id": user_id}
        ).mappings().all()

    conversations = []
    for row in rows:
        stored = row["messages"] or []
        if isinstance(stored, str):
            try:
                stored = json.loads(stored)
            except (TypeError, ValueError):
                stored = []
        transcript = [
            item for item in stored
            if isinstance(item, dict) and item.get("role") in ("user", "assistant")
        ]
        user_messages = [
            str(item.get("content", "")).strip()
            for item in transcript
            if item.get("role") == "user" and str(item.get("content", "")).strip()
        ]
        title = user_messages[0] if user_messages else "New conversation"
        if len(title) > 54:
            title = title[:51].rstrip() + "..."
        preview = str(transcript[-1].get("content", "")) if transcript else ""
        if len(preview) > 100:
            preview = preview[:97].rstrip() + "..."
        conversations.append({
            "conversation_id": str(row["conversation_id"]),
            "title": title,
            "preview": preview,
            "updated_at": row["updated_at"]
        })

    return {"conversations": conversations, "count": len(conversations)}


@app.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str, authorization: Optional[str] = Header(default=None)):
    user_id = get_authenticated_user_id(authorization)
    stored_id, messages, _conversation_state = load_conversation(user_id, conversation_id)
    if messages is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"conversation_id": stored_id, "messages": messages}


@app.delete("/conversations")
def delete_all_conversations(authorization: Optional[str] = Header(default=None)):
    """Delete every saved conversation belonging to the authenticated user."""
    user_id = get_authenticated_user_id(authorization)
    with engine.begin() as connection:
        result = connection.execute(
            text("DELETE FROM mcp_conversations WHERE user_id = :user_id"),
            {"user_id": user_id}
        )
    return {
        "message": "All saved conversations deleted",
        "deleted_count": result.rowcount or 0
    }

# ---------------- CART ----------------

@app.post("/cart/add")
def add_to_cart(
    item: CartRequest,
    authorization: Optional[str] = Header(default=None)
):

    authenticated_user_id = get_authenticated_user_id(authorization)

    with engine.begin() as conn:

        dish = conn.execute(
            text("SELECT id FROM dishes WHERE id = :dish_id"),
            {"dish_id": item.dish_id}
        ).first()

        if not dish:
            raise HTTPException(
                status_code=404,
                detail="Dish not found"
            )

        conn.execute(
            text("""
                INSERT INTO carts (user_id)
                VALUES (:user_id)
                ON CONFLICT (user_id) DO NOTHING
            """),
            {"user_id": authenticated_user_id}
        )

        cart = conn.execute(
            text("""
                SELECT id FROM carts
                WHERE user_id = :user_id
            """),
            {"user_id": authenticated_user_id}
        ).first()

        conn.execute(
            text("""
                INSERT INTO cart_items (cart_id, dish_id, quantity)
                VALUES (:cart_id, :dish_id, :quantity)
                ON CONFLICT (cart_id, dish_id)
                DO UPDATE SET
                    quantity = cart_items.quantity + EXCLUDED.quantity
            """),
            {
                "cart_id": cart.id,
                "dish_id": item.dish_id,
                "quantity": item.quantity
            }
        )

    return {
        "message": "Item added to cart successfully",
        "dish_id": item.dish_id,
        "quantity_added": item.quantity
    }


@app.get("/cart/{user_id}")
def get_cart(
    user_id: str,
    authorization: Optional[str] = Header(default=None)
):

    authenticated_user_id = get_authenticated_user_id(authorization)

    if str(user_id) != authenticated_user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot access another user's cart"
        )

    with engine.connect() as conn:

        cart = conn.execute(
            text("SELECT id FROM carts WHERE user_id = :user_id"),
            {"user_id": authenticated_user_id}
        ).mappings().first()

        if not cart:
            return {
                "user_id": authenticated_user_id,
                "items": [],
                "total_amount": 0
            }

        result = conn.execute(
            text("""
                SELECT
                    d.id AS dish_id,
                    d.name AS dish_name,
                    r.name AS restaurant_name,
                    d.price,
                    ci.quantity,
                    (d.price * ci.quantity) AS subtotal
                FROM cart_items ci
                JOIN dishes d ON ci.dish_id = d.id
                JOIN restaurants r ON d.restaurant_id = r.id
                WHERE ci.cart_id = :cart_id
            """),
            {"cart_id": cart["id"]}
        )

        items = [dict(row) for row in result.mappings()]

    total_amount = sum(item["subtotal"] for item in items)

    return {
        "user_id": authenticated_user_id,
        "items": items,
        "total_amount": total_amount
    }


# ---------------- ORDERS ----------------

@app.post("/orders/{user_id}")
def place_order(
    user_id: str,
    authorization: Optional[str] = Header(default=None)
):
    """
    Direct REST ordering is disabled.

    All orders must go through the authenticated MCP workflow:
    preview_order -> explicit approval -> place_order.
    This prevents bypassing confirmation IDs, preview expiry, cart snapshots,
    dietary/allergen validation, restaurant availability, and extra approval.
    """

    # Keep this legacy route in place so older clients receive a clear response
    # instead of silently creating orders without the MCP confirmation checks.
    raise HTTPException(
        status_code=410,
        detail=(
            "Direct REST ordering is disabled. Use Twiggy MCP: "
            "preview your cart, explicitly approve the preview, then call place_order."
        )
    )

@app.get("/orders/{user_id}")
def get_order_history(
    user_id: str,
    authorization: Optional[str] = Header(default=None)
):

    authenticated_user_id = get_authenticated_user_id(authorization)

    if str(user_id) != authenticated_user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot access another user's orders"
        )

    with engine.connect() as conn:

        result = conn.execute(
            text("""
                SELECT
                    id AS order_id,
                    total_amount,
                    status,
                    created_at
                FROM orders
                WHERE user_id = :user_id
                ORDER BY created_at DESC
            """),
            {"user_id": authenticated_user_id}
        )

        orders = [dict(row) for row in result.mappings()]

        for order in orders:

            items_result = conn.execute(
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
                {"order_id": order["order_id"]}
            )

            order["items"] = [
                dict(row) for row in items_result.mappings()
            ]

    return {
        "user_id": authenticated_user_id,
        "orders": orders,
        "count": len(orders)
    }


@app.put("/cart/{user_id}/{dish_id}")
def update_cart_quantity(
    user_id: str,
    dish_id: str,
    item: UpdateCartRequest,
    authorization: Optional[str] = Header(default=None)
):

    authenticated_user_id = get_authenticated_user_id(authorization)

    if str(user_id) != authenticated_user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot modify another user's cart"
        )

    with engine.begin() as conn:

        cart = conn.execute(
            text("SELECT id FROM carts WHERE user_id = :user_id"),
            {"user_id": authenticated_user_id}
        ).mappings().first()

        if not cart:
            raise HTTPException(
                status_code=404,
                detail="Cart not found"
            )

        cart_item = conn.execute(
            text("""
                SELECT id FROM cart_items
                WHERE cart_id = :cart_id AND dish_id = :dish_id
            """),
            {
                "cart_id": cart["id"],
                "dish_id": dish_id
            }
        ).mappings().first()

        if not cart_item:
            raise HTTPException(
                status_code=404,
                detail="Dish not found in cart"
            )

        conn.execute(
            text("""
                UPDATE cart_items
                SET quantity = :quantity
                WHERE cart_id = :cart_id AND dish_id = :dish_id
            """),
            {
                "quantity": item.quantity,
                "cart_id": cart["id"],
                "dish_id": dish_id
            }
        )

    return {
        "message": "Cart quantity updated successfully",
        "user_id": authenticated_user_id,
        "dish_id": dish_id,
        "new_quantity": item.quantity
    }


@app.delete("/cart/{user_id}/{dish_id}")
def remove_cart_item(
    user_id: str,
    dish_id: str,
    authorization: Optional[str] = Header(default=None)
):

    authenticated_user_id = get_authenticated_user_id(authorization)

    if str(user_id) != authenticated_user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot modify another user's cart"
        )

    with engine.begin() as conn:

        cart = conn.execute(
            text("SELECT id FROM carts WHERE user_id = :user_id"),
            {"user_id": authenticated_user_id}
        ).mappings().first()

        if not cart:
            raise HTTPException(
                status_code=404,
                detail="Cart not found"
            )

        result = conn.execute(
            text("""
                DELETE FROM cart_items
                WHERE cart_id = :cart_id
                AND dish_id = :dish_id
            """),
            {
                "cart_id": cart["id"],
                "dish_id": dish_id
            }
        )

        if result.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Dish not found in cart"
            )

    return {
        "message": "Item removed from cart successfully",
        "user_id": authenticated_user_id,
        "dish_id": dish_id
    }


# ---------------- MCP ORDER APPROVAL ----------------

@app.post("/api/orders/{confirmation_id}/approve")
def approve_mcp_order(
    confirmation_id: str,
    request: OrderApprovalRequest,
    authorization: Optional[str] = Header(default=None)
):
    """
    Records explicit approval from the authenticated user.
    The MCP server checks this approval before placing the order.
    """

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=401,
            detail="Bearer token required"
        )

    raw_token = authorization.split(" ", 1)[1].strip()

    if not raw_token:
        raise HTTPException(
            status_code=401,
            detail="Bearer token required"
        )

    token_hash = get_token_hash(raw_token)

    with engine.begin() as conn:

        # Authenticate and verify that the account is active.
        token_row = conn.execute(
            text("""
                SELECT t.user_id
                FROM mcp_auth_tokens t
                JOIN mcp_users u ON u.user_id = t.user_id
                WHERE t.token_hash = :token_hash
                  AND t.revoked_at IS NULL
                  AND t.expires_at > NOW()
                  AND u.is_active = TRUE
            """),
            {"token_hash": token_hash}
        ).mappings().first()

        if not token_row:
            raise HTTPException(
                status_code=401,
                detail="Invalid or expired token"
            )

        user_id = token_row["user_id"]

        confirmation = conn.execute(
            text("""
                SELECT confirmation_id, user_id, cart_id,
                       cart_snapshot, total_amount,
                       expires_at, used_at
                FROM mcp_order_confirmations
                WHERE confirmation_id = :confirmation_id
                  AND user_id = :user_id
                  AND used_at IS NULL
                  AND expires_at > NOW()
                FOR UPDATE
            """),
            {
                "confirmation_id": confirmation_id,
                "user_id": user_id
            }
        ).mappings().first()

        if not confirmation:
            raise HTTPException(
                status_code=404,
                detail="Preview is invalid, expired, already used, or belongs to another user"
            )

        cart = conn.execute(
            text("""
                SELECT id
                FROM carts
                WHERE id = :cart_id
                  AND user_id = :user_id
                FOR UPDATE
            """),
            {
                "cart_id": confirmation["cart_id"],
                "user_id": user_id
            }
        ).mappings().first()

        if not cart:
            raise HTTPException(
                status_code=409,
                detail="Cart changed after preview"
            )

        rows = conn.execute(
            text("""
                SELECT
                    ci.dish_id,
                    ci.quantity,
                    d.price AS unit_price,
                    r.is_open
                FROM cart_items ci
                JOIN dishes d ON d.id = ci.dish_id
                JOIN restaurants r ON r.id = d.restaurant_id
                WHERE ci.cart_id = :cart_id
                ORDER BY ci.dish_id
            """),
            {"cart_id": cart["id"]}
        ).mappings().all()

        if not rows:
            raise HTTPException(
                status_code=409,
                detail="Your cart is empty"
            )

        current_snapshot = [
            {
                "dish_id": row["dish_id"],
                "quantity": int(row["quantity"]),
                "unit_price": int(row["unit_price"])
            }
            for row in rows
        ]

        saved_snapshot = confirmation["cart_snapshot"]

        if isinstance(saved_snapshot, str):
            saved_snapshot = json.loads(saved_snapshot)

        if current_snapshot != saved_snapshot:
            raise HTTPException(
                status_code=409,
                detail="Cart contents changed. Please preview again."
            )

        if any(not row["is_open"] for row in rows):
            raise HTTPException(
                status_code=409,
                detail="A restaurant in your cart is now closed"
            )

        total = sum(
            int(row["quantity"]) * int(row["unit_price"])
            for row in rows
        )

        if total != int(confirmation["total_amount"]):
            raise HTTPException(
                status_code=409,
                detail="Order total changed. Please preview again."
            )

        if total > 2000 and not request.extra_confirmed:
            raise HTTPException(
                status_code=400,
                detail="Orders above ₹2,000 require additional confirmation"
            )

        existing = conn.execute(
            text("""
                SELECT *
                FROM mcp_order_approvals
                WHERE confirmation_id = :confirmation_id
                FOR UPDATE
            """),
            {"confirmation_id": confirmation_id}
        ).mappings().first()

        if existing:
            existing_snapshot = existing["cart_snapshot"]

            if isinstance(existing_snapshot, str):
                existing_snapshot = json.loads(existing_snapshot)

            same_approval = (
                existing["user_id"] == user_id
                and existing["cart_id"] == cart["id"]
                and int(existing["total_amount"]) == total
                and existing_snapshot == current_snapshot
                and bool(existing["extra_confirmed"]) == bool(request.extra_confirmed)
                and existing["consumed_at"] is None
            )

            if same_approval:
                return {
                    "message": "User approval was already recorded",
                    "confirmation_id": confirmation_id,
                    "total_amount": total
                }

            raise HTTPException(
                status_code=409,
                detail="This preview already has a different approval"
            )

        conn.execute(
            text("""
                INSERT INTO mcp_order_approvals (
                    confirmation_id,
                    user_id,
                    cart_id,
                    cart_snapshot,
                    total_amount,
                    extra_confirmed,
                    expires_at
                )
                VALUES (
                    :confirmation_id,
                    :user_id,
                    :cart_id,
                    CAST(:cart_snapshot AS JSONB),
                    :total,
                    :extra_confirmed,
                    :expires_at
                )
            """),
            {
                "confirmation_id": confirmation_id,
                "user_id": user_id,
                "cart_id": cart["id"],
                "cart_snapshot": json.dumps(current_snapshot),
                "total": total,
                "extra_confirmed": bool(request.extra_confirmed),
                "expires_at": confirmation["expires_at"]
            }
        )

    return {
        "message": "User approval recorded successfully",
        "confirmation_id": confirmation_id,
        "total_amount": total,
        "extra_confirmed": bool(request.extra_confirmed)
    }


# ---------------- REGISTRATION ----------------

@app.post("/api/auth/register")
def register(request: RegisterRequest):

    email = request.email.strip().lower()

    if not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        email
    ):
        raise HTTPException(
            status_code=422,
            detail="Enter a valid email address"
        )

    user_id = str(uuid.uuid4())
    password_hash = hash_password(request.password)

    try:
        with engine.begin() as conn:

            conn.execute(
                text("""
                    INSERT INTO mcp_users (
                        user_id,
                        email,
                        password_hash
                    )
                    VALUES (
                        :user_id,
                        :email,
                        :password_hash
                    )
                """),
                {
                    "user_id": user_id,
                    "email": email,
                    "password_hash": password_hash
                }
            )

            tokens = issue_tokens(conn, user_id)

    except IntegrityError as e:
        if getattr(e.orig, "sqlstate", None) == "23505":
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists"
            )
        raise

    return {
        "message": "Account created successfully",
        "user_id": user_id,
        **tokens
    }


# ---------------- LOGIN ----------------

@app.post("/api/auth/login")
def login(request: LoginRequest):

    email = request.email.strip().lower()

    with engine.begin() as conn:

        user = conn.execute(
            text("""
                SELECT user_id, email, password_hash, is_active
                FROM mcp_users
                WHERE email = :email
            """),
            {"email": email}
        ).mappings().first()

        if not user or not verify_password(
            request.password,
            user["password_hash"]
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password"
            )

        if not user["is_active"]:
            raise HTTPException(
                status_code=403,
                detail="This account is inactive"
            )

        tokens = issue_tokens(conn, user["user_id"])

    return {
        "message": "Login successful",
        "user_id": user["user_id"],
        "email": user["email"],
        **tokens
    }


# ---------------- REFRESH TOKEN ----------------

@app.post("/api/auth/refresh")
def refresh_access_token(request: RefreshRequest):

    old_refresh_token = request.refresh_token.strip()

    if not old_refresh_token:
        raise HTTPException(
            status_code=401,
            detail="Refresh token required"
        )

    old_hash = get_token_hash(old_refresh_token)

    with engine.begin() as conn:

        token_row = conn.execute(
            text("""
                SELECT user_id
                FROM mcp_refresh_tokens
                WHERE token_hash = :token_hash
                  AND revoked_at IS NULL
                  AND expires_at > NOW()
                FOR UPDATE
            """),
            {"token_hash": old_hash}
        ).mappings().first()

        if not token_row:
            raise HTTPException(
                status_code=401,
                detail="Invalid or expired refresh token"
            )

        user = conn.execute(
            text("""
                SELECT is_active
                FROM mcp_users
                WHERE user_id = :user_id
            """),
            {"user_id": token_row["user_id"]}
        ).mappings().first()

        if not user or not user["is_active"]:
            raise HTTPException(
                status_code=403,
                detail="Account is inactive"
            )

        # Rotate the refresh token.
        conn.execute(
            text("""
                UPDATE mcp_refresh_tokens
                SET revoked_at = NOW()
                WHERE token_hash = :token_hash
            """),
            {"token_hash": old_hash}
        )

        tokens = issue_tokens(conn, token_row["user_id"])

    return {
        "message": "Token refreshed successfully",
        "user_id": token_row["user_id"],
        **tokens
    }


# ---------------- LOGOUT ----------------

@app.post("/api/auth/logout")
def logout(
    request: RefreshRequest,
    authorization: Optional[str] = Header(default=None)
):
    """
    Revoke the current access token and its associated refresh token.
    The frontend clears its local session after calling this endpoint.
    """

    authenticated_user_id = get_authenticated_user_id(authorization)

    access_token = authorization.split(" ", 1)[1].strip()
    access_token_hash = get_token_hash(access_token)
    refresh_token_hash = get_token_hash(request.refresh_token.strip())

    with engine.begin() as conn:
        conn.execute(
            text("""
                UPDATE mcp_auth_tokens
                SET revoked_at = NOW()
                WHERE token_hash = :token_hash
                  AND user_id = :user_id
                  AND revoked_at IS NULL
            """),
            {
                "token_hash": access_token_hash,
                "user_id": authenticated_user_id
            }
        )

        conn.execute(
            text("""
                UPDATE mcp_refresh_tokens
                SET revoked_at = NOW()
                WHERE token_hash = :token_hash
                  AND user_id = :user_id
                  AND revoked_at IS NULL
            """),
            {
                "token_hash": refresh_token_hash,
                "user_id": authenticated_user_id
            }
        )

    return {"message": "Logged out successfully"}


# ---------------- PROFILE ----------------

@app.put("/api/profile")
def save_profile(
    request: ProfileRequest,
    authorization: Optional[str] = Header(default=None)
):

    authenticated_user_id = get_authenticated_user_id(authorization)

    with engine.begin() as conn:

        conn.execute(
            text("""
                INSERT INTO mcp_user_profiles (
                    user_id, diet, allergens, city, budget, address
                )
                VALUES (
                    :user_id, :diet, CAST(:allergens AS JSONB),
                    :city, :budget, :address
                )
                ON CONFLICT (user_id)
                DO UPDATE SET
                    diet = EXCLUDED.diet,
                    allergens = EXCLUDED.allergens,
                    city = EXCLUDED.city,
                    budget = EXCLUDED.budget,
                    address = EXCLUDED.address
            """),
            {
                "user_id": authenticated_user_id,
                "diet": request.diet,
                "allergens": json.dumps(request.allergens),
                "city": request.city.strip(),
                "budget": request.budget,
                "address": request.address
            }
        )

    return {
        "message": "Profile saved successfully",
        "profile_completed": True
    }


@app.get("/api/profile")
def get_profile(
    authorization: Optional[str] = Header(default=None)
):

    authenticated_user_id = get_authenticated_user_id(authorization)

    with engine.connect() as conn:

        profile = conn.execute(
            text("""
                SELECT diet, allergens, city, budget, address
                FROM mcp_user_profiles
                WHERE user_id = :user_id
            """),
            {"user_id": authenticated_user_id}
        ).mappings().first()

    if not profile or profile["diet"] is None:
        return {"profile_completed": False}

    return {
        "profile_completed": True,
        "profile": {
            "diet": profile["diet"],
            "allergens": profile["allergens"] or [],
            "city": profile["city"],
            "budget": float(profile["budget"]) if profile["budget"] is not None else None,
            "address": profile["address"]
        }
    }
