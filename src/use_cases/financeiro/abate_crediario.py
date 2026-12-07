from datetime import datetime, timezone
from uuid import UUID

from src.domain.entities.financeiro_lancamento import FinanceiroLancamento
from src.domain.repositories.financeiro_lancamento_repository import (
    FinanceiroLancamentoRepository,
)


def _normalizar_dt_utc(dt: datetime) -> datetime:
    """Normaliza datetimes naive/aware para UTC antes de ordenar em FIFO."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def abater_receitas_pendentes_crediario(
    financeiro_repo: FinanceiroLancamentoRepository,
    tenant_id: UUID,
    loja_id: UUID | None,
    valor_abate: float,
    cliente_id: UUID | None = None,
    venda_id: UUID | None = None,
) -> None:
    """
    Abate em ordem cronológica (FIFO) os lançamentos de RECEITA PENDENTE
    originados de vendas no crediário para evitar dupla contagem no livro-caixa.
    Respeita o vínculo por venda/cliente (sem jamais abater pendente de outro cliente).
    """
    restante = round(valor_abate, 2)
    if restante <= 0:
        return

    lancamentos = financeiro_repo.listar_por_filtros(
        tenant_id=tenant_id,
        loja_id=None if (cliente_id or venda_id) else loja_id,
        tipo="RECEITA",
    )
    if not isinstance(lancamentos, list):
        return

    candidatos = [
        lanc
        for lanc in lancamentos
        if lanc.status_pagamento == "PENDENTE" and lanc.categoria == "Venda de Produtos"
    ]

    def _ordenar(lista: list[FinanceiroLancamento]) -> list[FinanceiroLancamento]:
        return sorted(lista, key=lambda lanc: _normalizar_dt_utc(lanc.data_lancamento))

    pendentes: list[FinanceiroLancamento] = []
    if venda_id is not None:
        exatos_venda = _ordenar([lanc for lanc in candidatos if lanc.venda_id == venda_id])
        if exatos_venda:
            pendentes = list(exatos_venda)
            if cliente_id is not None:
                pendentes.extend(
                    _ordenar(
                        [lanc for lanc in candidatos if lanc.venda_id != venda_id and lanc.cliente_id == cliente_id]
                    )
                )
        else:
            if cliente_id is not None:
                pendentes.extend(
                    _ordenar(
                        [lanc for lanc in candidatos if lanc.venda_id is None and lanc.cliente_id == cliente_id]
                    )
                )
            pendentes.extend(
                _ordenar(
                    [
                        lanc
                        for lanc in candidatos
                        if lanc.venda_id is None
                        and lanc.cliente_id is None
                        and (loja_id is None or lanc.loja_id == loja_id)
                    ]
                )
            )
    elif cliente_id is not None:
        pendentes.extend(_ordenar([lanc for lanc in candidatos if lanc.cliente_id == cliente_id]))
        pendentes.extend(
            _ordenar(
                [
                    lanc
                    for lanc in candidatos
                    if lanc.cliente_id is None and (loja_id is None or lanc.loja_id == loja_id)
                ]
            )
        )
    else:
        pendentes.extend(_ordenar([lanc for lanc in candidatos if loja_id is None or lanc.loja_id == loja_id]))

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
                cliente_id=pendente.cliente_id,
                venda_id=pendente.venda_id,
            )
            financeiro_repo.salvar(lancamento_atualizado)
            restante = 0.0
