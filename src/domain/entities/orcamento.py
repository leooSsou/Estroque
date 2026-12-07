from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4

STATUS_ORCAMENTO_VALIDOS = {"ABERTO", "APROVADO", "CONVERTIDO", "CANCELADO"}


@dataclass(frozen=True)
class ItemOrcamento:
    """
    Entidade de domínio pura que representa um item (produto ou serviço avulso) de um orçamento.
    """

    descricao: str
    quantidade: int
    preco_unitario: float
    tenant_id: UUID
    produto_id: UUID | None = None
    id: UUID = field(default_factory=uuid4)
    orcamento_id: UUID | None = None
    subtotal: float | None = None

    def __post_init__(self) -> None:
        if not self.descricao or not self.descricao.strip():
            raise ValueError("A descrição do item do orçamento é obrigatória.")
        if not isinstance(self.quantidade, int) or self.quantidade <= 0:
            raise ValueError("A quantidade do item deve ser um inteiro maior que zero.")
        if not isinstance(self.preco_unitario, (int, float)) or self.preco_unitario <= 0:
            raise ValueError("O preço unitário do item deve ser maior que zero.")
        if not isinstance(self.tenant_id, UUID):
            raise ValueError("O tenant_id do item deve ser um UUID válido.")
        if self.produto_id is not None and not isinstance(self.produto_id, UUID):
            raise ValueError("O produto_id do item deve ser um UUID válido.")
        if self.subtotal is None:
            object.__setattr__(self, "subtotal", round(self.quantidade * self.preco_unitario, 2))


@dataclass(frozen=True)
class Orcamento:
    """
    Entidade de domínio pura que representa uma proposta comercial / orçamento.
    """

    loja_id: UUID
    usuario_id: UUID
    cliente_nome: str
    tenant_id: UUID
    numero: int = 1
    cliente_id: UUID | None = None
    cliente_telefone: str | None = None
    status: str = "ABERTO"
    valor_bruto: float = 0.0
    desconto: float = 0.0
    valor_total: float = 0.0
    validade_em: datetime | None = None
    condicoes_pagamento: str | None = None
    observacoes: str | None = None
    venda_id: UUID | None = None
    itens: list[ItemOrcamento] = field(default_factory=list)
    id: UUID = field(default_factory=uuid4)
    criado_em: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        if not isinstance(self.loja_id, UUID):
            raise ValueError("O loja_id deve ser um UUID válido.")
        if not isinstance(self.usuario_id, UUID):
            raise ValueError("O usuario_id deve ser um UUID válido.")
        if not isinstance(self.tenant_id, UUID):
            raise ValueError("O tenant_id deve ser um UUID válido.")
        if not self.cliente_nome or not self.cliente_nome.strip():
            raise ValueError("O nome do cliente no orçamento é obrigatório.")
        if self.status not in STATUS_ORCAMENTO_VALIDOS:
            raise ValueError(f"Status de orçamento inválido: '{self.status}'.")
        if not isinstance(self.numero, int) or self.numero < 1:
            raise ValueError("O número do orçamento deve ser maior ou igual a 1.")
        if self.desconto < 0:
            raise ValueError("O desconto não pode ser negativo.")
        if self.valor_bruto < 0 or self.valor_total < 0:
            raise ValueError("Os valores do orçamento não podem ser negativos.")
