from __future__ import annotations

import math
from datetime import datetime, timezone

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models.catalog import Categoria, Producto, ProductoCategoria


def _filter_conditions(
    *,
    nombre: str | None,
    parent_id: int | None,
    solo_raices: bool,
    incluir_eliminados: bool,
    solo_eliminados: bool,
) -> list:
    conds: list = []
    if solo_eliminados:
        conds.append(Categoria.deleted_at.isnot(None))
    elif not incluir_eliminados:
        conds.append(Categoria.deleted_at.is_(None))
    if nombre and nombre.strip():
        conds.append(Categoria.nombre.ilike(f"%{nombre.strip()}%"))
    if solo_raices:
        conds.append(Categoria.parent_id.is_(None))
    elif parent_id is not None:
        conds.append(Categoria.parent_id == parent_id)
    return conds


def list_categorias(
    db: Session,
    *,
    page: int,
    page_size: int,
    nombre: str | None,
    parent_id: int | None,
    solo_raices: bool,
    incluir_eliminados: bool,
    solo_eliminados: bool,
) -> tuple[list[Categoria], int]:
    conds = _filter_conditions(
        nombre=nombre,
        parent_id=parent_id,
        solo_raices=solo_raices,
        incluir_eliminados=incluir_eliminados,
        solo_eliminados=solo_eliminados,
    )
    stmt = select(Categoria)
    count_stmt = select(func.count()).select_from(Categoria)
    if conds:
        w = and_(*conds)
        stmt = stmt.where(w)
        count_stmt = count_stmt.where(w)
    total = int(db.execute(count_stmt).scalar_one())
    stmt = stmt.order_by(Categoria.nombre.asc()).offset((page - 1) * page_size).limit(page_size)
    items = list(db.execute(stmt).scalars().all())
    return items, total


def get_categoria_any(db: Session, id: int) -> Categoria | None:
    return db.get(Categoria, id)


def _parent_is_valid(db: Session, row_id: int | None, parent_id: int | None) -> bool:
    if parent_id is None:
        return True
    parent = db.get(Categoria, parent_id)
    if parent is None or parent.deleted_at is not None:
        return False
    if row_id is not None and parent_id == row_id:
        return False
    cur: int | None = parent_id
    seen: set[int] = set()
    while cur is not None:
        if row_id is not None and cur == row_id:
            return False
        if cur in seen:
            break
        seen.add(cur)
        cat = db.get(Categoria, cur)
        if cat is None:
            break
        cur = cat.parent_id
    return True


def set_parent_id(db: Session, row: Categoria, parent_id: int | None) -> None:
    if not _parent_is_valid(db, row.id, parent_id):
        raise ValueError("parent_invalido")
    row.parent_id = parent_id
    db.flush()


def create_categoria(
    db: Session,
    *,
    nombre: str,
    descripcion: str | None,
    imagen_url: str | None,
    parent_id: int | None,
) -> Categoria:
    if not _parent_is_valid(db, None, parent_id):
        raise ValueError("parent_invalido")
    row = Categoria(
        nombre=nombre.strip(),
        descripcion=descripcion,
        imagen_url=imagen_url,
        parent_id=parent_id,
    )
    db.add(row)
    db.flush()
    return row


def apply_categoria_patch(db: Session, row: Categoria, data: dict) -> None:
    if "parent_id" in data:
        set_parent_id(db, row, data["parent_id"])
    if "nombre" in data and data["nombre"] is not None:
        row.nombre = str(data["nombre"]).strip()
    if "descripcion" in data:
        row.descripcion = data["descripcion"]
    if "imagen_url" in data:
        row.imagen_url = data["imagen_url"]


def _count_active_children(db: Session, categoria_id: int) -> int:
    stmt = select(func.count()).select_from(Categoria).where(
        Categoria.parent_id == categoria_id,
        Categoria.deleted_at.is_(None),
    )
    return int(db.execute(stmt).scalar_one())


def _count_active_productos_en_categoria(db: Session, categoria_id: int) -> int:
    stmt = (
        select(func.count())
        .select_from(ProductoCategoria)
        .join(Producto, Producto.id == ProductoCategoria.producto_id)
        .where(
            ProductoCategoria.categoria_id == categoria_id,
            Producto.deleted_at.is_(None),
        )
    )
    return int(db.execute(stmt).scalar_one())


def soft_delete_categoria(db: Session, row: Categoria) -> Categoria:
    if row.deleted_at is not None:
        return row
    if _count_active_children(db, row.id) > 0:
        raise ValueError("tiene_subcategorias")
    if _count_active_productos_en_categoria(db, row.id) > 0:
        raise ValueError("tiene_productos")
    row.deleted_at = datetime.now(timezone.utc)
    db.flush()
    return row


def reactivate_categoria(db: Session, row: Categoria) -> Categoria:
    row.deleted_at = None
    db.flush()
    return row


def pages(total: int, page_size: int) -> int:
    if page_size <= 0:
        return 0
    return max(1, math.ceil(total / page_size))
