"""Clientes, productos, servicios, ventas y turnos con los campos de Volki

Revision ID: b4e7a1c902d5
Revises: a9d2f6b41c83
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "b4e7a1c902d5"
down_revision = "a9d2f6b41c83"
branch_labels = None
depends_on = None


def _columnas():
    """tabla -> columnas nuevas (se crean al subir y se borran al bajar)."""
    def texto(n, largo):
        return sa.Column(n, sa.String(largo))

    def dinero(n):
        return sa.Column(n, sa.Numeric(10, 2))

    def pct(n):
        return sa.Column(n, sa.Numeric(5, 2), nullable=False, server_default="0")

    return {
        "clientes": [texto("apellido", 100), texto("ciudad", 80), texto("whatsapp", 20),
                     texto("email", 120), sa.Column("observaciones", sa.Text())],
        "productos": [texto("codigo_barras", 60), dinero("costo"), pct("iva_pct"),
                      sa.Column("etiquetas", postgresql.JSONB()), sa.Column("instrucciones", sa.Text())],
        "servicios": [sa.Column("tipo", sa.String(20), nullable=False, server_default="varios"),
                      texto("codigo", 40), sa.Column("etiquetas", postgresql.JSONB()), pct("iva_pct"),
                      sa.Column("instrucciones", sa.Text()), texto("tipo_complementario", 80),
                      texto("laboratorio", 120), texto("tipo_muestra", 80), texto("metodo_analisis", 120),
                      dinero("costo")],
        "ventas": [dinero("pago_inicial")],
        "venta_items": [pct("descuento_pct"), sa.Column("paciente_id", sa.Integer())],
        "citas": [texto("color", 20), sa.Column("fecha_fin", sa.DateTime(timezone=True))],
        "registros_clinicos": [texto("laboratorio", 120)],
    }


def upgrade() -> None:
    for tabla, columnas in _columnas().items():
        for columna in columnas:
            op.add_column(tabla, columna)
    op.create_foreign_key("fk_venta_items_paciente", "venta_items", "pacientes",
                          ["paciente_id"], ["id"], ondelete="SET NULL")
    op.alter_column("productos", "codigo", type_=sa.String(40), existing_nullable=True)
    # Venta anónima, como en Volki
    op.alter_column("ventas", "cliente_id", existing_type=sa.Integer(), nullable=True)

    op.create_table(
        "pagos_venta",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("venta_id", sa.Integer(), sa.ForeignKey("ventas.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("monto", sa.Numeric(10, 2), nullable=False),
        sa.Column("metodo_pago", sa.String(20), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column("registrado_por", sa.String(50)),
    )
    op.create_table(
        "ventas_borrador",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("cliente_id", sa.Integer(), sa.ForeignKey("clientes.id", ondelete="SET NULL")),
        sa.Column("total", sa.Numeric(10, 2), nullable=False, server_default="0"),
        sa.Column("datos", postgresql.JSONB(), nullable=False),
        sa.Column("creado_por", sa.String(50)),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    # Volver atrás solo es posible si no hay ventas anónimas.
    op.drop_table("ventas_borrador")
    op.drop_table("pagos_venta")
    op.alter_column("ventas", "cliente_id", existing_type=sa.Integer(), nullable=False)
    op.alter_column("productos", "codigo", type_=sa.String(20), existing_nullable=True)
    op.drop_constraint("fk_venta_items_paciente", "venta_items", type_="foreignkey")
    for tabla, columnas in _columnas().items():
        for columna in columnas:
            op.drop_column(tabla, columna.name)
