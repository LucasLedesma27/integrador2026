from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CategoriaBase(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    descripcion: str | None = None
    imagen_url: str | None = None
    parent_id: int | None = None


class CategoriaCreate(CategoriaBase):
    pass


class CategoriaUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=100)
    descripcion: str | None = None
    imagen_url: str | None = None
    parent_id: int | None = None


class CategoriaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    parent_id: int | None
    nombre: str
    descripcion: str | None
    imagen_url: str | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


class PaginatedCategorias(BaseModel):
    items: list[CategoriaOut]
    total: int
    page: int
    page_size: int
    pages: int
