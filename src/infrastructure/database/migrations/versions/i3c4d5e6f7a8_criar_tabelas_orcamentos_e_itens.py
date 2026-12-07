"""criar_tabelas_orcamentos_e_itens

Revision ID: i3c4d5e6f7a8
Revises: h2b3c4d5e6f7
Create Date: 2026-12-06 19:54:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'i3c4d5e6f7a8'
down_revision: str | Sequence[str] | None = 'h2b3c4d5e6f7'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'orcamentos',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('loja_id', sa.Uuid(), nullable=False),
        sa.Column('usuario_id', sa.Uuid(), nullable=False),
        sa.Column('cliente_id', sa.Uuid(), nullable=True),
        sa.Column('numero', sa.Integer(), nullable=False),
        sa.Column('cliente_nome', sa.String(length=120), nullable=False),
        sa.Column('cliente_telefone', sa.String(length=30), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='ABERTO'),
        sa.Column('valor_bruto', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('desconto', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('valor_total', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('validade_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('condicoes_pagamento', sa.String(length=255), nullable=True),
        sa.Column('observacoes', sa.Text(), nullable=True),
        sa.Column('venda_id', sa.Uuid(), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('tenant_id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(['cliente_id'], ['clientes.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['loja_id'], ['lojas.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['venda_id'], ['vendas.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('tenant_id', 'numero', name='uq_orcamentos_tenant_numero'),
    )
    op.create_index('ix_orcamentos_loja_id', 'orcamentos', ['loja_id'], unique=False)

    op.create_table(
        'itens_orcamento',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('orcamento_id', sa.Uuid(), nullable=False),
        sa.Column('produto_id', sa.Uuid(), nullable=True),
        sa.Column('descricao', sa.String(length=180), nullable=False),
        sa.Column('quantidade', sa.Integer(), nullable=False),
        sa.Column('preco_unitario', sa.Float(), nullable=False),
        sa.Column('subtotal', sa.Float(), nullable=False),
        sa.Column('tenant_id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(['orcamento_id'], ['orcamentos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['produto_id'], ['produtos.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_itens_orcamento_orcamento_id', 'itens_orcamento', ['orcamento_id'], unique=False)

    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        for tabela in ('orcamentos', 'itens_orcamento'):
            op.execute(f"ALTER TABLE {tabela} ENABLE ROW LEVEL SECURITY;")
            op.execute(f"DROP POLICY IF EXISTS {tabela}_tenant_isolation_policy ON {tabela};")
            op.execute(f"""
                CREATE POLICY {tabela}_tenant_isolation_policy ON {tabela}
                AS PERMISSIVE
                FOR ALL
                USING (
                    current_setting('app.is_admin_saas', true) = 'true'
                    OR tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
                )
                WITH CHECK (
                    current_setting('app.is_admin_saas', true) = 'true'
                    OR tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
                );
            """)


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        for tabela in ('itens_orcamento', 'orcamentos'):
            op.execute(f"DROP POLICY IF EXISTS {tabela}_tenant_isolation_policy ON {tabela};")
            op.execute(f"ALTER TABLE {tabela} DISABLE ROW LEVEL SECURITY;")

    op.drop_index('ix_itens_orcamento_orcamento_id', table_name='itens_orcamento')
    op.drop_table('itens_orcamento')
    op.drop_index('ix_orcamentos_loja_id', table_name='orcamentos')
    op.drop_table('orcamentos')
