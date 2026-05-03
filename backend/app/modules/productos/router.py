from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.identity import Usuario
from app.modules.auth.dependencies import get_current_user
from app.modules.productos import service
from app.modules.productos.schemas import PaginatedProductos, ProductoCreate, ProductoOut, ProductoUpdate

router = APIRouter(prefix="/productos", tags=["Productos"])


def _map_value_error(exc: Exception) -> HTTPException | None:
    msg = str(exc)
    mapping = {
        "sin_categorias": (status.HTTP_400_BAD_REQUEST, "Debe indicar al menos una categoría"),
        "principal_invalida": (status.HTTP_400_BAD_REQUEST, "Debe haber exactamente una categoría principal"),
        "categoria_duplicada": (status.HTTP_400_BAD_REQUEST, "Categoría duplicada"),
        "categoria_invalida": (status.HTTP_400_BAD_REQUEST, "Categoría inexistente o eliminada"),
        "ingrediente_duplicado": (status.HTTP_400_BAD_REQUEST, "Ingrediente duplicado"),
        "ingrediente_invalido": (status.HTTP_400_BAD_REQUEST, "Ingrediente inexistente o eliminado"),
    }
    if msg in mapping:
        code, detail = mapping[msg]
        return HTTPException(status_code=code, detail=detail)
    return None


@router.get("", response_model=PaginatedProductos)
def listar_productos(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    nombre: str | None = Query(None, description="Búsqueda parcial por nombre"),
    disponible: bool | None = Query(None, description="Filtrar por flag disponible"),
    categoria_id: int | None = Query(None, description="Productos que pertenecen a la categoría (link)"),
    precio_min: Decimal | None = Query(None, ge=0, description="Precio base mínimo"),
    precio_max: Decimal | None = Query(None, ge=0, description="Precio base máximo"),
    incluir_eliminados: bool = Query(False),
    solo_eliminados: bool = Query(False),
) -> PaginatedProductos:
    if precio_min is not None and precio_max is not None and precio_min > precio_max:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="precio_min no puede ser mayor que precio_max")
    items, total = service.list_productos(
        db,
        page=page,
        page_size=page_size,
        nombre=nombre,
        disponible=disponible,
        categoria_id=categoria_id,
        precio_min=precio_min,
        precio_max=precio_max,
        incluir_eliminados=incluir_eliminados,
        solo_eliminados=solo_eliminados,
    )
    pages = service.pages(total, page_size)
    return PaginatedProductos(
        items=[ProductoOut.model_validate(service.producto_to_out(p)) for p in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/{producto_id}", response_model=ProductoOut)
def obtener_producto(
    producto_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
    incluir_eliminados: bool = Query(False),
) -> ProductoOut:
    row = service.get_producto_any(db, producto_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")
    if not incluir_eliminados and row.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")
    return ProductoOut.model_validate(service.producto_to_out(row))


@router.post("", response_model=ProductoOut, status_code=status.HTTP_201_CREATED)
def crear_producto(
    body: ProductoCreate,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
) -> ProductoOut:
    cats = [(c.categoria_id, c.es_principal) for c in body.categorias]
    ings = [(i.ingrediente_id, i.es_removible) for i in body.ingredientes]
    try:
        row = service.create_producto(
            db,
            nombre=body.nombre,
            descripcion=body.descripcion,
            precio_base=body.precio_base,
            imagenes_url=body.imagenes_url,
            stock_cantidad=body.stock_cantidad,
            disponible=body.disponible,
            categorias=cats,
            ingredientes=ings,
        )
        db.commit()
        row = service.get_producto_any(db, row.id)
        assert row is not None
        return ProductoOut.model_validate(service.producto_to_out(row))
    except ValueError as e:
        db.rollback()
        http = _map_value_error(e)
        if http:
            raise http
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Conflicto de integridad al guardar el producto")


@router.patch("/{producto_id}", response_model=ProductoOut)
def actualizar_producto(
    producto_id: int,
    body: ProductoUpdate,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
) -> ProductoOut:
    row = service.get_producto_any(db, producto_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")
    if row.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No se puede editar un producto eliminado")
    data = body.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nada para actualizar")
    patch = {k: v for k, v in data.items()}
    if "categorias" in data:
        patch["categorias"] = [(c.categoria_id, c.es_principal) for c in body.categorias]
    if "ingredientes" in data:
        patch["ingredientes"] = [(i.ingrediente_id, i.es_removible) for i in body.ingredientes]
    try:
        service.apply_producto_patch(db, row, patch)
        db.commit()
        row = service.get_producto_any(db, producto_id)
        assert row is not None
        return ProductoOut.model_validate(service.producto_to_out(row))
    except ValueError as e:
        db.rollback()
        http = _map_value_error(e)
        if http:
            raise http
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Conflicto de integridad al actualizar el producto")


@router.delete("/{producto_id}", response_model=ProductoOut)
def eliminar_producto(
    producto_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
) -> ProductoOut:
    row = service.get_producto_any(db, producto_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")
    if row.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El producto ya estaba eliminado")
    row = service.soft_delete_producto(db, row)
    db.commit()
    row = service.get_producto_any(db, producto_id)
    assert row is not None
    return ProductoOut.model_validate(service.producto_to_out(row))


@router.post("/{producto_id}/reactivar", response_model=ProductoOut)
def reactivar_producto(
    producto_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
) -> ProductoOut:
    row = service.get_producto_any(db, producto_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")
    if row.deleted_at is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El producto ya está activo")
    try:
        service.reactivate_producto(db, row)
        db.commit()
        row = service.get_producto_any(db, producto_id)
        assert row is not None
        return ProductoOut.model_validate(service.producto_to_out(row))
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Conflicto al reactivar el producto")
