"""Consulta clínica con los mismos campos que Volki

Revision ID: a9d2f6b41c83
Revises: f1a8c3d09b57
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa

revision = "a9d2f6b41c83"
down_revision = "f1a8c3d09b57"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("historias_clinicas", sa.Column("alimentacion_observaciones", sa.Text()))
    op.add_column("historias_clinicas", sa.Column("hidratacion_estado", sa.String(15)))
    # En Volki son texto libre; lo ya guardado (códigos y números) se conserva.
    op.alter_column("historias_clinicas", "mucosas", type_=sa.String(100), existing_nullable=True)
    op.alter_column("historias_clinicas", "hidratacion", type_=sa.Text(), existing_nullable=True)
    op.alter_column("historias_clinicas", "condicion_corporal", type_=sa.String(100),
                    existing_nullable=True, postgresql_using="condicion_corporal::text")


def downgrade() -> None:
    # Volver atrás solo es posible mientras lo escrito quepa en los tipos de antes.
    op.alter_column("historias_clinicas", "condicion_corporal", type_=sa.Integer(),
                    existing_nullable=True,
                    postgresql_using="NULLIF(regexp_replace(condicion_corporal, '\\D.*$', ''), '')::integer")
    op.alter_column("historias_clinicas", "hidratacion", type_=sa.String(50), existing_nullable=True,
                    postgresql_using="left(hidratacion, 50)")
    op.alter_column("historias_clinicas", "mucosas", type_=sa.String(50), existing_nullable=True,
                    postgresql_using="left(mucosas, 50)")
    op.drop_column("historias_clinicas", "hidratacion_estado")
    op.drop_column("historias_clinicas", "alimentacion_observaciones")
