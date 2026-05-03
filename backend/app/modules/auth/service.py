from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.identity import RefreshToken, Rol, Usuario, UsuarioRol
from app.modules.auth.jwt_tokens import create_access_token
from app.modules.auth.passwords import verify_password


def load_role_codes(db: Session, user_id: int) -> list[str]:
    stmt = (
        select(Rol.codigo)
        .join(UsuarioRol, UsuarioRol.rol_codigo == Rol.codigo)
        .where(UsuarioRol.usuario_id == user_id)
    )
    return list(db.execute(stmt).scalars().all())


def authenticate_user(db: Session, email: str, password: str) -> Usuario | None:
    stmt = select(Usuario).where(Usuario.email == email, Usuario.deleted_at.is_(None))
    user = db.execute(stmt).scalar_one_or_none()
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user


def persist_refresh_token(db: Session, usuario_id: int) -> str:
    raw = secrets.token_urlsafe(48)
    token_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=settings.refresh_token_expire_days)
    db.add(
        RefreshToken(
            usuario_id=usuario_id,
            token_hash=token_hash,
            expires_at=expires,
            revoked_at=None,
        )
    )
    return raw


def revoke_refresh_raw(db: Session, raw: str) -> bool:
    token_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    row = db.execute(stmt).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if row is None or row.revoked_at is not None or row.expires_at < now:
        return False
    row.revoked_at = now
    return True


def validate_refresh_raw(db: Session, raw: str) -> Usuario | None:
    token_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    row = db.execute(stmt).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if row is None or row.revoked_at is not None or row.expires_at < now:
        return None
    user = db.get(Usuario, row.usuario_id)
    if user is None or user.deleted_at is not None:
        return None
    return user


def rotate_refresh_raw(db: Session, raw: str) -> tuple[Usuario, str] | None:
    user = validate_refresh_raw(db, raw)
    if user is None:
        return None
    if not revoke_refresh_raw(db, raw):
        return None
    new_raw = persist_refresh_token(db, user.id)
    return user, new_raw
