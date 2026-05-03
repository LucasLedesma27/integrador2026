from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Categoria(Base):
    __tablename__ = "categorias"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    parent_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("categorias.id", ondelete="SET NULL"))
    nombre: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text)
    imagen_url: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    parent: Mapped[Categoria | None] = relationship(
        remote_side=lambda: [Categoria.id],
        foreign_keys=[parent_id],
        back_populates="children",
    )
    children: Mapped[list[Categoria]] = relationship(back_populates="parent")
    producto_categorias: Mapped[list[ProductoCategoria]] = relationship(back_populates="categoria")


class Ingrediente(Base):
    __tablename__ = "ingredientes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text)
    es_alergeno: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    producto_ingredientes: Mapped[list[ProductoIngrediente]] = relationship(back_populates="ingrediente")


class Producto(Base):
    __tablename__ = "productos"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text)
    precio_base: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    imagenes_url: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    stock_cantidad: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    disponible: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    producto_categorias: Mapped[list[ProductoCategoria]] = relationship(
        back_populates="producto", cascade="all, delete-orphan"
    )
    producto_ingredientes: Mapped[list[ProductoIngrediente]] = relationship(
        back_populates="producto", cascade="all, delete-orphan"
    )


class ProductoCategoria(Base):
    __tablename__ = "producto_categorias"

    producto_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("productos.id", ondelete="CASCADE"), primary_key=True)
    categoria_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("categorias.id", ondelete="RESTRICT"), primary_key=True)
    es_principal: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    producto: Mapped[Producto] = relationship(back_populates="producto_categorias")
    categoria: Mapped[Categoria] = relationship(back_populates="producto_categorias")


class ProductoIngrediente(Base):
    __tablename__ = "producto_ingredientes"

    producto_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("productos.id", ondelete="CASCADE"), primary_key=True)
    ingrediente_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("ingredientes.id", ondelete="RESTRICT"), primary_key=True
    )
    es_removible: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    producto: Mapped[Producto] = relationship(back_populates="producto_ingredientes")
    ingrediente: Mapped[Ingrediente] = relationship(back_populates="producto_ingredientes")
