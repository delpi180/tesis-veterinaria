"""mediciones de infraestructura (golden signals)

Revision ID: d4a91c5e7b20
Revises: 1b90c8b2cfed
Create Date: 2026-11-30 10:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'd4a91c5e7b20'
down_revision: Union[str, None] = '1b90c8b2cfed'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'mediciones_sistema',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('creado_en', sa.DateTime(timezone=True)),
        sa.Column('ventana_seg', sa.Integer()),
        sa.Column('peticiones', sa.Integer()),
        sa.Column('rps', sa.Float()),
        sa.Column('errores_5xx', sa.Integer()),
        sa.Column('errores_4xx', sa.Integer()),
        sa.Column('tasa_error', sa.Float()),
        sa.Column('lat_p50_ms', sa.Float()),
        sa.Column('lat_p95_ms', sa.Float()),
        sa.Column('lat_p99_ms', sa.Float()),
        sa.Column('lat_max_ms', sa.Float()),
        sa.Column('cpu_pct', sa.Float()),
        sa.Column('mem_mb', sa.Float()),
        sa.Column('mem_pct', sa.Float()),
        sa.Column('hilos', sa.Integer()),
        sa.Column('pool_en_uso', sa.Integer()),
        sa.Column('pool_total', sa.Integer()),
        sa.Column('en_vuelo_max', sa.Integer()),
        sa.Column('rutas', postgresql.JSONB()),
        sa.Column('build', sa.String(20)),
    )
    op.create_index('ix_mediciones_sistema_creado_en', 'mediciones_sistema', ['creado_en'])


def downgrade() -> None:
    op.drop_index('ix_mediciones_sistema_creado_en', table_name='mediciones_sistema')
    op.drop_table('mediciones_sistema')
