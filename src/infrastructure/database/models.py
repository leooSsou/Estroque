from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from src.infrastructure.database.mixins import HasTenant


class Base(DeclarativeBase):
    """
    Classe base declarativa do SQLAlchemy 2.0.
    """

class TenantModel(Base):
    """
    Representação física da tabela tenants (inquilinos).
    """
    __tablename__ = "tenants"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    nome_fantasia: Mapped[str] = mapped_column(String(150), nullable=False)
    razao_social: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    cnpj: Mapped[str | None] = mapped_column(String(14), unique=True, nullable=True)
    data_cadastro: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False
    )
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    plano: Mapped[str] = mapped_column(String(20), default="PRO", nullable=False)
    limite_lojas: Mapped[int] = mapped_column(default=5, nullable=False)
    limite_usuarios: Mapped[int] = mapped_column(default=10, nullable=False)
    modulos_customizados: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    demo_segmento: Mapped[str | None] = mapped_column(String(30), nullable=True)
    demo_expira_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

class UsuarioModel(HasTenant, Base):
    """
    Representação física da tabela usuarios (colaboradores/acesso).
    """
    __tablename__ = "usuarios"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    senha_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    
    # Campo opcional para vincular à loja física (será configurado no futuro)
    loja_atribuida_id: Mapped[UUID | None] = mapped_column(nullable=True)


class LojaModel(HasTenant, Base):
    """
    Representação física da tabela lojas (filiais do tenant).
    """
    __tablename__ = "lojas"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    cnpj: Mapped[str | None] = mapped_column(String(14), unique=True, nullable=True)
    endereco: Mapped[str] = mapped_column(String(255), nullable=False)
    ativo: Mapped[bool] = mapped_column(default=True, nullable=False)


class ProdutoModel(HasTenant, Base):
    """
    Representação física da tabela produtos (catálogo de produtos).
    """
    __tablename__ = "produtos"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    sku: Mapped[str] = mapped_column(String(50), nullable=False)
    preco_custo: Mapped[float] = mapped_column(Float, nullable=False)
    preco_venda: Mapped[float] = mapped_column(Float, nullable=False)
    markup: Mapped[float] = mapped_column(Float, nullable=False)
    codigo_barras: Mapped[str | None] = mapped_column(String(50), nullable=True)
    imagem_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    fornecedor_id: Mapped[UUID | None] = mapped_column(ForeignKey("fornecedores.id"), nullable=True)
    produto_pai_id: Mapped[UUID | None] = mapped_column(ForeignKey("produtos.id", ondelete="CASCADE"), nullable=True)
    variacoes: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    pai: Mapped["ProdutoModel | None"] = relationship("ProdutoModel", remote_side=[id], back_populates="filhos")
    filhos: Mapped[list["ProdutoModel"]] = relationship("ProdutoModel", back_populates="pai", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("sku", "tenant_id", name="uq_produtos_sku_tenant"),
    )



class ClienteModel(HasTenant, Base):
    """
    Representação física da tabela clientes.
    """
    __tablename__ = "clientes"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(100), nullable=False)
    documento: Mapped[str] = mapped_column(String(14), nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    limite_credito: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    saldo_devedor_crediario: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    credito_loja: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    __table_args__ = (
        UniqueConstraint("documento", "tenant_id", name="uq_clientes_documento_tenant"),
    )


class FornecedorModel(HasTenant, Base):
    """
    Representação física da tabela fornecedores.
    """
    __tablename__ = "fornecedores"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    nome_fantasia: Mapped[str] = mapped_column(String(100), nullable=False)
    razao_social: Mapped[str] = mapped_column(String(100), nullable=False)
    cnpj: Mapped[str] = mapped_column(String(14), nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("cnpj", "tenant_id", name="uq_fornecedores_cnpj_tenant"),
    )


class EstoqueSaldoModel(HasTenant, Base):
    """
    Representação física da tabela estoque_saldos.
    """
    __tablename__ = "estoque_saldos"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    loja_id: Mapped[UUID] = mapped_column(ForeignKey("lojas.id", ondelete="CASCADE"), nullable=False)
    produto_id: Mapped[UUID] = mapped_column(ForeignKey("produtos.id", ondelete="CASCADE"), nullable=False)
    quantidade: Mapped[int] = mapped_column(default=0, nullable=False)

    __table_args__ = (
        UniqueConstraint("loja_id", "produto_id", "tenant_id", name="uq_estoque_saldos_loja_produto_tenant"),
    )


class EstoqueMovimentacaoModel(HasTenant, Base):
    """
    Representação física da tabela estoque_movimentacoes (ledger).
    """
    __tablename__ = "estoque_movimentacoes"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    loja_id: Mapped[UUID] = mapped_column(ForeignKey("lojas.id", ondelete="CASCADE"), nullable=False)
    produto_id: Mapped[UUID] = mapped_column(ForeignKey("produtos.id", ondelete="CASCADE"), nullable=False)
    tipo: Mapped[str] = mapped_column(String(10), nullable=False)
    quantidade: Mapped[int] = mapped_column(nullable=False)
    motivo: Mapped[str] = mapped_column(String(255), nullable=False)
    data_movimentacao: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False
    )


class TransferenciaEstoqueModel(HasTenant, Base):
    """
    Representação física da tabela transferencias_estoque (Movimentações Interlojas).
    """
    __tablename__ = "transferencias_estoque"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    loja_origem_id: Mapped[UUID] = mapped_column(ForeignKey("lojas.id", ondelete="RESTRICT"), nullable=False)
    loja_destino_id: Mapped[UUID] = mapped_column(ForeignKey("lojas.id", ondelete="RESTRICT"), nullable=False)
    produto_id: Mapped[UUID] = mapped_column(ForeignKey("produtos.id", ondelete="RESTRICT"), nullable=False)
    quantidade: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="SOLICITADO")
    solicitado_por_id: Mapped[UUID] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False)
    aprovado_por_id: Mapped[UUID | None] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=True)
    justificativa: Mapped[str | None] = mapped_column(String(255), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False
    )


class AuditoriaFisicaModel(HasTenant, Base):
    """
    Representação física da tabela auditorias_fisicas.
    """
    __tablename__ = "auditorias_fisicas"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    loja_id: Mapped[UUID] = mapped_column(ForeignKey("lojas.id", ondelete="RESTRICT"), nullable=False)
    data_auditoria: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False
    )
    itens = relationship("AuditoriaFisicaItemModel", back_populates="auditoria", cascade="all, delete-orphan")


class AuditoriaFisicaItemModel(Base):
    """
    Representação física da tabela auditoria_fisica_itens.
    """
    __tablename__ = "auditoria_fisica_itens"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    auditoria_id: Mapped[UUID] = mapped_column(ForeignKey("auditorias_fisicas.id", ondelete="CASCADE"), nullable=False)
    produto_id: Mapped[UUID] = mapped_column(ForeignKey("produtos.id", ondelete="RESTRICT"), nullable=False)
    quantidade_fisica: Mapped[int] = mapped_column(nullable=False)
    quantidade_sistema: Mapped[int] = mapped_column(nullable=False)

    auditoria = relationship("AuditoriaFisicaModel", back_populates="itens")


class VendaModel(HasTenant, Base):
    """
    Representação física da tabela vendas.
    """
    __tablename__ = "vendas"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    loja_id: Mapped[UUID] = mapped_column(ForeignKey("lojas.id", ondelete="RESTRICT"), nullable=False)
    cliente_id: Mapped[UUID | None] = mapped_column(ForeignKey("clientes.id", ondelete="RESTRICT"), nullable=True)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDENTE")
    forma_pagamento: Mapped[str] = mapped_column(String(20), nullable=False)
    valor_total: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    desconto: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    data_venda: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False
    )

    itens = relationship("ItemVendaModel", back_populates="venda", cascade="all, delete-orphan")
    pagamentos = relationship("PagamentoVendaModel", back_populates="venda", cascade="all, delete-orphan")
    devolucoes = relationship("DevolucaoModel", back_populates="venda", cascade="all, delete-orphan")


class PagamentoVendaModel(HasTenant, Base):
    """
    Representação física da tabela pagamentos_venda (Split Payment).
    """
    __tablename__ = "pagamentos_venda"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    venda_id: Mapped[UUID] = mapped_column(ForeignKey("vendas.id", ondelete="CASCADE"), nullable=False)
    forma_pagamento: Mapped[str] = mapped_column(String(20), nullable=False)
    valor: Mapped[float] = mapped_column(Float, nullable=False)

    venda = relationship("VendaModel", back_populates="pagamentos")


class ItemVendaModel(HasTenant, Base):
    """
    Representação física da tabela itens_venda.
    """
    __tablename__ = "itens_venda"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    venda_id: Mapped[UUID] = mapped_column(ForeignKey("vendas.id", ondelete="CASCADE"), nullable=False)
    produto_id: Mapped[UUID] = mapped_column(ForeignKey("produtos.id", ondelete="RESTRICT"), nullable=False)
    quantidade: Mapped[int] = mapped_column(nullable=False)
    preco_unitario: Mapped[float] = mapped_column(Float, nullable=False)

    venda = relationship("VendaModel", back_populates="itens")


class FinanceiroLancamentoModel(HasTenant, Base):
    """
    Representação física da tabela financeiro_lancamentos.
    """
    __tablename__ = "financeiro_lancamentos"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    loja_id: Mapped[UUID] = mapped_column(ForeignKey("lojas.id", ondelete="RESTRICT"), nullable=False)
    cliente_id: Mapped[UUID | None] = mapped_column(ForeignKey("clientes.id", ondelete="SET NULL"), nullable=True, index=True)
    venda_id: Mapped[UUID | None] = mapped_column(ForeignKey("vendas.id", ondelete="SET NULL"), nullable=True, index=True)
    tipo: Mapped[str] = mapped_column(String(10), nullable=False)  # "RECEITA" ou "DESPESA"
    valor: Mapped[float] = mapped_column(Float, nullable=False)
    categoria: Mapped[str] = mapped_column(String(50), nullable=False)
    status_pagamento: Mapped[str] = mapped_column(String(20), nullable=False)  # "PENDENTE" ou "PAGO"
    data_lancamento: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False
    )
    data_pagamento: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    loja = relationship("LojaModel")


class DevolucaoModel(HasTenant, Base):
    """
    Representação física da tabela devolucoes.
    """
    __tablename__ = "devolucoes"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    venda_id: Mapped[UUID] = mapped_column(ForeignKey("vendas.id", ondelete="CASCADE"), nullable=False)
    loja_id: Mapped[UUID] = mapped_column(ForeignKey("lojas.id", ondelete="RESTRICT"), nullable=False)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False)
    cliente_id: Mapped[UUID | None] = mapped_column(ForeignKey("clientes.id", ondelete="RESTRICT"), nullable=True)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False, default="DEVOLUCAO")  # DEVOLUCAO, TROCA
    tipo_resolucao: Mapped[str] = mapped_column(String(30), nullable=False)  # CREDITO_LOJA, REEMBOLSO_CAIXA, ABATIMENTO_CREDIARIO
    valor_total: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    motivo: Mapped[str] = mapped_column(String(255), nullable=False)
    data_devolucao: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False
    )

    venda = relationship("VendaModel", back_populates="devolucoes")
    itens = relationship("ItemDevolucaoModel", back_populates="devolucao", cascade="all, delete-orphan")


class ItemDevolucaoModel(HasTenant, Base):
    """
    Representação física da tabela itens_devolucao.
    """
    __tablename__ = "itens_devolucao"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    devolucao_id: Mapped[UUID] = mapped_column(ForeignKey("devolucoes.id", ondelete="CASCADE"), nullable=False)
    item_venda_id: Mapped[UUID] = mapped_column(ForeignKey("itens_venda.id", ondelete="RESTRICT"), nullable=False)
    produto_id: Mapped[UUID] = mapped_column(ForeignKey("produtos.id", ondelete="RESTRICT"), nullable=False)
    quantidade: Mapped[int] = mapped_column(nullable=False)
    preco_unitario: Mapped[float] = mapped_column(Float, nullable=False)
    valor_total: Mapped[float] = mapped_column(Float, nullable=False)
    retornar_ao_estoque: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    condicao: Mapped[str] = mapped_column(String(20), default="PERFEITO", nullable=False)

    devolucao = relationship("DevolucaoModel", back_populates="itens")
    item_venda = relationship("ItemVendaModel")
    produto = relationship("ProdutoModel")


class PlanoConfigModel(Base):
    """
    Configuração de planos comerciais da plataforma SaaS gerenciados pelo Super-Admin.
    """
    __tablename__ = "planos_config"

    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # STARTER, PRO, ENTERPRISE
    nome: Mapped[str] = mapped_column(String(50), nullable=False)
    descricao: Mapped[str] = mapped_column(String(100), nullable=False)
    preco_mensal: Mapped[float] = mapped_column(Float, nullable=False)
    limite_lojas: Mapped[int] = mapped_column(nullable=False)
    limite_usuarios: Mapped[int] = mapped_column(nullable=False)
    recursos: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    badge_variant: Mapped[str] = mapped_column(String(20), nullable=False, default="neutral")
    destaque: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class CaixaTurnoModel(HasTenant, Base):
    """
    Representação física da tabela caixa_turnos para auditoria de frente de caixa.
    """
    __tablename__ = "caixa_turnos"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    loja_id: Mapped[UUID] = mapped_column(ForeignKey("lojas.id", ondelete="RESTRICT"), nullable=False, index=True)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False)
    operador_nome: Mapped[str] = mapped_column(String(100), nullable=False)
    aberto: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    fundo_inicial: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    data_abertura: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False
    )
    data_fechamento: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    total_vendas_dinheiro: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_suprimentos: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_sangrias: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    saldo_esperado: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    saldo_informado: Mapped[float | None] = mapped_column(Float, nullable=True)
    diferenca: Mapped[float | None] = mapped_column(Float, nullable=True)
    observacao: Mapped[str | None] = mapped_column(String(255), nullable=True)

    loja = relationship("LojaModel")
    usuario = relationship("UsuarioModel")
    operacoes = relationship("CaixaOperacaoModel", back_populates="turno", cascade="all, delete-orphan", order_by="desc(CaixaOperacaoModel.data_hora)")

    __table_args__ = (
        Index(
            "uq_caixa_turno_aberto_por_loja",
            "loja_id",
            unique=True,
            postgresql_where=text("aberto = true"),
            sqlite_where=text("aberto = 1"),
        ),
    )


class CaixaOperacaoModel(HasTenant, Base):
    """
    Representação física da tabela caixa_operacoes (sangrias, suprimentos, aberturas).
    """
    __tablename__ = "caixa_operacoes"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    turno_id: Mapped[UUID] = mapped_column(ForeignKey("caixa_turnos.id", ondelete="CASCADE"), nullable=False, index=True)
    loja_id: Mapped[UUID] = mapped_column(ForeignKey("lojas.id", ondelete="RESTRICT"), nullable=False)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)  # ABERTURA, SANGRIA, SUPRIMENTO, FECHAMENTO
    valor: Mapped[float] = mapped_column(Float, nullable=False)
    motivo: Mapped[str] = mapped_column(String(255), nullable=False)
    data_hora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False
    )
    operador_nome: Mapped[str] = mapped_column(String(100), nullable=False)

    turno = relationship("CaixaTurnoModel", back_populates="operacoes")


class WebhookEventModel(Base):
    """
    Representação física da tabela webhook_events para absorção e idempotência de webhooks de gateways de pagamento.
    """
    __tablename__ = "webhook_events"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    event_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    gateway: Mapped[str] = mapped_column(String(50), default="stripe", nullable=False)
    tipo: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="RECEBIDO", nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False,
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class IdempotencyKeyModel(HasTenant, Base):
    """
    Representação física da tabela idempotency_keys para garantir idempotência em endpoints de faturamento e pagamentos.
    """
    __tablename__ = "idempotency_keys"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    chave: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    rota: Mapped[str] = mapped_column(String(100), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status_code: Mapped[int] = mapped_column(nullable=False)
    response_body: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "rota", "chave", name="uq_idempotency_tenant_rota_chave"),
    )


class OrcamentoModel(HasTenant, Base):
    """
    Representação física da tabela orcamentos (Propostas comerciais / Orçamentos).
    """
    __tablename__ = "orcamentos"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    loja_id: Mapped[UUID] = mapped_column(ForeignKey("lojas.id", ondelete="RESTRICT"), nullable=False, index=True)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False)
    cliente_id: Mapped[UUID | None] = mapped_column(ForeignKey("clientes.id", ondelete="RESTRICT"), nullable=True)
    numero: Mapped[int] = mapped_column(nullable=False)
    cliente_nome: Mapped[str] = mapped_column(String(120), nullable=False)
    cliente_telefone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ABERTO")
    valor_bruto: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    desconto: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    valor_total: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    validade_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    condicoes_pagamento: Mapped[str | None] = mapped_column(String(255), nullable=True)
    observacoes: Mapped[str | None] = mapped_column(Text, nullable=True)
    venda_id: Mapped[UUID | None] = mapped_column(ForeignKey("vendas.id", ondelete="SET NULL"), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False,
    )

    itens = relationship("ItemOrcamentoModel", back_populates="orcamento", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("tenant_id", "numero", name="uq_orcamentos_tenant_numero"),
    )


class ItemOrcamentoModel(HasTenant, Base):
    """
    Representação física da tabela itens_orcamento.
    """
    __tablename__ = "itens_orcamento"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    orcamento_id: Mapped[UUID] = mapped_column(ForeignKey("orcamentos.id", ondelete="CASCADE"), nullable=False, index=True)
    produto_id: Mapped[UUID | None] = mapped_column(ForeignKey("produtos.id", ondelete="RESTRICT"), nullable=True)
    descricao: Mapped[str] = mapped_column(String(180), nullable=False)
    quantidade: Mapped[int] = mapped_column(nullable=False)
    preco_unitario: Mapped[float] = mapped_column(Float, nullable=False)
    subtotal: Mapped[float] = mapped_column(Float, nullable=False)

    orcamento = relationship("OrcamentoModel", back_populates="itens")





