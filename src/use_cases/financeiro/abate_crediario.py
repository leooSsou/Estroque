from uuid import UUID

from src.domain.entities.financeiro_lancamento import FinanceiroLancamento
from src.domain.repositories.financeiro_lancamento_repository import (
    FinanceiroLancamentoRepository,
)


def abater_receitas_pendentes_crediario(
    financeiro_repo: FinanceiroLancamentoRepository,
    tenant_id: UUID,
    loja_id: UUID,
    valor_abate: float,
) -> None:
    """
    Abate em ordem cronológica (FIFO) os lançamentos de RECEITA PENDENTE
    originados de vendas no crediário para evitar dupla contagem no livro-caixa.
    """
    restante = round(valor_abate, 2)
    if restante <= 0:
        return

    lancamentos = financeiro_repo.listar_por_filtros(
        tenant_id=tenant_id,
        loja_id=loja_id,
        tipo="RECEITA",
    )
    if not isinstance(lancamentos, list):
        return

    pendentes = sorted(
        (
            lanc
            for lanc in lancamentos
            if lanc.status_pagamento == "PENDENTE" and lanc.categoria == "Venda de Produtos"
        ),
        key=lambda lanc: lanc.data_lancamento,
    )

    for pendente in pendentes:
        if restante <= 0:
            break

        saldo_restante_lancamento = round(pendente.valor - restante, 2)
        if saldo_restante_lancamento <= 0:
            restante = round(restante - pendente.valor, 2)
            if hasattr(financeiro_repo, "excluir"):
                financeiro_repo.excluir(pendente.id, tenant_id)
        else:
            lancamento_atualizado = FinanceiroLancamento(
                id=pendente.id,
                loja_id=pendente.loja_id,
                tipo=pendente.tipo,
                valor=saldo_restante_lancamento,
                categoria=pendente.categoria,
                status_pagamento="PENDENTE",
                tenant_id=pendente.tenant_id,
                data_lancamento=pendente.data_lancamento,
                data_pagamento=None,
            )
            financeiro_repo.salvar(lancamento_atualizado)
            restante = 0.0
