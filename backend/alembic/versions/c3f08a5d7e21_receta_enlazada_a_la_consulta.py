"""La receta sabe de qué consulta salió

Revision ID: c3f08a5d7e21
Revises: b4e7a1c902d5
Create Date: 2026-12-30
"""
from alembic import op
import sqlalchemy as sa

revision = "c3f08a5d7e21"
down_revision = "b4e7a1c902d5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Si se borra la consulta, la receta ya entregada se conserva.
    op.add_column("recetas", sa.Column(
        "historia_id", sa.Integer(),
        sa.ForeignKey("historias_clinicas.id", ondelete="SET NULL", name="fk_recetas_historia"), nullable=True))
    # Una consulta, una receta: dos guardados a la vez no pueden dejar dos.
    op.create_index("uq_recetas_historia_id", "recetas", ["historia_id"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_recetas_historia_id", table_name="recetas")
    op.drop_constraint("fk_recetas_historia", "recetas", type_="foreignkey")
    op.drop_column("recetas", "historia_id")
