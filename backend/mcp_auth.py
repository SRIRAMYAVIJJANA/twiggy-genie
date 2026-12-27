import os
import hashlib
import asyncio

from datetime import datetime, timezone

from pydantic import AnyHttpUrl
from sqlalchemy import text

from database import engine

from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings


MCP_ISSUER_URL = os.getenv(
    "MCP_ISSUER_URL",
    "http://127.0.0.1:8000"
)

MCP_RESOURCE_URL = os.getenv(
    "MCP_RESOURCE_URL",
    "http://127.0.0.1:8001/mcp"
)


class TwiggyTokenVerifier(TokenVerifier):

    def _verify_token_sync(self, token: str):

        token_hash = hashlib.sha256(
            token.encode("utf-8")
        ).hexdigest()

        with engine.connect() as conn:

            result = conn.execute(
                text("""
    SELECT
        t.user_id,
        t.expires_at,
        p.diet,
        p.allergens,
        p.city,
        p.budget,
        p.address
    FROM mcp_auth_tokens t
    LEFT JOIN mcp_user_profiles p
        ON t.user_id = p.user_id
    WHERE t.token_hash = :token_hash
      AND t.revoked_at IS NULL
      AND t.expires_at > NOW()
"""),
                {"token_hash": token_hash}
            ).mappings().first()

        if not result:
            return None

        return dict(result)

    async def verify_token(self, token: str) -> AccessToken | None:

        profile = await asyncio.to_thread(
            self._verify_token_sync,
            token
        )

        if not profile:
            return None

        expires_at = profile["expires_at"]

        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(
                tzinfo=timezone.utc
            )

        return AccessToken(
            token=token,
            client_id="twiggy-genie",
            scopes=["twiggy:access"],
            expires_at=int(expires_at.timestamp()),
            resource=MCP_RESOURCE_URL,
            subject=str(profile["user_id"]),
            claims={
                "diet": profile["diet"],
                "allergens": profile["allergens"] or [],
                "city": profile["city"],
                "budget": (float(profile["budget"])
                        if profile["budget"] is not None
                        else None),
                "address": profile["address"]
            }
        )


def get_mcp_auth_settings():

    return AuthSettings(
        issuer_url=AnyHttpUrl(MCP_ISSUER_URL),
        resource_server_url=AnyHttpUrl(MCP_RESOURCE_URL),
        required_scopes=["twiggy:access"],
        validate_token_resource=True
    )