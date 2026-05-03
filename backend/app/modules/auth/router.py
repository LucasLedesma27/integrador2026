from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.identity import Usuario
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.jwt_tokens import create_access_token
from app.modules.auth.schemas import LoginRequest, RefreshRequest, TokenResponse, UserMeResponse
from app.modules.auth.service import (
    authenticate_user,
    load_role_codes,
    persist_refresh_token,
    revoke_refresh_raw,
    rotate_refresh_raw,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Annotated[Session, Depends(get_db)]) -> TokenResponse:
    user = authenticate_user(db, body.email, body.password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email o contraseña incorrectos")
    roles = load_role_codes(db, user.id)
    access = create_access_token(user_id=user.id, email=user.email, roles=roles)
    refresh = persist_refresh_token(db, user.id)
    db.commit()
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(body: RefreshRequest, db: Annotated[Session, Depends(get_db)]) -> TokenResponse:
    rotated = rotate_refresh_raw(db, body.refresh_token)
    if rotated is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token inválido o expirado")
    user, new_refresh = rotated
    roles = load_role_codes(db, user.id)
    access = create_access_token(user_id=user.id, email=user.email, roles=roles)
    db.commit()
    return TokenResponse(access_token=access, refresh_token=new_refresh)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(body: RefreshRequest, db: Annotated[Session, Depends(get_db)]) -> None:
    if not revoke_refresh_raw(db, body.refresh_token):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Refresh token inválido")
    db.commit()


@router.get("/me", response_model=UserMeResponse)
def me(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[Usuario, Depends(get_current_user)],
) -> UserMeResponse:
    roles = load_role_codes(db, user.id)
    return UserMeResponse(
        id=user.id,
        email=user.email,
        nombre=user.nombre,
        apellido=user.apellido,
        roles=roles,
    )
