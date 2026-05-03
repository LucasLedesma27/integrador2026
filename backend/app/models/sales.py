from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, Numeric, SmallInteger, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class FormaPago(Base):
    __tablename__ = "formas_pago"

    codigo: Mapped[str] = mapped_column(String(20), primary_key=True)
    descripcion: Mapped[str] = mapped_column(String(80), nullable=False)
    habilitado: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")

    pedidos: Mapped[list[Pedido]] = relationship(back_populates="forma_pago")


class EstadoPedido(Base):
    __tablename__ = "estados_pedido"

    codigo: Mapped[str] = mapped_column(String(20), primary_key=True)
    descripcion: Mapped[str] = mapped_column(String(80), nullable=False)
    orden: Mapped[int] = mapped_column(Integer, nullable=False)
    es_terminal: Mapped[bool] = mapped_column(Boolean, nullable=False)

    pedidos: Mapped[list[Pedido]] = relationship(
        back_populates="estado",
        foreign_keys="Pedido.estado_codigo",
    )


class Pedido(Base):
    __tablename__ = "pedidos"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    usuario_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False)
    direccion_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("direcciones_entrega.id", ondelete="SET NULL"))
    estado_codigo: Mapped[str] = mapped_column(
        String(20), ForeignKey("estados_pedido.codigo", ondelete="RESTRICT"), nullable=False
    )
    forma_pago_codigo: Mapped[str] = mapped_column(
        String(20), ForeignKey("formas_pago.codigo", ondelete="RESTRICT"), nullable=False
    )
    subtotal: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    descuento: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, server_default="0")
    costo_envio: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, server_default="50")
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    notas: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    estado: Mapped[EstadoPedido] = relationship(back_populates="pedidos", foreign_keys=[estado_codigo])
    forma_pago: Mapped[FormaPago] = relationship(back_populates="pedidos")
    detalles: Mapped[list[DetallePedido]] = relationship(back_populates="pedido", cascade="all, delete-orphan")
    historial: Mapped[list[HistorialEstadoPedido]] = relationship(back_populates="pedido", cascade="all, delete-orphan")
    pagos: Mapped[list[Pago]] = relationship(back_populates="pedido", cascade="all, delete-orphan")


class DetallePedido(Base):
    __tablename__ = "detalle_pedido"

    pedido_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pedidos.id", ondelete="CASCADE"), primary_key=True)
    producto_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("productos.id", ondelete="RESTRICT"), primary_key=True)
    cantidad: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    nombre_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    precio_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    subtotal_snap: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    personalizacion: Mapped[list[int] | None] = mapped_column(ARRAY(Integer))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    pedido: Mapped[Pedido] = relationship(back_populates="detalles")


class HistorialEstadoPedido(Base):
    __tablename__ = "historial_estado_pedido"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    pedido_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pedidos.id", ondelete="CASCADE"), nullable=False)
    estado_desde: Mapped[str | None] = mapped_column(String(20), ForeignKey("estados_pedido.codigo", ondelete="RESTRICT"))
    estado_hacia: Mapped[str] = mapped_column(String(20), ForeignKey("estados_pedido.codigo", ondelete="RESTRICT"), nullable=False)
    usuario_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("usuarios.id", ondelete="SET NULL"))
    motivo: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    pedido: Mapped[Pedido] = relationship(back_populates="historial")
    estado_desde_ref: Mapped[EstadoPedido | None] = relationship(foreign_keys=[estado_desde])
    estado_hacia_ref: Mapped[EstadoPedido] = relationship(foreign_keys=[estado_hacia])


class Pago(Base):
    __tablename__ = "pagos"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    pedido_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pedidos.id", ondelete="CASCADE"), nullable=False)
    mp_payment_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    mp_status: Mapped[str] = mapped_column(String(30), nullable=False)
    mp_status_detail: Mapped[str | None] = mapped_column(String(100))
    external_reference: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    transaction_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    payment_method_id: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    pedido: Mapped[Pedido] = relationship(back_populates="pagos")
