from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from src.domain.entities.orcamento import STATUS_ORCAMENTO_VALIDOS
from src.domain.entities.usuario import Usuario
from src.domain.exceptions.business import (
    ClienteNaoEncontradoException,
    DomainException,
    EstoqueInsuficienteException,
    LimiteCreditoExcedidoException,
    LojaNaoEncontradaException,
    ProdutoNaoEncontradoException,
)
from src.infrastructure.database.repositorios_concrete import (
    RepositorioClienteSQLAlchemy,
    RepositorioEstoqueMovimentacaoSQLAlchemy,
    RepositorioEstoqueSaldoSQLAlchemy,
    RepositorioFinanceiroLancamentoSQLAlchemy,
    RepositorioLojaSQLAlchemy,
    RepositorioOrcamentoSQLAlchemy,
    RepositorioProdutoSQLAlchemy,
    RepositorioVendaSQLAlchemy,
)
from src.infrastructure.database.session import get_db
from src.infrastructure.web.authorization import exigir_acesso_loja, verificar_modulo_ativo
from src.infrastructure.web.dependencies import get_current_user
from src.infrastructure.web.idempotency import (
    processar_idempotencia_antes,
    salvar_idempotencia_depois,
)
from src.infrastructure.web.schemas import (
    ConverterOrcamentoRequest,
    ConverterOrcamentoResponse,
    OrcamentoCreateRequest,
    OrcamentoResponse,
    OrcamentoStatusRequest,
    OrcamentoUpdateRequest,
)
from src.use_cases.estoque.registrar_venda import RegistrarVendaPagamentoInput
from src.use_cases.orcamentos import (
    AlterarStatusOrcamento,
    AlterarStatusOrcamentoInput,
    AtualizarOrcamento,
    AtualizarOrcamentoInput,
    ConverterOrcamentoEmVenda,
    ConverterOrcamentoInput,
    CriarOrcamento,
    CriarOrcamentoInput,
    ItemOrcamentoInput,
    ListarOrcamentos,
    ObterOrcamento,
)

router = APIRouter(
    prefix="/orcamentos",
    tags=["Orçamentos & Propostas"],
    dependencies=[Depends(verificar_modulo_ativo("orcamentos"))],
)


@router.post("", response_model=OrcamentoResponse, status_code=status.HTTP_201_CREATED)
def criar_orcamento(
    request: OrcamentoCreateRequest,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
) -> OrcamentoResponse:
    """
    Cria um novo orçamento/proposta comercial sem movimentar estoque ou financeiro.
    """
    exigir_acesso_loja(request.loja_id, current_user)

    use_case = CriarOrcamento(
        orcamento_repo=RepositorioOrcamentoSQLAlchemy(db),
        loja_repo=RepositorioLojaSQLAlchemy(db),
        cliente_repo=RepositorioClienteSQLAlchemy(db),
        produto_repo=RepositorioProdutoSQLAlchemy(db),
    )

    input_data = CriarOrcamentoInput(
        loja_id=request.loja_id,
        usuario_id=current_user.id,
        tenant_id=current_user.tenant_id,
        cliente_id=request.cliente_id,
        cliente_nome=request.cliente_nome,
        cliente_telefone=request.cliente_telefone,
        desconto=request.desconto,
        validade_em=request.validade_em,
        validade_informada="validade_em" in request.model_fields_set,
        condicoes_pagamento=request.condicoes_pagamento,
        observacoes=request.observacoes,
        usuario_role=current_user.role,
        itens=[
            ItemOrcamentoInput(
                produto_id=i.produto_id,
                descricao=i.descricao,
                quantidade=i.quantidade,
                preco_unitario=i.preco_unitario,
            )
            for i in request.itens
        ],
    )

    try:
        output = use_case.executar(input_data)
        return OrcamentoResponse.model_validate(output.orcamento)
    except (LojaNaoEncontradaException, ClienteNaoEncontradoException, ProdutoNaoEncontradoException) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except DomainException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.get("", response_model=list[OrcamentoResponse], status_code=status.HTTP_200_OK)
def listar_orcamentos(
    loja_id: UUID | None = None,
    status_filtro: str | None = None,
    cliente_id: UUID | None = None,
    busca: str | None = None,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
) -> list[OrcamentoResponse]:
    """
    Lista orçamentos do tenant respeitando isolamento de filial para GERENTE.
    """
    if status_filtro is not None and status_filtro not in STATUS_ORCAMENTO_VALIDOS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Status de orçamento inválido: '{status_filtro}'.",
        )

    if loja_id:
        exigir_acesso_loja(loja_id, current_user)
    elif current_user.role == "GERENTE":
        if not current_user.loja_atribuida_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acesso negado: Gerente não possui loja física atribuída.",
            )
        loja_id = current_user.loja_atribuida_id

    use_case = ListarOrcamentos(orcamento_repo=RepositorioOrcamentoSQLAlchemy(db))
    orcamentos = use_case.executar(
        tenant_id=current_user.tenant_id,
        loja_id=loja_id,
        status=status_filtro,
        cliente_id=cliente_id,
        busca=busca,
    )
    return [OrcamentoResponse.model_validate(o) for o in orcamentos]


@router.get("/{orcamento_id}", response_model=OrcamentoResponse, status_code=status.HTTP_200_OK)
def obter_orcamento(
    orcamento_id: UUID,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
) -> OrcamentoResponse:
    """
    Obtém os detalhes de um orçamento específico respeitando BOLA/tenant.
    """
    use_case = ObterOrcamento(orcamento_repo=RepositorioOrcamentoSQLAlchemy(db))
    try:
        output = use_case.executar(orcamento_id=orcamento_id, tenant_id=current_user.tenant_id)
    except DomainException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

    exigir_acesso_loja(output.orcamento.loja_id, current_user)
    return OrcamentoResponse.model_validate(output.orcamento)


@router.put("/{orcamento_id}", response_model=OrcamentoResponse, status_code=status.HTTP_200_OK)
def atualizar_orcamento(
    orcamento_id: UUID,
    request: OrcamentoUpdateRequest,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
) -> OrcamentoResponse:
    """
    Atualiza itens, valores e condições de um orçamento em aberto ou aprovado.
    """
    orcamento_repo = RepositorioOrcamentoSQLAlchemy(db)
    existente = orcamento_repo.obter_por_id(orcamento_id, current_user.tenant_id)
    if not existente:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Orçamento não encontrado.")
    exigir_acesso_loja(existente.loja_id, current_user)

    use_case = AtualizarOrcamento(
        orcamento_repo=orcamento_repo,
        cliente_repo=RepositorioClienteSQLAlchemy(db),
        produto_repo=RepositorioProdutoSQLAlchemy(db),
    )

    input_data = AtualizarOrcamentoInput(
        orcamento_id=orcamento_id,
        tenant_id=current_user.tenant_id,
        cliente_id=request.cliente_id,
        cliente_nome=request.cliente_nome,
        cliente_telefone=request.cliente_telefone,
        desconto=request.desconto,
        validade_em=request.validade_em,
        validade_informada="validade_em" in request.model_fields_set,
        condicoes_pagamento=request.condicoes_pagamento,
        observacoes=request.observacoes,
        usuario_role=current_user.role,
        itens=[
            ItemOrcamentoInput(
                produto_id=i.produto_id,
                descricao=i.descricao,
                quantidade=i.quantidade,
                preco_unitario=i.preco_unitario,
            )
            for i in request.itens
        ],
    )

    try:
        output = use_case.executar(input_data)
        return OrcamentoResponse.model_validate(output.orcamento)
    except (ClienteNaoEncontradoException, ProdutoNaoEncontradoException) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except DomainException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.patch("/{orcamento_id}/status", response_model=OrcamentoResponse, status_code=status.HTTP_200_OK)
def alterar_status_orcamento(
    orcamento_id: UUID,
    request: OrcamentoStatusRequest,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
) -> OrcamentoResponse:
    """
    Aprova, reabre ou cancela um orçamento.
    """
    orcamento_repo = RepositorioOrcamentoSQLAlchemy(db)
    existente = orcamento_repo.obter_por_id(orcamento_id, current_user.tenant_id)
    if not existente:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Orçamento não encontrado.")
    exigir_acesso_loja(existente.loja_id, current_user)

    use_case = AlterarStatusOrcamento(orcamento_repo=orcamento_repo)
    try:
        output = use_case.executar(
            AlterarStatusOrcamentoInput(
                orcamento_id=orcamento_id,
                tenant_id=current_user.tenant_id,
                status=request.status,
            )
        )
        return OrcamentoResponse.model_validate(output.orcamento)
    except DomainException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.post(
    "/{orcamento_id}/converter-venda",
    response_model=ConverterOrcamentoResponse,
    status_code=status.HTTP_201_CREATED,
)
def converter_orcamento_em_venda(
    orcamento_id: UUID,
    request: ConverterOrcamentoRequest,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
) -> ConverterOrcamentoResponse:
    """
    Converte um orçamento em venda real no PDV, baixando estoque e lançando receita no financeiro.
    Suporta Idempotency-Key para evitar duplicidade em retentativas.
    """
    orcamento_repo = RepositorioOrcamentoSQLAlchemy(db)
    existente = orcamento_repo.obter_por_id(orcamento_id, current_user.tenant_id)
    if not existente:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Orçamento não encontrado.")
    exigir_acesso_loja(existente.loja_id, current_user)

    rota_chave = f"/orcamentos/{orcamento_id}/converter-venda"
    corpo_dict = request.model_dump(mode="json")
    cache_response = processar_idempotencia_antes(
        db=db,
        tenant_id=current_user.tenant_id,
        rota=rota_chave,
        chave=idempotency_key,
        corpo_requisicao=corpo_dict,
    )
    if cache_response is not None:
        return ConverterOrcamentoResponse.model_validate(cache_response)

    use_case = ConverterOrcamentoEmVenda(
        orcamento_repo=orcamento_repo,
        venda_repo=RepositorioVendaSQLAlchemy(db),
        financeiro_repo=RepositorioFinanceiroLancamentoSQLAlchemy(db),
        loja_repo=RepositorioLojaSQLAlchemy(db),
        cliente_repo=RepositorioClienteSQLAlchemy(db),
        produto_repo=RepositorioProdutoSQLAlchemy(db),
        saldo_repo=RepositorioEstoqueSaldoSQLAlchemy(db),
        movimentacao_repo=RepositorioEstoqueMovimentacaoSQLAlchemy(db),
    )

    pagamentos_input = (
        [RegistrarVendaPagamentoInput(forma_pagamento=p.forma_pagamento, valor=p.valor) for p in request.pagamentos]
        if request.pagamentos
        else None
    )

    try:
        output = use_case.executar(
            ConverterOrcamentoInput(
                orcamento_id=orcamento_id,
                usuario_id=current_user.id,
                tenant_id=current_user.tenant_id,
                forma_pagamento=request.forma_pagamento,
                pagamentos=pagamentos_input,
                cliente_id=request.cliente_id,
                usuario_role=current_user.role,
            )
        )
        response_data = ConverterOrcamentoResponse.model_validate(output).model_dump(mode="json")
        salvar_idempotencia_depois(
            db=db,
            tenant_id=current_user.tenant_id,
            rota=rota_chave,
            chave=idempotency_key,
            corpo_requisicao=corpo_dict,
            status_code=status.HTTP_201_CREATED,
            response_body=response_data,
        )
        return ConverterOrcamentoResponse.model_validate(response_data)
    except (LojaNaoEncontradaException, ClienteNaoEncontradoException, ProdutoNaoEncontradoException) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except (DomainException, EstoqueInsuficienteException) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except LimiteCreditoExcedidoException as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
