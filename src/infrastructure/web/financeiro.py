from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from src.domain.entities.financeiro_lancamento import FinanceiroLancamento
from src.domain.entities.usuario import Usuario
from src.domain.exceptions.business import (
    DomainException,
    LojaNaoEncontradaException,
)
from src.infrastructure.database.repositorios_concrete import (
    RepositorioFinanceiroLancamentoSQLAlchemy,
    RepositorioLojaSQLAlchemy,
)
from src.infrastructure.database.session import get_db
from src.infrastructure.web.authorization import exigir_acesso_loja, verificar_modulo_ativo
from src.infrastructure.web.dependencies import get_current_user
from src.infrastructure.web.idempotency import (
    processar_idempotencia_antes,
    salvar_idempotencia_depois,
)
from src.infrastructure.web.schemas import (
    FinanceiroLancamentoResponse,
    RegistrarDespesaRequest,
    RegistrarReceitaRequest,
)
from src.use_cases.financeiro.listar_lancamentos import (
    ListarLancamentosFinanceiros,
    ListarLancamentosInput,
)
from src.use_cases.financeiro.registrar_despesa import (
    QuitarLancamentoFinanceiro,
    QuitarLancamentoInput,
    RegistrarDespesaInput,
    RegistrarDespesaLoja,
)

router = APIRouter(
    prefix="/financeiro",
    tags=["Gestão Financeira & Caixa"],
    dependencies=[Depends(verificar_modulo_ativo("financeiro"))],
)

@router.post("/despesas", response_model=FinanceiroLancamentoResponse, status_code=status.HTTP_201_CREATED)
def registrar_despesa(
    request: RegistrarDespesaRequest,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
) -> FinanceiroLancamentoResponse:
    """
    Registra uma despesa operacional de forma manual para uma loja física.
    Aplica controles de BOLA/BFLA se o usuário for um gerente.
    Suporta repetição idempotente segura via header 'Idempotency-Key'.
    """
    # Enforça isolamento de filial física para GERENTE
    exigir_acesso_loja(request.loja_id, current_user)

    corpo_dict = request.model_dump(mode="json")
    cache_response = processar_idempotencia_antes(
        db=db,
        tenant_id=current_user.tenant_id,
        rota="/financeiro/despesas",
        chave=idempotency_key,
        corpo_requisicao=corpo_dict,
    )
    if cache_response is not None:
        return FinanceiroLancamentoResponse.model_validate(cache_response)

    financeiro_repo = RepositorioFinanceiroLancamentoSQLAlchemy(db)
    loja_repo = RepositorioLojaSQLAlchemy(db)

    use_case = RegistrarDespesaLoja(
        financeiro_repo=financeiro_repo,
        loja_repo=loja_repo
    )

    input_data = RegistrarDespesaInput(
        loja_id=request.loja_id,
        valor=request.valor,
        categoria=request.categoria,
        status_pagamento=request.status_pagamento,
        tenant_id=current_user.tenant_id,
        data_pagamento=request.data_pagamento
    )

    try:
        output = use_case.executar(input_data)
        response_data = FinanceiroLancamentoResponse.model_validate(output.lancamento).model_dump(mode="json")
        salvar_idempotencia_depois(
            db=db,
            tenant_id=current_user.tenant_id,
            rota="/financeiro/despesas",
            chave=idempotency_key,
            corpo_requisicao=corpo_dict,
            status_code=status.HTTP_201_CREATED,
            response_body=response_data,
        )
        return FinanceiroLancamentoResponse.model_validate(response_data)
    except LojaNaoEncontradaException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except DomainException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.post("/receitas", response_model=FinanceiroLancamentoResponse, status_code=status.HTTP_201_CREATED)
def registrar_receita(
    request: RegistrarReceitaRequest,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
) -> FinanceiroLancamentoResponse:
    """
    Registra uma receita/suprimento avulso de caixa para uma loja física.
    """
    exigir_acesso_loja(request.loja_id, current_user)

    loja_repo = RepositorioLojaSQLAlchemy(db)
    loja = loja_repo.obter_por_id(request.loja_id, current_user.tenant_id)
    if not loja:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(LojaNaoEncontradaException(str(request.loja_id))),
        )

    financeiro_repo = RepositorioFinanceiroLancamentoSQLAlchemy(db)
    try:
        lancamento = FinanceiroLancamento(
            loja_id=request.loja_id,
            tipo="RECEITA",
            valor=request.valor,
            categoria=request.categoria,
            status_pagamento=request.status_pagamento,
            tenant_id=current_user.tenant_id,
            data_pagamento=request.data_pagamento or (
                datetime.utcnow() if request.status_pagamento == "PAGO" else None
            ),
        )
        salvo = financeiro_repo.salvar(lancamento)
        return FinanceiroLancamentoResponse.model_validate(salvo)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.get("/lancamentos", response_model=list[FinanceiroLancamentoResponse], status_code=status.HTTP_200_OK)
def listar_lancamentos(
    loja_id: UUID | None = None,
    tipo: str | None = None,
    data_inicio: datetime | None = None,
    data_fim: datetime | None = None,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
) -> list[FinanceiroLancamentoResponse]:
    """
    Lista e filtra os lançamentos de fluxo de caixa (receitas/despesas) do inquilino.
    Garante isolamento de filial para gerentes.
    """
    # Enforça isolamento de filial física para GERENTE
    if loja_id:
        exigir_acesso_loja(loja_id, current_user)
    elif current_user.role == "GERENTE":
        loja_id = current_user.loja_atribuida_id

    financeiro_repo = RepositorioFinanceiroLancamentoSQLAlchemy(db)

    use_case = ListarLancamentosFinanceiros(financeiro_repo=financeiro_repo)

    input_data = ListarLancamentosInput(
        tenant_id=current_user.tenant_id,
        loja_id=loja_id,
        tipo=tipo,
        data_inicio=data_inicio,
        data_fim=data_fim
    )

    try:
        output = use_case.executar(input_data)
        return [FinanceiroLancamentoResponse.model_validate(lancamento) for lancamento in output.lancamentos]
    except DomainException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.patch("/lancamentos/{lancamento_id}/pagar", response_model=FinanceiroLancamentoResponse, status_code=status.HTTP_200_OK)
def quitar_lancamento(
    lancamento_id: UUID,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
) -> FinanceiroLancamentoResponse:
    """
    Dá baixa em um lançamento financeiro pendente (PENDENTE -> PAGO),
    respeitando isolamento de tenant e filial (BOLA/BFLA).
    Suporta repetição idempotente segura via header 'Idempotency-Key'.
    """
    corpo_dict = {"lancamento_id": str(lancamento_id), "acao": "quitar"}
    cache_response = processar_idempotencia_antes(
        db=db,
        tenant_id=current_user.tenant_id,
        rota=f"/financeiro/lancamentos/{lancamento_id}/pagar",
        chave=idempotency_key,
        corpo_requisicao=corpo_dict,
    )
    if cache_response is not None:
        return FinanceiroLancamentoResponse.model_validate(cache_response)

    financeiro_repo = RepositorioFinanceiroLancamentoSQLAlchemy(db)
    lancamento = financeiro_repo.obter_por_id(lancamento_id, current_user.tenant_id)
    if not lancamento:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lançamento financeiro não encontrado.")

    exigir_acesso_loja(lancamento.loja_id, current_user)

    use_case = QuitarLancamentoFinanceiro(financeiro_repo=financeiro_repo)
    try:
        output = use_case.executar(QuitarLancamentoInput(
            lancamento_id=lancamento_id,
            tenant_id=current_user.tenant_id,
        ))
    except DomainException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    response_data = FinanceiroLancamentoResponse.model_validate(output.lancamento).model_dump(mode="json")
    salvar_idempotencia_depois(
        db=db,
        tenant_id=current_user.tenant_id,
        rota=f"/financeiro/lancamentos/{lancamento_id}/pagar",
        chave=idempotency_key,
        corpo_requisicao=corpo_dict,
        status_code=status.HTTP_200_OK,
        response_body=response_data,
    )
    return FinanceiroLancamentoResponse.model_validate(response_data)


