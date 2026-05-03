"""
Seed de catálogos y usuario admin. Ejecutar desde la carpeta backend:
  python -m app.db.seed
"""
from __future__ import annotations

import bcrypt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.identity import Rol, Usuario, UsuarioRol
from app.models.sales import EstadoPedido, FormaPago


def _hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def seed_roles(db: Session) -> None:
    roles = [
        ("ADMIN", "Administrador", "Acceso total"),
        ("STOCK", "Stock", "Actualiza stock y disponible"),
        ("PEDIDOS", "Pedidos", "Avanza estados de pedidos"),
        ("CLIENT", "Cliente", "Opera solo sus datos"),
    ]
    for codigo, nombre, desc in roles:
        if db.get(Rol, codigo) is None:
            db.add(Rol(codigo=codigo, nombre=nombre, descripcion=desc))


def seed_formas_pago(db: Session) -> None:
    rows = [
        ("MERCADOPAGO", "Mercado Pago", True),
        ("EFECTIVO", "Efectivo", True),
        ("TRANSFERENCIA", "Transferencia bancaria", True),
    ]
    for codigo, desc, hab in rows:
        if db.get(FormaPago, codigo) is None:
            db.add(FormaPago(codigo=codigo, descripcion=desc, habilitado=hab))


def seed_estados_pedido(db: Session) -> None:
    rows = [
        ("PENDIENTE", "Pendiente", 1, False),
        ("CONFIRMADO", "Confirmado", 2, False),
        ("EN_PREP", "En preparación", 3, False),
        ("EN_CAMINO", "En camino", 4, False),
        ("ENTREGADO", "Entregado", 5, True),
        ("CANCELADO", "Cancelado", 6, True),
    ]
    for codigo, desc, orden, terminal in rows:
        if db.get(EstadoPedido, codigo) is None:
            db.add(EstadoPedido(codigo=codigo, descripcion=desc, orden=orden, es_terminal=terminal))


def seed_admin_user(db: Session, email: str = "admin@foodstore.local", password: str = "Admin123!") -> None:
    stmt = select(Usuario).where(Usuario.email == email)
    if db.execute(stmt).scalar_one_or_none() is not None:
        return
    user = Usuario(
        nombre="Admin",
        apellido="Sistema",
        email=email,
        celular=None,
        password_hash=_hash_password(password),
    )
    db.add(user)
    db.flush()
    db.add(UsuarioRol(usuario_id=user.id, rol_codigo="ADMIN", asignado_por_id=None, expires_at=None))


def run() -> None:
    db = SessionLocal()
    try:
        seed_roles(db)
        seed_formas_pago(db)
        seed_estados_pedido(db)
        seed_admin_user(db)
        db.commit()
        print("Seed OK: roles, formas_pago, estados_pedido, usuario admin@foodstore.local / Admin123!")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run()
