from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from src.domain.entities.orcamento import Orcamento
from src.domain.entities.venda import Venda
from src.domain.exceptions.business import ClienteNaoEncontradoException, DomainException
from src.domain.repositories.cliente_repository import ClienteRepository
from src.domain.repositories.estoque_movimentacao_repository import (
    EstoqueMovimentacaoRepository,
)
from src.domain.repositories.estoque_saldo_repository import EstoqueSaldoRepository
from src.domain.repositories.financeiro_lancamento_repository import (
    FinanceiroLancamentoRepository,
)
from src.domain.repositories.loja_repository import LojaRepository
from src.domain.repositories.orcamento_repository import OrcamentoRepository
from src.domain.repositories.produto_repository import ProdutoRepository
from src.domain.repositories.venda_repository import VendaRepository
from src.use_cases.estoque.registrar_venda import (
    RegistrarVendaAdministrativa,
    RegistrarVendaAdministrativaInput,
    RegistrarVendaItemInput,
    RegistrarVendaPagamentoInput,
)


@dataclass(frozen=True)
class ConverterOrcamentoInput:
    orcamento_id: UUID
    usuario_id: UUID
    tenant_id: UUID
    forma_pagamento: str | None = None
    pagamentos: list[RegistrarVendaPagamentoInput] | None = None
    cliente_id: UUID | None = None
    usuario_role: str | None = None


@dataclass(frozen=True)
class ConverterOrcamentoOutput:
    orcamento: Orcamento
    venda: Venda
    mensagem: str


class ConverterOrcamentoEmVenda:
    """
    Caso de Uso: Converter orçamento em venda real no PDV de forma atômica,
    usando lock pessimista para impedir conversão dupla e delegando baixa de
    estoque, crediário e lançamento financeiro ao RegistrarVendaAdministrativa.
    """

    def __init__(
        self,
        orcamento_repo: OrcamentoRepository,
        venda_repo: VendaRepository,
        financeiro_repo: FinanceiroLancamentoRepository,
        loja_repo: LojaRepository,
        cliente_repo: ClienteRepository,
        produto_repo: ProdutoRepository,
        saldo_repo: EstoqueSaldoRepository,
        movimentacao_repo: EstoqueMovimentacaoRepository,
    ) -> None:
        self.orcamento_repo = orcamento_repo
        self.venda_repo = venda_repo
        self.financeiro_repo = financeiro_repo
        self.loja_repo = loja_repo
        self.cliente_repo = cliente_repo
        self.produto_repo = produto_repo
        self.saldo_repo = saldo_repo
        self.movimentacao_repo = movimentacao_repo

    def executar(self, input_data: ConverterOrcamentoInput) -> ConverterOrcamentoOutput:
        orcamento = self.orcamento_repo.obter_por_id_com_lock(
            input_data.orcamento_id, input_data.tenant_id
        )
        if not orcamento:
            raise DomainException("Orçamento não encontrado.")

        if orcamento.status == "CONVERTIDO":
            raise DomainException(f"Orçamento #{orcamento.numero} já foi convertido em venda.")
        if orcamento.status == "CANCELADO":
            raise DomainException(f"Orçamento #{orcamento.numero} está cancelado e não pode ser convertido.")

        if orcamento.validade_em is not None:
            validade_utc = (
                orcamento.validade_em
                if orcamento.validade_em.tzinfo is not None
                else orcamento.validade_em.replace(tzinfo=timezone.utc)
            )
            if validade_utc < datetime.now(timezone.utc):
                raise DomainException(
                    f"Orçamento #{orcamento.numero} está vencido e não pode ser convertido. "
                    "Atualize a validade antes de fechar a venda."
                )

        if any(item.produto_id is None for item in orcamento.itens):
            raise DomainException(
                "Para converter em venda automaticamente, vincule todos os itens avulsos a um produto/serviço cadastrado no catálogo."
            )

        cliente_id_final = input_data.cliente_id or orcamento.cliente_id
        if cliente_id_final is not None:
            cliente = self.cliente_repo.obter_por_id(cliente_id_final, input_data.tenant_id)
            if not cliente or not cliente.ativo:
                raise ClienteNaoEncontradoException(str(cliente_id_final))

        registrar_venda_uc = RegistrarVendaAdministrativa(
            venda_repo=self.venda_repo,
            financeiro_repo=self.financeiro_repo,
            loja_repo=self.loja_repo,
            cliente_repo=self.cliente_repo,
            produto_repo=self.produto_repo,
            saldo_repo=self.saldo_repo,
            movimentacao_repo=self.movimentacao_repo,
        )

        venda_input = RegistrarVendaAdministrativaInput(
            loja_id=orcamento.loja_id,
            usuario_id=input_data.usuario_id,
            cliente_id=cliente_id_final,
            forma_pagamento=input_data.forma_pagamento,
            desconto=orcamento.desconto,
            itens=[
                RegistrarVendaItemInput(
                    produto_id=item.produto_id,  # type: ignore[arg-type]
                    quantidade=item.quantidade,
                    preco_unitario_override=item.preco_unitario,
                )
                for item in orcamento.itens
            ],
            tenant_id=input_data.tenant_id,
            pagamentos=input_data.pagamentos,
            usuario_role=input_data.usuario_role,
        )
        venda_output = registrar_venda_uc.executar(venda_input)

        orcamento_convertido = Orcamento(
            id=orcamento.id,
            loja_id=orcamento.loja_id,
            usuario_id=orcamento.usuario_id,
            cliente_id=venda_output.venda.cliente_id,
            numero=orcamento.numero,
            cliente_nome=orcamento.cliente_nome,
            cliente_telefone=orcamento.cliente_telefone,
            status="CONVERTIDO",
            valor_bruto=orcamento.valor_bruto,
            desconto=orcamento.desconto,
            valor_total=orcamento.valor_total,
            validade_em=orcamento.validade_em,
            condicoes_pagamento=orcamento.condicoes_pagamento,
            observacoes=orcamento.observacoes,
            venda_id=venda_output.venda.id,
            itens=orcamento.itens,
            tenant_id=orcamento.tenant_id,
            criado_em=orcamento.criado_em,
        )
        orcamento_salvo = self.orcamento_repo.salvar(orcamento_convertido)

        return ConverterOrcamentoOutput(
            orcamento=orcamento_salvo,
            venda=venda_output.venda,
            mensagem=f"Orçamento #{orcamento_salvo.numero} convertido na venda #{str(venda_output.venda.id)[:8]}.",
        )
