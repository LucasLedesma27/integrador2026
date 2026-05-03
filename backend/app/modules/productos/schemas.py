from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProductoCategoriaLink(BaseModel):
    categoria_id: int = Field(ge=1)
    es_principal: bool = False


class ProductoIngredienteLink(BaseModel):
    ingrediente_id: int = Field(ge=1)
    es_removible: bool = False


class ProductoCategoriaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    categoria_id: int
    categoria_nombre: str
    es_principal: bool


class ProductoIngredienteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ingrediente_id: int
    ingrediente_nombre: str
    es_removible: bool


class ProductoCreate(BaseModel):
    nombre: str = Field(min_length=1, max_length=150)
    descripcion: str | None = None
    precio_base: Decimal = Field(ge=0)
    imagenes_url: list[str] | None = None
    stock_cantidad: int = Field(ge=0, default=0)
    disponible: bool = True
    categorias: list[ProductoCategoriaLink] = Field(min_length=1)
    ingredientes: list[ProductoIngredienteLink] = Field(default_factory=list)

    @field_validator("categorias")
    @classmethod
    def exactamente_una_principal(cls, v: list[ProductoCategoriaLink]) -> list[ProductoCategoriaLink]:
        if sum(1 for x in v if x.es_principal) != 1:
            raise ValueError("Debe haber exactamente una categoría principal (es_principal=true)")
        ids = [x.categoria_id for x in v]
        if len(ids) != len(set(ids)):
            raise ValueError("categoria_id duplicado")
        return v

    @field_validator("ingredientes")
    @classmethod
    def ingredientes_sin_duplicados(cls, v: list[ProductoIngredienteLink]) -> list[ProductoIngredienteLink]:
        ids = [x.ingrediente_id for x in v]
        if len(ids) != len(set(ids)):
            raise ValueError("ingrediente_id duplicado")
        return v


class ProductoUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=150)
    descripcion: str | None = None
    precio_base: Decimal | None = Field(default=None, ge=0)
    imagenes_url: list[str] | None = None
    stock_cantidad: int | None = Field(default=None, ge=0)
    disponible: bool | None = None
    categorias: list[ProductoCategoriaLink] | None = None
    ingredientes: list[ProductoIngredienteLink] | None = None

    @field_validator("categorias")
    @classmethod
    def exactamente_una_principal_upd(cls, v: list[ProductoCategoriaLink] | None) -> list[ProductoCategoriaLink] | None:
        if v is None:
            return v
        if sum(1 for x in v if x.es_principal) != 1:
            raise ValueError("Debe haber exactamente una categoría principal (es_principal=true)")
        ids = [x.categoria_id for x in v]
        if len(ids) != len(set(ids)):
            raise ValueError("categoria_id duplicado")
        return v

    @field_validator("ingredientes")
    @classmethod
    def ingredientes_sin_duplicados_upd(cls, v: list[ProductoIngredienteLink] | None) -> list[ProductoIngredienteLink] | None:
        if v is None:
            return v
        ids = [x.ingrediente_id for x in v]
        if len(ids) != len(set(ids)):
            raise ValueError("ingrediente_id duplicado")
        return v


class ProductoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    descripcion: str | None
    precio_base: Decimal
    imagenes_url: list[str] | None
    stock_cantidad: int
    disponible: bool
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    categorias: list[ProductoCategoriaOut] = Field(default_factory=list)
    ingredientes: list[ProductoIngredienteOut] = Field(default_factory=list)


class PaginatedProductos(BaseModel):
    items: list[ProductoOut]
    total: int
    page: int
    page_size: int
    pages: int
