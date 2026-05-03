import time

from jose import jwt

from app.core.config import settings


def create_access_token(*, user_id: int, email: str, roles: list[str]) -> str:
    now = int(time.time())
    exp = now + settings.access_token_expire_minutes * 60
    payload = {
        "sub": str(user_id),
        "email": email,
        "roles": roles,
        "iat": now,
        "exp": exp,
        "typ": "access",
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
