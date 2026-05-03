from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.identity import Usuario
from app.modules.auth.dependencies import get_current_user
from app.modules.categorias import service
from app.modules.categorias.schemas import CategoriaCreate, CategoriaOut, CategoriaUpdate, PaginatedCategorias

router = APIRouter(prefix="/categorias", tags=["Categorías"])


@router.get("", response_model=PaginatedCategorias)
def listar_categorias(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    nombre: str | None = Query(None, description="Búsqueda parcial por nombre (ilike)"),
    parent_id: int | None = Query(None, description="Filtrar por categoría padre (id exacto)"),
    solo_raices: bool = Query(False, description="Si true, solo categorías sin padre"),
    incluir_eliminados: bool = Query(False, description="Si true, incluye filas con baja lógica"),
    solo_eliminados: bool = Query(False, description="Si true, solo filas dadas de baja"),
) -> PaginatedCategorias:
    if solo_raices and parent_id is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No usar parent_id y solo_raices al mismo tiempo",
        )
    items, total = service.list_categorias(
        db,
        page=page,
        page_size=page_size,
        nombre=nombre,
        parent_id=parent_id,
        solo_raices=solo_raices,
        incluir_eliminados=incluir_eliminados,
        solo_eliminados=solo_eliminados,
    )
    pages = service.pages(total, page_size)
    return PaginatedCategorias(
        items=[CategoriaOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/{categoria_id}", response_model=CategoriaOut)
def obtener_categoria(
    categoria_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
    incluir_eliminados: bool = Query(False),
) -> CategoriaOut:
    row = service.get_categoria_any(db, categoria_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoría no encontrada")
    if not incluir_eliminados and row.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoría no encontrada")
    return CategoriaOut.model_validate(row)


@router.post("", response_model=CategoriaOut, status_code=status.HTTP_201_CREATED)
def crear_categoria(
    body: CategoriaCreate,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
) -> CategoriaOut:
    try:
        row = service.create_categoria(
            db,
            nombre=body.nombre,
            descripcion=body.descripcion,
            imagen_url=body.imagen_url,
            parent_id=body.parent_id,
        )
        db.commit()
        db.refresh(row)
        return CategoriaOut.model_validate(row)
    except ValueError as e:
        db.rollback()
        if str(e) == "parent_invalido":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Padre inválido o categoría padre eliminada")
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una categoría activa con ese nombre",
        )


@router.patch("/{categoria_id}", response_model=CategoriaOut)
def actualizar_categoria(
    categoria_id: int,
    body: CategoriaUpdate,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
) -> CategoriaOut:
    row = service.get_categoria_any(db, categoria_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoría no encontrada")
    if row.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No se puede editar una categoría eliminada")
    data = body.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nada para actualizar")
    try:
        service.apply_categoria_patch(db, row, data)
        db.commit()
        db.refresh(row)
        return CategoriaOut.model_validate(row)
    except ValueError as e:
        db.rollback()
        if str(e) == "parent_invalido":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Padre inválido o ciclo en la jerarquía")
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una categoría activa con ese nombre",
        )


@router.delete("/{categoria_id}", response_model=CategoriaOut)
def eliminar_categoria(
    categoria_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
) -> CategoriaOut:
    row = service.get_categoria_any(db, categoria_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoría no encontrada")
    if row.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="La categoría ya estaba eliminada")
    try:
        row = service.soft_delete_categoria(db, row)
        db.commit()
        db.refresh(row)
        return CategoriaOut.model_validate(row)
    except ValueError as e:
        db.rollback()
        if str(e) == "tiene_subcategorias":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No se puede eliminar: tiene subcategorías activas",
            )
        if str(e) == "tiene_productos":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No se puede eliminar: tiene productos activos asociados",
            )
        raise


@router.post("/{categoria_id}/reactivar", response_model=CategoriaOut)
def reactivar_categoria(
    categoria_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
) -> CategoriaOut:
    row = service.get_categoria_any(db, categoria_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoría no encontrada")
    if row.deleted_at is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="La categoría ya está activa")
    try:
        row = service.reactivate_categoria(db, row)
        db.commit()
        db.refresh(row)
        return CategoriaOut.model_validate(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Conflicto de nombre con otra categoría activa",
        )
