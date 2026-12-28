"""Authenticated conversation persistence for Twiggy Genie."""
import json
import uuid
from sqlalchemy import text
from database import engine


_STATE_ROLE = "__twiggy_state__"
_HISTORY_LIMIT = 40


def normalize_conversation_history(messages, limit=_HISTORY_LIMIT):
    """Keep only valid user/assistant turns and bound transcript size."""
    normalized = []
    for item in messages or []:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        if role not in ("user", "assistant"):
            continue
        normalized.append({
            "role": role,
            "content": str(item.get("content", ""))
        })
    return normalized[-limit:]


def load_conversation(user_id: str, conversation_id: str | None = None):
    if not conversation_id:
        return str(uuid.uuid4()), None, None
    try:
        normalized_id = str(uuid.UUID(str(conversation_id)))
    except (ValueError, TypeError, AttributeError):
        return str(uuid.uuid4()), None, None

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
        return str(uuid.uuid4()), None, None

    stored = row["messages"] or []
    if isinstance(stored, str):
        try:
            stored = json.loads(stored)
        except (TypeError, ValueError):
            stored = []

    state = None
    transcript = []
    for item in stored if isinstance(stored, list) else []:
        if not isinstance(item, dict):
            continue
        if item.get("role") == _STATE_ROLE:
            candidate = item.get("content")
            if isinstance(candidate, str):
                try:
                    candidate = json.loads(candidate)
                except (TypeError, ValueError):
                    candidate = None
            if isinstance(candidate, dict):
                state = candidate
            continue
        transcript.append(item)

    return normalized_id, normalize_conversation_history(transcript), state


def save_conversation_turn(
    user_id,
    conversation_id,
    previous_messages,
    user_message,
    assistant_message,
    preferences=None
):
    messages = normalize_conversation_history(previous_messages, limit=37)
    messages.extend([
        {"role": "user", "content": str(user_message)},
        {"role": "assistant", "content": str(assistant_message)}
    ])

    # Reserve one JSONB entry for compact active preference state. This avoids
    # losing standing restrictions merely because old chat turns are trimmed.
    stored_messages = messages[-39:]
    if isinstance(preferences, dict):
        stored_messages.append({
            "role": _STATE_ROLE,
            "content": preferences
        })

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
                "messages": json.dumps(stored_messages)
            }
        )
