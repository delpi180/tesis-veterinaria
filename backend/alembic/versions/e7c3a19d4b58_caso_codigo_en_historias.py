"""codigo del caso de prueba en cada historia (trazabilidad de las mediciones)

Revision ID: e7c3a19d4b58
Revises: d4a91c5e7b20
Create Date: 2026-12-01 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e7c3a19d4b58'
down_revision: Union[str, None] = 'd4a91c5e7b20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('historias_clinicas', sa.Column('caso_codigo', sa.String(length=20), nullable=True))
    op.create_index('ix_historias_clinicas_caso_codigo', 'historias_clinicas', ['caso_codigo'])


def downgrade() -> None:
    op.drop_index('ix_historias_clinicas_caso_codigo', table_name='historias_clinicas')
    op.drop_column('historias_clinicas', 'caso_codigo')
