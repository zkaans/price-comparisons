from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from backend.config import Settings

from .errors import Problem

hasher = PasswordHash.recommended()


def sign(uid: int, settings: Settings) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(uid),
            "iat": now,
            "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
        },
        settings.jwt_secret_key.get_secret_value(),
        algorithm="HS256",
    )


def decode(token: str, settings: Settings) -> tuple[int, int]:
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
        uid = int(claims["sub"])
        if uid < 1:
            raise ValueError
        return uid, int(claims["exp"])
    except (jwt.InvalidTokenError, TypeError, ValueError, OverflowError):
        raise Problem(401, "Invalid or expired token") from None
