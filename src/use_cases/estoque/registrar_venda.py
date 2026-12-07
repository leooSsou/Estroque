from dataclasses import dataclass, field
from uuid import UUID

from src.domain.entities.cliente import Cliente
from src.domain.entities.estoque_movimentacao import EstoqueMovimentacao
from src.domain.entities.estoque_saldo import EstoqueSaldo
from src.domain.entities.financeiro_lancamento import FinanceiroLancamento
from src.domain.entities.item_venda import ItemVenda
from src.domain.entities.pagamento_venda import PagamentoVenda
from src.domain.entities.venda import Venda
from src.domain.exceptions.business import (
    ClienteNaoEncontradoException,
    EstoqueInsuficienteException,
    LimiteCreditoExcedidoException,
    LojaNaoEncontradaException,
    ProdutoNaoEncontradoException,
)
from src.domain.repositories.cliente_repository import ClienteRepository
from src.domain.repositories.estoque_movimentacao_repository import (
    EstoqueMovimentacaoRepository,
)
from src.domain.repositories.estoque_saldo_repository import EstoqueSaldoRepository
from src.domain.repositories.financeiro_lancamento_repository import (
    FinanceiroLancamentoRepository,
)
from src.domain.repositories.loja_repository import LojaRepository
from src.domain.repositories.produto_repository import ProdutoRepository
from src.domain.repositories.venda_repository import VendaRepository


@dataclass(frozen=True)
class RegistrarVendaItemInput:
    produto_id: UUID
    quantidade: int
    preco_unitario_override: float | None = None


@dataclass(frozen=True)
class RegistrarVendaPagamentoInput:
    forma_pagamento: str
    valor: float
    detalhes: dict | None = None


@dataclass(frozen=True)
class RegistrarVendaAdministrativaInput:
    loja_id: UUID
    usuario_id: UUID
    cliente_id: UUID | None
    forma_pagamento: str | None = None
    desconto: float = 0.0
    itens: list[RegistrarVendaItemInput] = field(default_factory=list)
    tenant_id: UUID = field(default_factory=UUID)
    pagamentos: list[RegistrarVendaPagamentoInput] | None = None
    usuario_role: str | None = None


@dataclass(frozen=True)
class RegistrarVendaAdministrativaOutput:
    venda: Venda


class RegistrarVendaAdministrativa:
    """
    Caso de Uso: Registrar Venda Administrativa
    Valida a loja, cliente, produtos, limites de crediário (inclusive proporcional no Split Payment),
    executa lock pessimista nos saldos de estoque, debita as quantidades físicas e gera movimentações
    de saída, além de conciliar os lançamentos financeiros de cada pagamento.
    """
    def __init__(
        self,
        venda_repo: VendaRepository,
        financeiro_repo: FinanceiroLancamentoRepository,
        loja_repo: LojaRepository,
        cliente_repo: ClienteRepository,
        produto_repo: ProdutoRepository,
        saldo_repo: EstoqueSaldoRepository,
        movimentacao_repo: EstoqueMovimentacaoRepository,
    ) -> None:
        self.venda_repo = venda_repo
        self.financeiro_repo = financeiro_repo
        self.loja_repo = loja_repo
        self.cliente_repo = cliente_repo
        self.produto_repo = produto_repo
        self.saldo_repo = saldo_repo
        self.movimentacao_repo = movimentacao_repo

    def executar(self, input_data: RegistrarVendaAdministrativaInput) -> RegistrarVendaAdministrativaOutput:
        # 1. Valida Loja (BOLA)
        loja = self.loja_repo.obter_por_id(input_data.loja_id, input_data.tenant_id)
        if not loja:
            raise LojaNaoEncontradaException(str(input_data.loja_id))

        # 2. Pré-carrega e valida os produtos da venda
        itens_venda = []
        valor_total_bruto = 0.0
        valor_catalogo_bruto = 0.0
        teve_override_preco = False

        for item_input in input_data.itens:
            produto = self.produto_repo.obter_por_id(item_input.produto_id, input_data.tenant_id)
            if not produto or not produto.ativo:
                raise ProdutoNaoEncontradoException(str(item_input.produto_id))

            if item_input.preco_unitario_override is not None:
                if item_input.preco_unitario_override <= 0:
                    raise ValueError("O preço unitário do item deve ser maior que zero.")
                preco_aplicado = round(float(item_input.preco_unitario_override), 2)
                teve_override_preco = True
            else:
                preco_aplicado = produto.preco_venda

            subtotal = round(preco_aplicado * item_input.quantidade, 2)
            valor_total_bruto = round(valor_total_bruto + subtotal, 2)
            valor_catalogo_bruto = round(
                valor_catalogo_bruto + round(produto.preco_venda * item_input.quantidade, 2),
                2,
            )

            itens_venda.append(
                ItemVenda(
                    produto_id=item_input.produto_id,
                    quantidade=item_input.quantidade,
                    preco_unitario=preco_aplicado,
                    tenant_id=input_data.tenant_id,
                )
            )

        # 3. Calcula total líquido e valida limites de desconto por perfil
        if input_data.desconto > valor_total_bruto:
            raise ValueError("O desconto não pode ser maior que o valor total bruto dos produtos.")

        valor_total_liquido = round(valor_total_bruto - input_data.desconto, 2)

        if input_data.usuario_role == "GERENTE":
            if input_data.desconto > 0:
                desconto_maximo_gerente = round(valor_total_bruto * 0.30, 2)
                if input_data.desconto > desconto_maximo_gerente:
                    raise ValueError(
                        f"Desconto de R$ {input_data.desconto:.2f} excede o limite permitido para o operador (máximo de 30% = R$ {desconto_maximo_gerente:.2f}). "
                        "Descontos superiores exigem aprovação do Proprietário (DONO)."
                    )
            if teve_override_preco and valor_catalogo_bruto > 0 and valor_total_liquido < valor_catalogo_bruto:
                desconto_efetivo = round(valor_catalogo_bruto - valor_total_liquido, 2)
                limite_combinado = round(valor_catalogo_bruto * 0.30, 2)
                if desconto_efetivo > limite_combinado:
                    raise ValueError(
                        f"Redução total de R$ {desconto_efetivo:.2f} (preço negociado + desconto) excede o limite permitido "
                        f"para o operador (máximo de 30% sobre o catálogo = R$ {limite_combinado:.2f}). "
                        "Descontos superiores exigem aprovação do Proprietário (DONO)."
                    )

        # 4. Processa formas de pagamento (Split Payment vs Pagamento Único)
        pagamentos_entidade: list[PagamentoVenda] = []
        if input_data.pagamentos and len(input_data.pagamentos) > 0:
            soma_pagamentos = round(sum(p.valor for p in input_data.pagamentos), 2)
            if soma_pagamentos != valor_total_liquido:
                raise ValueError(
                    f"A soma dos pagamentos (R$ {soma_pagamentos:.2f}) não coincide com o valor líquido da venda (R$ {valor_total_liquido:.2f})."
                )
            for p in input_data.pagamentos:
                pagamentos_entidade.append(
                    PagamentoVenda(
                        forma_pagamento=p.forma_pagamento,
                        valor=p.valor,
                        tenant_id=input_data.tenant_id,
                        detalhes=p.detalhes,
                    )
                )
            formas_distintas = {p.forma_pagamento for p in pagamentos_entidade}
            forma_pagamento_principal = pagamentos_entidade[0].forma_pagamento if len(formas_distintas) == 1 else "MULTIPLO"
        else:
            if not input_data.forma_pagamento:
                raise ValueError("A forma de pagamento ou lista de pagamentos deve ser informada.")
            forma_pagamento_principal = input_data.forma_pagamento
            pagamentos_entidade.append(
                PagamentoVenda(
                    forma_pagamento=forma_pagamento_principal,
                    valor=valor_total_liquido,
                    tenant_id=input_data.tenant_id,
                )
            )

        # 5. Se houver crediário ou crédito de loja, valida o cliente e limites
        valor_crediario = round(sum(p.valor for p in pagamentos_entidade if p.forma_pagamento == "CREDIARIO"), 2)
        valor_credito_loja = round(sum(p.valor for p in pagamentos_entidade if p.forma_pagamento == "CREDITO_LOJA"), 2)

        if valor_crediario > 0 or valor_credito_loja > 0:
            if not input_data.cliente_id:
                raise ValueError("O cliente_id é obrigatório para vendas realizadas no crediário ou com crédito da loja.")

            if hasattr(self.cliente_repo, "obter_por_id_com_lock"):
                cliente = self.cliente_repo.obter_por_id_com_lock(input_data.cliente_id, input_data.tenant_id)
            else:
                cliente = self.cliente_repo.obter_por_id(input_data.cliente_id, input_data.tenant_id)
            if not cliente or not cliente.ativo:
                raise ClienteNaoEncontradoException(str(input_data.cliente_id))

            novo_saldo_devedor = cliente.saldo_devedor_crediario
            novo_credito_loja = cliente.credito_loja

            if valor_crediario > 0:
                novo_saldo_devedor = cliente.saldo_devedor_crediario + valor_crediario
                if novo_saldo_devedor > cliente.limite_credito:
                    raise LimiteCreditoExcedidoException(
                        cliente_id=str(cliente.id),
                        limite=cliente.limite_credito,
                        saldo_atual=cliente.saldo_devedor_crediario,
                        solicitado=valor_crediario,
                    )

            if valor_credito_loja > 0:
                if cliente.credito_loja < valor_credito_loja:
                    raise ValueError(
                        f"Saldo de crédito em loja insuficiente. Disponível: R$ {cliente.credito_loja:.2f}, Solicitado: R$ {valor_credito_loja:.2f}."
                    )
                novo_credito_loja = round(cliente.credito_loja - valor_credito_loja, 2)

            cliente_atualizado = Cliente(
                id=cliente.id,
                nome=cliente.nome,
                email=cliente.email,
                documento=cliente.documento,
                tenant_id=cliente.tenant_id,
                ativo=cliente.ativo,
                limite_credito=cliente.limite_credito,
                saldo_devedor_crediario=novo_saldo_devedor,
                credito_loja=novo_credito_loja,
            )
            self.cliente_repo.salvar(cliente_atualizado)
        elif input_data.cliente_id is not None:
            cliente = self.cliente_repo.obter_por_id(input_data.cliente_id, input_data.tenant_id)
            if not cliente or not cliente.ativo:
                raise ClienteNaoEncontradoException(str(input_data.cliente_id))

        # 6. Lock pessimista nos saldos de estoque e débito
        for item_input in input_data.itens:
            saldo = self.saldo_repo.obter_por_loja_e_produto_com_lock(
                input_data.loja_id, item_input.produto_id, input_data.tenant_id
            )
            disponivel = saldo.quantidade if saldo else 0

            if disponivel < item_input.quantidade:
                raise EstoqueInsuficienteException(
                    produto_id=str(item_input.produto_id),
                    loja_id=str(input_data.loja_id),
                    disponivel=disponivel,
                    solicitado=item_input.quantidade,
                )

            nova_quantidade = disponivel - item_input.quantidade

            if saldo:
                saldo_atualizado = EstoqueSaldo(
                    id=saldo.id,
                    loja_id=saldo.loja_id,
                    produto_id=saldo.produto_id,
                    quantidade=nova_quantidade,
                    tenant_id=saldo.tenant_id,
                )
            else:
                saldo_atualizado = EstoqueSaldo(
                    loja_id=input_data.loja_id,
                    produto_id=item_input.produto_id,
                    quantidade=nova_quantidade,
                    tenant_id=input_data.tenant_id,
                )
            self.saldo_repo.salvar(saldo_atualizado)

            # Registra movimentação de saída no ledger
            mov = EstoqueMovimentacao(
                loja_id=input_data.loja_id,
                produto_id=item_input.produto_id,
                tipo="SAIDA",
                quantidade=item_input.quantidade,
                motivo="Venda administrativa",
                tenant_id=input_data.tenant_id,
            )
            self.movimentacao_repo.salvar(mov)

        # 7. Salva a Venda
        # Status é PENDENTE se contiver parcela em crediário, senão PAGO
        status_inicial = "PENDENTE" if valor_crediario > 0 else "PAGO"

        venda = Venda(
            loja_id=input_data.loja_id,
            usuario_id=input_data.usuario_id,
            cliente_id=input_data.cliente_id,
            status=status_inicial,
            forma_pagamento=forma_pagamento_principal,
            valor_total=valor_total_liquido,
            desconto=input_data.desconto,
            tenant_id=input_data.tenant_id,
            itens=itens_venda,
            pagamentos=pagamentos_entidade,
        )
        venda_salva = self.venda_repo.salvar(venda)

        # 8. Registra Lançamento Financeiro Automático (RECEITA) para cada pagamento
        #    Pagamentos em CREDITO_LOJA consomem saldo já recebido anteriormente (devolução),
        #    portanto não geram nova receita no livro-caixa.
        for pag in venda_salva.pagamentos:
            if pag.forma_pagamento == "CREDITO_LOJA" or pag.valor <= 0:
                continue
            status_pagamento = "PENDENTE" if pag.forma_pagamento == "CREDIARIO" else "PAGO"
            lancamento = FinanceiroLancamento(
                loja_id=venda_salva.loja_id,
                tipo="RECEITA",
                valor=pag.valor,
                categoria="Venda de Produtos",
                status_pagamento=status_pagamento,
                tenant_id=venda_salva.tenant_id,
                data_lancamento=venda_salva.data_venda,
                data_pagamento=venda_salva.data_venda if status_pagamento == "PAGO" else None,
                cliente_id=venda_salva.cliente_id,
                venda_id=venda_salva.id,
            )
            self.financeiro_repo.salvar(lancamento)

        return RegistrarVendaAdministrativaOutput(venda=venda_salva)
