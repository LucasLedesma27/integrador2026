from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.identity import Usuario
from app.modules.auth.dependencies import get_current_user
from app.modules.ingredientes import service
from app.modules.ingredientes.schemas import IngredienteCreate, IngredienteOut, IngredienteUpdate, PaginatedIngredientes

router = APIRouter(prefix="/ingredientes", tags=["Ingredientes"])


@router.get("", response_model=PaginatedIngredientes)
def listar_ingredientes(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    nombre: str | None = Query(None, description="Búsqueda parcial por nombre (ilike)"),
    es_alergeno: bool | None = Query(None, description="Filtrar por alérgeno (true/false); omitir para todos"),
    incluir_eliminados: bool = Query(False, description="Si true, incluye filas con baja lógica"),
    solo_eliminados: bool = Query(False, description="Si true, solo filas dadas de baja (tiene prioridad sobre incluir_eliminados)"),
) -> PaginatedIngredientes:
    items, total = service.list_ingredientes(
        db,
        page=page,
        page_size=page_size,
        nombre=nombre,
        es_alergeno=es_alergeno,
        incluir_eliminados=incluir_eliminados,
        solo_eliminados=solo_eliminados,
    )
    pages = service.pages(total, page_size)
    return PaginatedIngredientes(
        items=[IngredienteOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/{ingrediente_id}", response_model=IngredienteOut)
def obtener_ingrediente(
    ingrediente_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
    incluir_eliminados: bool = Query(False),
) -> IngredienteOut:
    row = service.get_ingrediente_any(db, ingrediente_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ingrediente no encontrado")
    if not incluir_eliminados and row.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ingrediente no encontrado")
    return IngredienteOut.model_validate(row)


@router.post("", response_model=IngredienteOut, status_code=status.HTTP_201_CREATED)
def crear_ingrediente(
    body: IngredienteCreate,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
) -> IngredienteOut:
    try:
        row = service.create_ingrediente(
            db,
            nombre=body.nombre,
            descripcion=body.descripcion,
            es_alergeno=body.es_alergeno,
        )
        db.commit()
        db.refresh(row)
        return IngredienteOut.model_validate(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un ingrediente con ese nombre",
        )


@router.patch("/{ingrediente_id}", response_model=IngredienteOut)
def actualizar_ingrediente(
    ingrediente_id: int,
    body: IngredienteUpdate,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
) -> IngredienteOut:
    row = service.get_ingrediente_any(db, ingrediente_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ingrediente no encontrado")
    if row.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No se puede editar un ingrediente eliminado")
    if body.nombre is None and body.descripcion is None and body.es_alergeno is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nada para actualizar")
    try:
        row = service.update_ingrediente(
            db,
            row,
            nombre=body.nombre,
            descripcion=body.descripcion,
            es_alergeno=body.es_alergeno,
        )
        db.commit()
        db.refresh(row)
        return IngredienteOut.model_validate(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un ingrediente con ese nombre",
        )


@router.delete("/{ingrediente_id}", response_model=IngredienteOut)
def eliminar_ingrediente(
    ingrediente_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
) -> IngredienteOut:
    row = service.get_ingrediente_any(db, ingrediente_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ingrediente no encontrado")
    if row.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El ingrediente ya estaba eliminado")
    row = service.soft_delete_ingrediente(db, row)
    db.commit()
    db.refresh(row)
    return IngredienteOut.model_validate(row)


@router.post("/{ingrediente_id}/reactivar", response_model=IngredienteOut)
def reactivar_ingrediente(
    ingrediente_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Usuario, Depends(get_current_user)],
) -> IngredienteOut:
    row = service.get_ingrediente_any(db, ingrediente_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ingrediente no encontrado")
    if row.deleted_at is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El ingrediente ya está activo")
    try:
        row = service.reactivate_ingrediente(db, row)
        db.commit()
        db.refresh(row)
        return IngredienteOut.model_validate(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Conflicto de nombre: existe otro ingrediente activo con el mismo nombre",
        )
