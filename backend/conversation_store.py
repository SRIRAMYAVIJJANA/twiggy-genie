"""Authenticated conversation persistence for Twiggy Genie."""
import json
import uuid
from sqlalchemy import text
from database import engine


def load_conversation(user_id: str, conversation_id: str | None = None):
    if not conversation_id:
        return str(uuid.uuid4()), None
    try:
        normalized_id = str(uuid.UUID(str(conversation_id)))
    except (ValueError, TypeError, AttributeError):
        return str(uuid.uuid4()), None

    with engine.connect() as connection:
        row = connection.execute(
            text("""
                SELECT messages FROM mcp_conversations
                WHERE conversation_id = :conversation_id
                  AND user_id = :user_id AND expires_at > NOW()
            """),
            {"conversation_id": normalized_id, "user_id": user_id}
        ).mappings().first()

    if not row:
        return str(uuid.uuid4()), None
    messages = row["messages"] or []
    if isinstance(messages, str):
        try:
            messages = json.loads(messages)
        except (TypeError, ValueError):
            messages = []
    messages = [
        {"role": item.get("role"), "content": str(item.get("content", ""))}
        for item in messages
        if isinstance(item, dict) and item.get("role") in ("user", "assistant")
    ]
    return normalized_id, messages[-40:]


def save_conversation_turn(user_id, conversation_id, previous_messages, user_message, assistant_message):
    messages = list(previous_messages or [])[-38:]
    messages.extend([
        {"role": "user", "content": str(user_message)},
        {"role": "assistant", "content": str(assistant_message)}
    ])
    messages = [
        {"role": item.get("role"), "content": str(item.get("content", ""))}
        for item in messages
        if isinstance(item, dict) and item.get("role") in ("user", "assistant")
    ][-40:]

    with engine.begin() as connection:
        connection.execute(
            text("""
                INSERT INTO mcp_conversations
                    (conversation_id, user_id, messages, updated_at, expires_at)
                VALUES
                    (:conversation_id, :user_id, CAST(:messages AS JSONB),
                     NOW(), NOW() + INTERVAL '30 days')
                ON CONFLICT (conversation_id) DO UPDATE SET
                    messages = EXCLUDED.messages,
                    updated_at = NOW(),
                    expires_at = NOW() + INTERVAL '30 days'
                WHERE mcp_conversations.user_id = EXCLUDED.user_id
            """),
            {
                "conversation_id": conversation_id,
                "user_id": user_id,
                "messages": json.dumps(messages)
            }
        )
