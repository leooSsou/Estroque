"""adicionar cliente_id e venda_id em financeiro_lancamentos

Revision ID: h2b3c4d5e6f7
Revises: g1a2b3c4d5e6
Create Date: 2026-12-06 20:40:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'h2b3c4d5e6f7'
down_revision: str | Sequence[str] | None = 'g1a2b3c4d5e6'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('financeiro_lancamentos', sa.Column('cliente_id', sa.Uuid(), nullable=True))
    op.add_column('financeiro_lancamentos', sa.Column('venda_id', sa.Uuid(), nullable=True))
    op.create_foreign_key(
        'fk_financeiro_lancamentos_cliente_id',
        'financeiro_lancamentos',
        'clientes',
        ['cliente_id'],
        ['id'],
        ondelete='SET NULL',
    )
    op.create_foreign_key(
        'fk_financeiro_lancamentos_venda_id',
        'financeiro_lancamentos',
        'vendas',
        ['venda_id'],
        ['id'],
        ondelete='SET NULL',
    )
    op.create_index(
        op.f('ix_financeiro_lancamentos_cliente_id'),
        'financeiro_lancamentos',
        ['cliente_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_financeiro_lancamentos_venda_id'),
        'financeiro_lancamentos',
        ['venda_id'],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_financeiro_lancamentos_venda_id'), table_name='financeiro_lancamentos')
    op.drop_index(op.f('ix_financeiro_lancamentos_cliente_id'), table_name='financeiro_lancamentos')
    op.drop_constraint('fk_financeiro_lancamentos_venda_id', 'financeiro_lancamentos', type_='foreignkey')
    op.drop_constraint('fk_financeiro_lancamentos_cliente_id', 'financeiro_lancamentos', type_='foreignkey')
    op.drop_column('financeiro_lancamentos', 'venda_id')
    op.drop_column('financeiro_lancamentos', 'cliente_id')
