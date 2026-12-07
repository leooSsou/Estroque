from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import UUID

from src.domain.entities.orcamento import ItemOrcamento, Orcamento
from src.domain.exceptions.business import (
    ClienteNaoEncontradoException,
    DomainException,
    LojaNaoEncontradaException,
    ProdutoNaoEncontradoException,
)
from src.domain.repositories.cliente_repository import ClienteRepository
from src.domain.repositories.loja_repository import LojaRepository
from src.domain.repositories.orcamento_repository import OrcamentoRepository
from src.domain.repositories.produto_repository import ProdutoRepository


@dataclass(frozen=True)
class ItemOrcamentoInput:
    quantidade: int
    produto_id: UUID | None = None
    descricao: str | None = None
    preco_unitario: float | None = None


@dataclass(frozen=True)
class CriarOrcamentoInput:
    loja_id: UUID
    usuario_id: UUID
    tenant_id: UUID
    itens: list[ItemOrcamentoInput] = field(default_factory=list)
    cliente_id: UUID | None = None
    cliente_nome: str | None = None
    cliente_telefone: str | None = None
    desconto: float = 0.0
    validade_em: datetime | None = None
    condicoes_pagamento: str | None = None
    observacoes: str | None = None
    usuario_role: str | None = None
    validade_informada: bool = False


@dataclass(frozen=True)
class AtualizarOrcamentoInput:
    orcamento_id: UUID
    tenant_id: UUID
    itens: list[ItemOrcamentoInput] = field(default_factory=list)
    cliente_id: UUID | None = None
    cliente_nome: str | None = None
    cliente_telefone: str | None = None
    desconto: float = 0.0
    validade_em: datetime | None = None
    condicoes_pagamento: str | None = None
    observacoes: str | None = None
    usuario_role: str | None = None
    validade_informada: bool = False


@dataclass(frozen=True)
class AlterarStatusOrcamentoInput:
    orcamento_id: UUID
    tenant_id: UUID
    status: str


@dataclass(frozen=True)
class OrcamentoOutput:
    orcamento: Orcamento


def _resolver_cliente_e_itens(
    tenant_id: UUID,
    cliente_id: UUID | None,
    cliente_nome: str | None,
    itens_input: list[ItemOrcamentoInput],
    desconto: float,
    usuario_role: str | None,
    cliente_repo: ClienteRepository,
    produto_repo: ProdutoRepository,
) -> tuple[str, list[ItemOrcamento], float, float]:
    """
    Valida cliente, resolve itens do catálogo e avulsos, aplica regra de desconto
    por perfil (máximo 30% para GERENTE) e calcula valor bruto/total.
    """
    if not itens_input:
        raise ValueError("O orçamento deve conter ao menos um item.")

    nome_resolvido = (cliente_nome or "").strip()
    if cliente_id is not None:
        cliente = cliente_repo.obter_por_id(cliente_id, tenant_id)
        if not cliente or not cliente.ativo:
            raise ClienteNaoEncontradoException(str(cliente_id))
        if not nome_resolvido:
            nome_resolvido = cliente.nome

    if not nome_resolvido:
        raise ValueError("Informe o cliente cadastrado ou o nome do cliente para o orçamento.")

    itens_entidade: list[ItemOrcamento] = []
    valor_bruto = 0.0
    desconto_implicito_itens = 0.0

    for item_in in itens_input:
        if item_in.produto_id is not None:
            produto = produto_repo.obter_por_id(item_in.produto_id, tenant_id)
            if not produto or not produto.ativo:
                raise ProdutoNaoEncontradoException(str(item_in.produto_id))
            descricao = (item_in.descricao or "").strip() or produto.nome
            preco_catalogo = float(produto.preco_venda)
            preco_unitario = round(
                float(item_in.preco_unitario if item_in.preco_unitario is not None else produto.preco_venda),
                2,
            )
            if preco_unitario < preco_catalogo:
                desconto_implicito_itens = round(
                    desconto_implicito_itens + round(item_in.quantidade * (preco_catalogo - preco_unitario), 2),
                    2,
                )
        else:
            descricao = (item_in.descricao or "").strip()
            if not descricao:
                raise ValueError("A descrição é obrigatória para itens ou serviços avulsos.")
            if item_in.preco_unitario is None or item_in.preco_unitario <= 0:
                raise ValueError("O preço unitário deve ser maior que zero para itens avulsos.")
            preco_unitario = round(float(item_in.preco_unitario), 2)

        subtotal = round(item_in.quantidade * preco_unitario, 2)
        valor_bruto += subtotal
        itens_entidade.append(
            ItemOrcamento(
                produto_id=item_in.produto_id,
                descricao=descricao,
                quantidade=item_in.quantidade,
                preco_unitario=preco_unitario,
                subtotal=subtotal,
                tenant_id=tenant_id,
            )
        )

    valor_bruto = round(valor_bruto, 2)
    if desconto < 0:
        raise ValueError("O desconto não pode ser negativo.")
    if desconto > valor_bruto:
        raise ValueError("O desconto não pode ser maior que o valor total bruto do orçamento.")

    if usuario_role == "GERENTE":
        if desconto > 0:
            desconto_maximo = round(valor_bruto * 0.30, 2)
            if desconto > desconto_maximo:
                raise ValueError(
                    f"Desconto de R$ {desconto:.2f} excede o limite permitido para o operador "
                    f"(máximo de 30% = R$ {desconto_maximo:.2f}). Descontos superiores exigem aprovação do Proprietário (DONO)."
                )
        if desconto_implicito_itens > 0:
            base_referencia = round(valor_bruto + desconto_implicito_itens, 2)
            desconto_efetivo = round(desconto + desconto_implicito_itens, 2)
            limite_combinado = round(base_referencia * 0.30, 2)
            if desconto_efetivo > limite_combinado:
                raise ValueError(
                    f"Redução total de R$ {desconto_efetivo:.2f} (preço negociado + desconto) excede o limite permitido "
                    f"para o operador (máximo de 30% sobre o catálogo = R$ {limite_combinado:.2f}). "
                    "Descontos superiores exigem aprovação do Proprietário (DONO)."
                )

    valor_total = round(valor_bruto - desconto, 2)
    return nome_resolvido, itens_entidade, valor_bruto, valor_total


class CriarOrcamento:
    """
    Caso de Uso: Criar novo orçamento/proposta comercial sem movimentar estoque nem caixa.
    """

    def __init__(
        self,
        orcamento_repo: OrcamentoRepository,
        loja_repo: LojaRepository,
        cliente_repo: ClienteRepository,
        produto_repo: ProdutoRepository,
    ) -> None:
        self.orcamento_repo = orcamento_repo
        self.loja_repo = loja_repo
        self.cliente_repo = cliente_repo
        self.produto_repo = produto_repo

    def executar(self, input_data: CriarOrcamentoInput) -> OrcamentoOutput:
        loja = self.loja_repo.obter_por_id(input_data.loja_id, input_data.tenant_id)
        if not loja:
            raise LojaNaoEncontradaException(str(input_data.loja_id))

        nome_cliente, itens_entidade, valor_bruto, valor_total = _resolver_cliente_e_itens(
            tenant_id=input_data.tenant_id,
            cliente_id=input_data.cliente_id,
            cliente_nome=input_data.cliente_nome,
            itens_input=input_data.itens,
            desconto=input_data.desconto,
            usuario_role=input_data.usuario_role,
            cliente_repo=self.cliente_repo,
            produto_repo=self.produto_repo,
        )

        proximo_numero = self.orcamento_repo.obter_proximo_numero(input_data.tenant_id)
        validade = input_data.validade_em or (datetime.now(timezone.utc) + timedelta(days=7))

        orcamento = Orcamento(
            loja_id=input_data.loja_id,
            usuario_id=input_data.usuario_id,
            cliente_id=input_data.cliente_id,
            numero=proximo_numero,
            cliente_nome=nome_cliente,
            cliente_telefone=input_data.cliente_telefone,
            status="ABERTO",
            valor_bruto=valor_bruto,
            desconto=round(input_data.desconto, 2),
            valor_total=valor_total,
            validade_em=validade,
            condicoes_pagamento=input_data.condicoes_pagamento,
            observacoes=input_data.observacoes,
            itens=itens_entidade,
            tenant_id=input_data.tenant_id,
        )
        salvo = self.orcamento_repo.salvar(orcamento)
        return OrcamentoOutput(orcamento=salvo)


class AtualizarOrcamento:
    """
    Caso de Uso: Atualizar um orçamento enquanto estiver ABERTO ou APROVADO.
    """

    def __init__(
        self,
        orcamento_repo: OrcamentoRepository,
        cliente_repo: ClienteRepository,
        produto_repo: ProdutoRepository,
    ) -> None:
        self.orcamento_repo = orcamento_repo
        self.cliente_repo = cliente_repo
        self.produto_repo = produto_repo

    def executar(self, input_data: AtualizarOrcamentoInput) -> OrcamentoOutput:
        orcamento = self.orcamento_repo.obter_por_id(input_data.orcamento_id, input_data.tenant_id)
        if not orcamento:
            raise DomainException("Orçamento não encontrado.")
        if orcamento.status not in ("ABERTO", "APROVADO"):
            raise DomainException(f"Orçamentos com status '{orcamento.status}' não podem ser editados.")

        nome_cliente, itens_entidade, valor_bruto, valor_total = _resolver_cliente_e_itens(
            tenant_id=input_data.tenant_id,
            cliente_id=input_data.cliente_id,
            cliente_nome=input_data.cliente_nome,
            itens_input=input_data.itens,
            desconto=input_data.desconto,
            usuario_role=input_data.usuario_role,
            cliente_repo=self.cliente_repo,
            produto_repo=self.produto_repo,
        )

        atualizado = Orcamento(
            id=orcamento.id,
            loja_id=orcamento.loja_id,
            usuario_id=orcamento.usuario_id,
            cliente_id=input_data.cliente_id,
            numero=orcamento.numero,
            cliente_nome=nome_cliente,
            cliente_telefone=input_data.cliente_telefone,
            status="ABERTO",
            valor_bruto=valor_bruto,
            desconto=round(input_data.desconto, 2),
            valor_total=valor_total,
            validade_em=input_data.validade_em if input_data.validade_informada else orcamento.validade_em,
            condicoes_pagamento=input_data.condicoes_pagamento,
            observacoes=input_data.observacoes,
            venda_id=orcamento.venda_id,
            itens=itens_entidade,
            tenant_id=orcamento.tenant_id,
            criado_em=orcamento.criado_em,
        )
        salvo = self.orcamento_repo.salvar(atualizado)
        return OrcamentoOutput(orcamento=salvo)


class AlterarStatusOrcamento:
    """
    Caso de Uso: Aprovar, reabrir ou cancelar um orçamento antes da conversão em venda.
    """

    def __init__(self, orcamento_repo: OrcamentoRepository) -> None:
        self.orcamento_repo = orcamento_repo

    def executar(self, input_data: AlterarStatusOrcamentoInput) -> OrcamentoOutput:
        orcamento = self.orcamento_repo.obter_por_id(input_data.orcamento_id, input_data.tenant_id)
        if not orcamento:
            raise DomainException("Orçamento não encontrado.")
        if orcamento.status in ("CONVERTIDO", "CANCELADO"):
            raise DomainException(
                f"Não é possível alterar o status de um orçamento já '{orcamento.status}'."
            )
        if input_data.status not in ("ABERTO", "APROVADO", "CANCELADO"):
            raise ValueError("Transição de status permitida apenas para ABERTO, APROVADO ou CANCELADO.")

        atualizado = Orcamento(
            id=orcamento.id,
            loja_id=orcamento.loja_id,
            usuario_id=orcamento.usuario_id,
            cliente_id=orcamento.cliente_id,
            numero=orcamento.numero,
            cliente_nome=orcamento.cliente_nome,
            cliente_telefone=orcamento.cliente_telefone,
            status=input_data.status,
            valor_bruto=orcamento.valor_bruto,
            desconto=orcamento.desconto,
            valor_total=orcamento.valor_total,
            validade_em=orcamento.validade_em,
            condicoes_pagamento=orcamento.condicoes_pagamento,
            observacoes=orcamento.observacoes,
            venda_id=orcamento.venda_id,
            itens=orcamento.itens,
            tenant_id=orcamento.tenant_id,
            criado_em=orcamento.criado_em,
        )
        salvo = self.orcamento_repo.salvar(atualizado)
        return OrcamentoOutput(orcamento=salvo)


class ListarOrcamentos:
    """
    Caso de Uso: Listar orçamentos do tenant com filtros opcionais.
    """

    def __init__(self, orcamento_repo: OrcamentoRepository) -> None:
        self.orcamento_repo = orcamento_repo

    def executar(
        self,
        tenant_id: UUID,
        loja_id: UUID | None = None,
        status: str | None = None,
        cliente_id: UUID | None = None,
        busca: str | None = None,
    ) -> list[Orcamento]:
        return self.orcamento_repo.listar_por_filtros(
            tenant_id=tenant_id,
            loja_id=loja_id,
            status=status,
            cliente_id=cliente_id,
            busca=busca,
        )


class ObterOrcamento:
    """
    Caso de Uso: Obter orçamento pelo ID respeitando o isolamento do tenant.
    """

    def __init__(self, orcamento_repo: OrcamentoRepository) -> None:
        self.orcamento_repo = orcamento_repo

    def executar(self, orcamento_id: UUID, tenant_id: UUID) -> OrcamentoOutput:
        orcamento = self.orcamento_repo.obter_por_id(orcamento_id, tenant_id)
        if not orcamento:
            raise DomainException("Orçamento não encontrado.")
        return OrcamentoOutput(orcamento=orcamento)
