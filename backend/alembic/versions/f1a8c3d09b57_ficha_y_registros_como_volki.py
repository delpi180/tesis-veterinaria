"""Ficha de la mascota y registros iguales a Volki

Revision ID: f1a8c3d09b57
Revises: e7c3a19d4b58
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "f1a8c3d09b57"
down_revision = "e7c3a19d4b58"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("pacientes", sa.Column("estado", sa.String(15), nullable=False, server_default="activo"))
    op.add_column("pacientes", sa.Column("numero_ficha", sa.String(30)))
    op.add_column("pacientes", sa.Column("tamano", sa.String(20)))
    op.add_column("pacientes", sa.Column("pelaje", sa.String(20)))
    op.add_column("pacientes", sa.Column("grupo_sanguineo", sa.String(30)))
    op.add_column("pacientes", sa.Column("caracter", sa.String(100)))
    op.add_column("pacientes", sa.Column("observaciones", sa.Text()))
    # Las mascotas que ya estaban dadas de baja siguen como inactivas.
    op.execute("UPDATE pacientes SET estado = 'inactivo' WHERE activo IS FALSE")

    op.add_column("registros_clinicos", sa.Column("cantidad", sa.Numeric(8, 2)))
    op.add_column("registros_clinicos", sa.Column("lote", sa.String(60)))
    op.add_column("registros_clinicos", sa.Column("validez_dias", sa.Integer()))
    op.add_column("registros_clinicos", sa.Column("peso_kg", sa.Numeric(5, 2)))
    op.add_column("registros_clinicos", sa.Column("productos_aplicados", postgresql.JSONB()))


def downgrade() -> None:
    for columna in ("productos_aplicados", "peso_kg", "validez_dias", "lote", "cantidad"):
        op.drop_column("registros_clinicos", columna)
    for columna in ("observaciones", "caracter", "grupo_sanguineo", "pelaje", "tamano", "numero_ficha", "estado"):
        op.drop_column("pacientes", columna)
