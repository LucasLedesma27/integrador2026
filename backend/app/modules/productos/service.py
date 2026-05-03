from __future__ import annotations

import math
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import and_, delete, exists, func, select
from sqlalchemy.orm import Session, selectinload

from app.models.catalog import Categoria, Ingrediente, Producto, ProductoCategoria, ProductoIngrediente


def _filter_conditions(
    *,
    nombre: str | None,
    disponible: bool | None,
    categoria_id: int | None,
    precio_min: Decimal | None,
    precio_max: Decimal | None,
    incluir_eliminados: bool,
    solo_eliminados: bool,
) -> list:
    conds: list = []
    if solo_eliminados:
        conds.append(Producto.deleted_at.isnot(None))
    elif not incluir_eliminados:
        conds.append(Producto.deleted_at.is_(None))
    if nombre and nombre.strip():
        conds.append(Producto.nombre.ilike(f"%{nombre.strip()}%"))
    if disponible is not None:
        conds.append(Producto.disponible.is_(bool(disponible)))
    if precio_min is not None:
        conds.append(Producto.precio_base >= precio_min)
    if precio_max is not None:
        conds.append(Producto.precio_base <= precio_max)
    if categoria_id is not None:
        conds.append(
            exists(
                select(1)
                .select_from(ProductoCategoria)
                .where(
                    ProductoCategoria.producto_id == Producto.id,
                    ProductoCategoria.categoria_id == categoria_id,
                )
            )
        )
    return conds


def list_productos(
    db: Session,
    *,
    page: int,
    page_size: int,
    nombre: str | None,
    disponible: bool | None,
    categoria_id: int | None,
    precio_min: Decimal | None,
    precio_max: Decimal | None,
    incluir_eliminados: bool,
    solo_eliminados: bool,
) -> tuple[list[Producto], int]:
    conds = _filter_conditions(
        nombre=nombre,
        disponible=disponible,
        categoria_id=categoria_id,
        precio_min=precio_min,
        precio_max=precio_max,
        incluir_eliminados=incluir_eliminados,
        solo_eliminados=solo_eliminados,
    )
    stmt = select(Producto)
    count_stmt = select(func.count()).select_from(Producto)
    if conds:
        w = and_(*conds)
        stmt = stmt.where(w)
        count_stmt = count_stmt.where(w)
    total = int(db.execute(count_stmt).scalar_one())
    stmt = (
        stmt.options(
            selectinload(Producto.producto_categorias).selectinload(ProductoCategoria.categoria),
            selectinload(Producto.producto_ingredientes).selectinload(ProductoIngrediente.ingrediente),
        )
        .order_by(Producto.nombre.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = list(db.execute(stmt).scalars().all())
    return items, total


def get_producto_any(db: Session, id: int) -> Producto | None:
    stmt = (
        select(Producto)
        .where(Producto.id == id)
        .options(
            selectinload(Producto.producto_categorias).selectinload(ProductoCategoria.categoria),
            selectinload(Producto.producto_ingredientes).selectinload(ProductoIngrediente.ingrediente),
        )
    )
    return db.execute(stmt).scalar_one_or_none()


def _validate_categorias(db: Session, links: list[tuple[int, bool]]) -> None:
    if not links:
        raise ValueError("sin_categorias")
    if sum(1 for _, p in links if p) != 1:
        raise ValueError("principal_invalida")
    ids = [c for c, _ in links]
    if len(ids) != len(set(ids)):
        raise ValueError("categoria_duplicada")
    for cid in ids:
        cat = db.get(Categoria, cid)
        if cat is None or cat.deleted_at is not None:
            raise ValueError("categoria_invalida")


def _validate_ingredientes(db: Session, links: list[tuple[int, bool]]) -> None:
    ids = [i for i, _ in links]
    if len(ids) != len(set(ids)):
        raise ValueError("ingrediente_duplicado")
    for iid in ids:
        ing = db.get(Ingrediente, iid)
        if ing is None or ing.deleted_at is not None:
            raise ValueError("ingrediente_invalido")


def _replace_links(
    db: Session,
    producto: Producto,
    categorias: list[tuple[int, bool]],
    ingredientes: list[tuple[int, bool]],
) -> None:
    db.execute(delete(ProductoCategoria).where(ProductoCategoria.producto_id == producto.id))
    db.execute(delete(ProductoIngrediente).where(ProductoIngrediente.producto_id == producto.id))
    for cid, principal in categorias:
        db.add(ProductoCategoria(producto_id=producto.id, categoria_id=cid, es_principal=principal))
    for iid, rem in ingredientes:
        db.add(ProductoIngrediente(producto_id=producto.id, ingrediente_id=iid, es_removible=rem))
    db.flush()


def create_producto(
    db: Session,
    *,
    nombre: str,
    descripcion: str | None,
    precio_base: Decimal,
    imagenes_url: list[str] | None,
    stock_cantidad: int,
    disponible: bool,
    categorias: list[tuple[int, bool]],
    ingredientes: list[tuple[int, bool]],
) -> Producto:
    _validate_categorias(db, categorias)
    _validate_ingredientes(db, ingredientes)
    row = Producto(
        nombre=nombre.strip(),
        descripcion=descripcion,
        precio_base=precio_base,
        imagenes_url=imagenes_url,
        stock_cantidad=stock_cantidad,
        disponible=disponible,
    )
    db.add(row)
    db.flush()
    _replace_links(db, row, categorias, ingredientes)
    return row


def apply_producto_patch(db: Session, row: Producto, data: dict) -> Producto:
    if "nombre" in data:
        row.nombre = str(data["nombre"]).strip()
    if "descripcion" in data:
        row.descripcion = data["descripcion"]
    if "precio_base" in data:
        row.precio_base = data["precio_base"]
    if "imagenes_url" in data:
        row.imagenes_url = data["imagenes_url"]
    if "stock_cantidad" in data:
        row.stock_cantidad = int(data["stock_cantidad"])
    if "disponible" in data:
        row.disponible = bool(data["disponible"])
    if "categorias" in data or "ingredientes" in data:
        cats: list[tuple[int, bool]] = (
            data["categorias"] if "categorias" in data else _current_categoria_links(row)
        )
        ings: list[tuple[int, bool]] = (
            data["ingredientes"] if "ingredientes" in data else _current_ingrediente_links(row)
        )
        _validate_categorias(db, cats)
        _validate_ingredientes(db, ings)
        _replace_links(db, row, cats, ings)
    db.flush()
    return row


def _current_categoria_links(row: Producto) -> list[tuple[int, bool]]:
    return [(pc.categoria_id, pc.es_principal) for pc in row.producto_categorias]


def _current_ingrediente_links(row: Producto) -> list[tuple[int, bool]]:
    return [(pi.ingrediente_id, pi.es_removible) for pi in row.producto_ingredientes]


def soft_delete_producto(db: Session, row: Producto) -> Producto:
    if row.deleted_at is not None:
        return row
    row.deleted_at = datetime.now(timezone.utc)
    db.flush()
    return row


def reactivate_producto(db: Session, row: Producto) -> Producto:
    row.deleted_at = None
    db.flush()
    return row


def pages(total: int, page_size: int) -> int:
    if page_size <= 0:
        return 0
    return max(1, math.ceil(total / page_size))


def producto_to_out(row: Producto) -> dict:
    categorias = []
    for pc in sorted(row.producto_categorias, key=lambda x: (not x.es_principal, x.categoria_id)):
        categorias.append(
            {
                "categoria_id": pc.categoria_id,
                "categoria_nombre": pc.categoria.nombre if pc.categoria else "",
                "es_principal": pc.es_principal,
            }
        )
    ingredientes = []
    for pi in sorted(row.producto_ingredientes, key=lambda x: x.ingrediente_id):
        ingredientes.append(
            {
                "ingrediente_id": pi.ingrediente_id,
                "ingrediente_nombre": pi.ingrediente.nombre if pi.ingrediente else "",
                "es_removible": pi.es_removible,
            }
        )
    return {
        "id": row.id,
        "nombre": row.nombre,
        "descripcion": row.descripcion,
        "precio_base": row.precio_base,
        "imagenes_url": row.imagenes_url,
        "stock_cantidad": row.stock_cantidad,
        "disponible": row.disponible,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        "deleted_at": row.deleted_at,
        "categorias": categorias,
        "ingredientes": ingredientes,
    }
