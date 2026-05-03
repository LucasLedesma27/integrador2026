from __future__ import annotations

import math
from datetime import datetime, timezone

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models.catalog import Ingrediente


def _filter_conditions(
    *,
    nombre: str | None,
    es_alergeno: bool | None,
    incluir_eliminados: bool,
    solo_eliminados: bool,
) -> list:
    conds: list = []
    if solo_eliminados:
        conds.append(Ingrediente.deleted_at.isnot(None))
    elif not incluir_eliminados:
        conds.append(Ingrediente.deleted_at.is_(None))
    if nombre and nombre.strip():
        conds.append(Ingrediente.nombre.ilike(f"%{nombre.strip()}%"))
    if es_alergeno is not None:
        conds.append(Ingrediente.es_alergeno.is_(bool(es_alergeno)))
    return conds


def list_ingredientes(
    db: Session,
    *,
    page: int,
    page_size: int,
    nombre: str | None,
    es_alergeno: bool | None,
    incluir_eliminados: bool,
    solo_eliminados: bool,
) -> tuple[list[Ingrediente], int]:
    conds = _filter_conditions(
        nombre=nombre,
        es_alergeno=es_alergeno,
        incluir_eliminados=incluir_eliminados,
        solo_eliminados=solo_eliminados,
    )
    stmt = select(Ingrediente)
    count_stmt = select(func.count()).select_from(Ingrediente)
    if conds:
        w = and_(*conds)
        stmt = stmt.where(w)
        count_stmt = count_stmt.where(w)
    total = int(db.execute(count_stmt).scalar_one())
    stmt = stmt.order_by(Ingrediente.nombre.asc()).offset((page - 1) * page_size).limit(page_size)
    items = list(db.execute(stmt).scalars().all())
    return items, total


def get_ingrediente_any(db: Session, id: int) -> Ingrediente | None:
    return db.get(Ingrediente, id)


def create_ingrediente(db: Session, *, nombre: str, descripcion: str | None, es_alergeno: bool) -> Ingrediente:
    row = Ingrediente(nombre=nombre.strip(), descripcion=descripcion, es_alergeno=es_alergeno)
    db.add(row)
    db.flush()
    return row


def update_ingrediente(db: Session, row: Ingrediente, *, nombre: str | None, descripcion: str | None, es_alergeno: bool | None) -> Ingrediente:
    if nombre is not None:
        row.nombre = nombre.strip()
    if descripcion is not None:
        row.descripcion = descripcion
    if es_alergeno is not None:
        row.es_alergeno = es_alergeno
    db.flush()
    return row


def soft_delete_ingrediente(db: Session, row: Ingrediente) -> Ingrediente:
    if row.deleted_at is not None:
        return row
    row.deleted_at = datetime.now(timezone.utc)
    db.flush()
    return row


def reactivate_ingrediente(db: Session, row: Ingrediente) -> Ingrediente:
    row.deleted_at = None
    db.flush()
    return row


def pages(total: int, page_size: int) -> int:
    if page_size <= 0:
        return 0
    return max(1, math.ceil(total / page_size))
