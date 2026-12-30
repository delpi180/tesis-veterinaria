"""Una consulta se anula con su motivo; ya no se borra

Revision ID: a7d20f6b91ce
Revises: c3f08a5d7e21
Create Date: 2026-12-30
"""
from alembic import op
import sqlalchemy as sa

revision = "a7d20f6b91ce"
down_revision = "c3f08a5d7e21"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("historias_clinicas", sa.Column("anulada_en", sa.DateTime(timezone=True), nullable=True))
    op.add_column("historias_clinicas", sa.Column("anulada_por", sa.String(120), nullable=True))
    op.add_column("historias_clinicas", sa.Column("anulada_motivo", sa.String(300), nullable=True))


def downgrade() -> None:
    op.drop_column("historias_clinicas", "anulada_motivo")
    op.drop_column("historias_clinicas", "anulada_por")
    op.drop_column("historias_clinicas", "anulada_en")
