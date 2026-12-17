"""
Casos de uso para gerenciamento da Conta Demonstrativa compartilhada pelo Super-Admin.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.domain.constants.demo_catalogo import (
    CATALOGO_SEGMENTOS_DEMO,
    DEFAULT_DEMO_EMAIL,
    DEFAULT_DEMO_GERENTE_EMAIL,
    DEFAULT_DEMO_SENHA,
    DEMO_RAZAO_SOCIAL,
    listar_segmentos_demo_info,
)
from src.domain.entities.tenant import SEGMENTOS_DEMO_PERMITIDOS
from src.domain.exceptions.business import (
    DomainException,
    EmailEmUsoException,
    TenantNaoEncontradoException,
)
from src.domain.repositories.tenant_repository import TenantRepository
from src.infrastructure.database.models import (
    AuditoriaFisicaItemModel,
    AuditoriaFisicaModel,
    CaixaOperacaoModel,
    CaixaTurnoModel,
    ClienteModel,
    DevolucaoModel,
    EstoqueMovimentacaoModel,
    EstoqueSaldoModel,
    FinanceiroLancamentoModel,
    FornecedorModel,
    IdempotencyKeyModel,
    ItemDevolucaoModel,
    ItemOrcamentoModel,
    ItemVendaModel,
    LojaModel,
    OrcamentoModel,
    PagamentoVendaModel,
    ProdutoModel,
    TenantModel,
    TransferenciaEstoqueModel,
    UsuarioModel,
    VendaModel,
)
from src.use_cases.autenticacao.autenticar_usuario import ServicoCriptografia


@dataclass(frozen=True)
class DemoContaStatusOutput:
    existe: bool
    tenant_id: UUID | None = None
    nome_fantasia: str | None = None
    ativo: bool = False
    email_acesso: str | None = None
    gerente_email: str | None = None
    segmento: str | None = None
    expira_em: datetime | None = None
    dias_restantes: int | None = None
    expirada: bool = False
    total_lojas: int = 0
    total_produtos: int = 0
    total_servicos: int = 0
    total_clientes: int = 0
    total_vendas: int = 0
    total_orcamentos: int = 0
    segmentos_disponiveis: list[dict[str, Any]] = field(default_factory=list)
    senha_definida: str | None = None


@dataclass(frozen=True)
class ResetarContaDemoInput:
    segmento: str = "MODA_VAREJO"
    dias_validade: int = 7
    email_acesso: str | None = None
    senha_acesso: str | None = None


def _construir_status_demo(
    db: Session,
    tenant_repo: TenantRepository,
    senha_definida: str | None = None,
) -> DemoContaStatusOutput:
    segmentos_info = listar_segmentos_demo_info()
    tenant = tenant_repo.obter_demo()
    if not tenant:
        return DemoContaStatusOutput(
            existe=False,
            segmentos_disponiveis=segmentos_info,
        )

    dono = (
        db.query(UsuarioModel)
        .filter(UsuarioModel.tenant_id == tenant.id, UsuarioModel.role == "DONO")
        .order_by(UsuarioModel.email.asc())
        .first()
    )
    gerente = (
        db.query(UsuarioModel)
        .filter(UsuarioModel.tenant_id == tenant.id, UsuarioModel.role == "GERENTE")
        .order_by(UsuarioModel.email.asc())
        .first()
    )

    total_lojas = (
        db.query(func.count(LojaModel.id))
        .filter(LojaModel.tenant_id == tenant.id)
        .scalar()
        or 0
    )
    total_servicos = (
        db.query(func.count(ProdutoModel.id))
        .filter(ProdutoModel.tenant_id == tenant.id, ProdutoModel.sku.like("SRV-%"))
        .scalar()
        or 0
    )
    total_produtos = (
        db.query(func.count(ProdutoModel.id))
        .filter(ProdutoModel.tenant_id == tenant.id, ~ProdutoModel.sku.like("SRV-%"))
        .scalar()
        or 0
    )
    total_clientes = (
        db.query(func.count(ClienteModel.id))
        .filter(ClienteModel.tenant_id == tenant.id)
        .scalar()
        or 0
    )
    total_vendas = (
        db.query(func.count(VendaModel.id))
        .filter(VendaModel.tenant_id == tenant.id, VendaModel.status != "CANCELADA")
        .scalar()
        or 0
    )
    total_orcamentos = (
        db.query(func.count(OrcamentoModel.id))
        .filter(OrcamentoModel.tenant_id == tenant.id)
        .scalar()
        or 0
    )

    return DemoContaStatusOutput(
        existe=True,
        tenant_id=tenant.id,
        nome_fantasia=tenant.nome_fantasia,
        ativo=tenant.ativo,
        email_acesso=dono.email if dono else None,
        gerente_email=gerente.email if gerente else None,
        segmento=tenant.demo_segmento,
        expira_em=tenant.demo_expira_em,
        dias_restantes=tenant.dias_restantes_demo,
        expirada=tenant.is_demo_expirado,
        total_lojas=total_lojas,
        total_produtos=total_produtos,
        total_servicos=total_servicos,
        total_clientes=total_clientes,
        total_vendas=total_vendas,
        total_orcamentos=total_orcamentos,
        segmentos_disponiveis=segmentos_info,
        senha_definida=senha_definida,
    )


class ObterStatusContaDemo:
    """
    Caso de Uso: Consultar o estado atual da Conta Demonstrativa compartilhada.
    """

    def __init__(self, db: Session, tenant_repo: TenantRepository) -> None:
        self.db = db
        self.tenant_repo = tenant_repo

    def executar(self) -> DemoContaStatusOutput:
        self.db.info["ignore_tenant_filter"] = True
        try:
            return _construir_status_demo(self.db, self.tenant_repo)
        finally:
            self.db.info.pop("ignore_tenant_filter", None)


class AtualizarValidadeContaDemo:
    """
    Caso de Uso: Estender ou encerrar o prazo de validade da Conta Demonstrativa sem apagar os dados.
    """

    def __init__(self, db: Session, tenant_repo: TenantRepository) -> None:
        self.db = db
        self.tenant_repo = tenant_repo

    def executar(self, dias_validade: int) -> DemoContaStatusOutput:
        if not isinstance(dias_validade, int) or dias_validade < 0 or dias_validade > 90:
            raise DomainException("O prazo de validade da demonstração deve estar entre 0 e 90 dias.")

        self.db.info["ignore_tenant_filter"] = True
        try:
            tenant_model = (
                self.db.query(TenantModel)
                .filter(TenantModel.is_demo.is_(True))
                .first()
            )
            if not tenant_model:
                raise TenantNaoEncontradoException("Conta Demonstrativa ainda não inicializada.")

            agora = datetime.now(timezone.utc)
            if dias_validade == 0:
                tenant_model.demo_expira_em = agora - timedelta(seconds=1)
            else:
                tenant_model.demo_expira_em = agora + timedelta(days=dias_validade)
                tenant_model.ativo = True

            self.db.flush()
            return _construir_status_demo(self.db, self.tenant_repo)
        finally:
            self.db.info.pop("ignore_tenant_filter", None)


class ResetarContaDemo:
    """
    Caso de Uso: Criar ou resetar completamente a Conta Demonstrativa compartilhada
    com catálogo completo do segmento escolhido (incluindo Prestação de Serviços).
    """

    def __init__(
        self,
        db: Session,
        tenant_repo: TenantRepository,
        servico_cripto: ServicoCriptografia,
    ) -> None:
        self.db = db
        self.tenant_repo = tenant_repo
        self.servico_cripto = servico_cripto

    def executar(self, input_data: ResetarContaDemoInput) -> DemoContaStatusOutput:
        segmento = (input_data.segmento or "MODA_VAREJO").strip().upper()
        if segmento not in SEGMENTOS_DEMO_PERMITIDOS:
            raise DomainException(
                f"Segmento '{input_data.segmento}' inválido. "
                f"Permitidos: {', '.join(sorted(SEGMENTOS_DEMO_PERMITIDOS))}."
            )

        if not isinstance(input_data.dias_validade, int) or input_data.dias_validade < 1 or input_data.dias_validade > 90:
            raise DomainException("O prazo de validade inicial deve estar entre 1 e 90 dias.")

        template = CATALOGO_SEGMENTOS_DEMO[segmento]

        self.db.info["ignore_tenant_filter"] = True
        try:
            tenant_model = (
                self.db.query(TenantModel)
                .filter(TenantModel.is_demo.is_(True))
                .first()
            )
            demo_tenant_id = tenant_model.id if tenant_model else None

            dono_atual = (
                self.db.query(UsuarioModel)
                .filter(UsuarioModel.tenant_id == demo_tenant_id, UsuarioModel.role == "DONO")
                .first()
                if demo_tenant_id
                else None
            )

            email_dono = (
                input_data.email_acesso.strip().lower()
                if input_data.email_acesso and input_data.email_acesso.strip()
                else (dono_atual.email if dono_atual else DEFAULT_DEMO_EMAIL)
            )
            self._validar_email_disponivel(email_dono, demo_tenant_id)

            email_gerente = self._resolver_email_gerente(email_dono, demo_tenant_id)

            senha_definida: str | None = None
            if input_data.senha_acesso and input_data.senha_acesso.strip():
                senha_plana = input_data.senha_acesso.strip()
                if len(senha_plana) < 6:
                    raise DomainException("A senha da conta demonstrativa deve ter no mínimo 6 caracteres.")
                senha_hash_dono = self.servico_cripto.gerar_hash(senha_plana)
                senha_definida = senha_plana
            elif dono_atual is not None:
                senha_hash_dono = dono_atual.senha_hash
            else:
                senha_hash_dono = self.servico_cripto.gerar_hash(DEFAULT_DEMO_SENHA)
                senha_definida = DEFAULT_DEMO_SENHA

            agora = datetime.now(timezone.utc)
            expira_em = agora + timedelta(days=input_data.dias_validade)

            if tenant_model is None:
                tenant_model = TenantModel(
                    id=uuid4(),
                    nome_fantasia=template["nome_fantasia"],
                    razao_social=DEMO_RAZAO_SOCIAL,
                    cnpj=None,
                    ativo=True,
                    plano="PRO",
                    limite_lojas=5,
                    limite_usuarios=10,
                    modulos_customizados={},
                    is_demo=True,
                    demo_segmento=segmento,
                    demo_expira_em=expira_em,
                )
                self.db.add(tenant_model)
                self.db.flush()
            else:
                assert tenant_model.is_demo is True
                tenant_model.nome_fantasia = template["nome_fantasia"]
                tenant_model.razao_social = DEMO_RAZAO_SOCIAL
                tenant_model.cnpj = None
                tenant_model.ativo = True
                tenant_model.plano = "PRO"
                tenant_model.limite_lojas = 5
                tenant_model.limite_usuarios = 10
                tenant_model.modulos_customizados = {}
                tenant_model.is_demo = True
                tenant_model.demo_segmento = segmento
                tenant_model.demo_expira_em = expira_em
                self.db.flush()

                self._limpar_dados_demo(tenant_model.id, preservar_dono_id=dono_atual.id if dono_atual else None)

            self._popular_ambiente_demo(
                tenant_id=tenant_model.id,
                template=template,
                email_dono=email_dono,
                senha_hash_dono=senha_hash_dono,
                dono_atual=dono_atual,
                email_gerente=email_gerente,
                agora=agora,
            )

            self.db.flush()
            return _construir_status_demo(self.db, self.tenant_repo, senha_definida=senha_definida)
        finally:
            self.db.info.pop("ignore_tenant_filter", None)

    def _validar_email_disponivel(self, email: str, demo_tenant_id: UUID | None) -> None:
        conflito = self.db.query(UsuarioModel).filter(UsuarioModel.email == email).first()
        if conflito and conflito.tenant_id != demo_tenant_id:
            raise EmailEmUsoException(email)

    def _resolver_email_gerente(self, email_dono: str, demo_tenant_id: UUID | None) -> str:
        candidato = DEFAULT_DEMO_GERENTE_EMAIL
        if candidato == email_dono:
            candidato = f"filial.{email_dono}"
        conflito = self.db.query(UsuarioModel).filter(UsuarioModel.email == candidato).first()
        if conflito and conflito.tenant_id != demo_tenant_id:
            candidato = f"gerente.{uuid4().hex[:6]}@estroque.com.br"
        return candidato

    def _limpar_dados_demo(self, tenant_id: UUID, preservar_dono_id: UUID | None) -> None:
        """
        Remove exclusivamente os registros pertencentes ao Tenant Demo em ordem segura de FKs.
        """
        self.db.query(IdempotencyKeyModel).filter(IdempotencyKeyModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.query(ItemOrcamentoModel).filter(ItemOrcamentoModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.query(OrcamentoModel).filter(OrcamentoModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.query(ItemDevolucaoModel).filter(ItemDevolucaoModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.query(DevolucaoModel).filter(DevolucaoModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.query(FinanceiroLancamentoModel).filter(FinanceiroLancamentoModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.query(PagamentoVendaModel).filter(PagamentoVendaModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.query(ItemVendaModel).filter(ItemVendaModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.query(VendaModel).filter(VendaModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.query(CaixaOperacaoModel).filter(CaixaOperacaoModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.query(CaixaTurnoModel).filter(CaixaTurnoModel.tenant_id == tenant_id).delete(synchronize_session=False)

        auditoria_ids = [
            row[0]
            for row in self.db.query(AuditoriaFisicaModel.id)
            .filter(AuditoriaFisicaModel.tenant_id == tenant_id)
            .all()
        ]
        if auditoria_ids:
            self.db.query(AuditoriaFisicaItemModel).filter(
                AuditoriaFisicaItemModel.auditoria_id.in_(auditoria_ids)
            ).delete(synchronize_session=False)
        self.db.query(AuditoriaFisicaModel).filter(AuditoriaFisicaModel.tenant_id == tenant_id).delete(synchronize_session=False)

        self.db.query(TransferenciaEstoqueModel).filter(TransferenciaEstoqueModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.query(EstoqueMovimentacaoModel).filter(EstoqueMovimentacaoModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.query(EstoqueSaldoModel).filter(EstoqueSaldoModel.tenant_id == tenant_id).delete(synchronize_session=False)

        # Variações antes dos produtos pais devido a produto_pai_id
        self.db.query(ProdutoModel).filter(
            ProdutoModel.tenant_id == tenant_id,
            ProdutoModel.produto_pai_id.isnot(None),
        ).delete(synchronize_session=False)
        self.db.query(ProdutoModel).filter(ProdutoModel.tenant_id == tenant_id).delete(synchronize_session=False)

        self.db.query(FornecedorModel).filter(FornecedorModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.query(ClienteModel).filter(ClienteModel.tenant_id == tenant_id).delete(synchronize_session=False)

        usuarios_del = self.db.query(UsuarioModel).filter(UsuarioModel.tenant_id == tenant_id)
        if preservar_dono_id is not None:
            usuarios_del = usuarios_del.filter(UsuarioModel.id != preservar_dono_id)
        usuarios_del.delete(synchronize_session=False)

        self.db.query(LojaModel).filter(LojaModel.tenant_id == tenant_id).delete(synchronize_session=False)
        self.db.flush()

    def _popular_ambiente_demo(
        self,
        tenant_id: UUID,
        template: dict[str, Any],
        email_dono: str,
        senha_hash_dono: str,
        dono_atual: UsuarioModel | None,
        email_gerente: str,
        agora: datetime,
    ) -> None:
        # 1. Lojas (Matriz + Filial)
        lojas: list[LojaModel] = []
        for l_data in template["lojas"]:
            loja = LojaModel(
                id=uuid4(),
                tenant_id=tenant_id,
                nome=l_data["nome"],
                cnpj=None,
                endereco=l_data["endereco"],
                ativo=True,
            )
            self.db.add(loja)
            lojas.append(loja)
        self.db.flush()
        matriz, filial = lojas[0], lojas[1]

        # 2. Usuários (DONO global + GERENTE na Filial)
        if dono_atual is not None:
            dono_atual.nome = "Visitante Demonstração"
            dono_atual.email = email_dono
            dono_atual.senha_hash = senha_hash_dono
            dono_atual.role = "DONO"
            dono_atual.loja_atribuida_id = None
            dono = dono_atual
        else:
            dono = UsuarioModel(
                id=uuid4(),
                tenant_id=tenant_id,
                nome="Visitante Demonstração",
                email=email_dono,
                senha_hash=senha_hash_dono,
                role="DONO",
                loja_atribuida_id=None,
            )
            self.db.add(dono)

        gerente = UsuarioModel(
            id=uuid4(),
            tenant_id=tenant_id,
            nome="Gerente Filial Demo",
            email=email_gerente,
            senha_hash=senha_hash_dono,
            role="GERENTE",
            loja_atribuida_id=filial.id,
        )
        self.db.add(gerente)
        self.db.flush()

        # 3. Fornecedores
        fornecedores: list[FornecedorModel] = []
        for f_data in template["fornecedores"]:
            forn = FornecedorModel(
                id=uuid4(),
                tenant_id=tenant_id,
                nome_fantasia=f_data["nome_fantasia"],
                razao_social=f_data["razao_social"],
                cnpj=f_data["cnpj"],
                ativo=True,
            )
            self.db.add(forn)
            fornecedores.append(forn)
        self.db.flush()

        # 4. Clientes
        clientes: list[ClienteModel] = []
        for c_data in template["clientes"]:
            cli = ClienteModel(
                id=uuid4(),
                tenant_id=tenant_id,
                nome=c_data["nome"],
                email=c_data["email"],
                documento=c_data["documento"],
                ativo=True,
                limite_credito=c_data["limite_credito"],
                saldo_devedor_crediario=0.0,
                credito_loja=c_data.get("credito_loja", 0.0),
            )
            self.db.add(cli)
            clientes.append(cli)
        self.db.flush()

        # 5. Produtos simples, Produtos com Grade e Serviços + Saldos iniciais
        produtos_simples, variacoes, servicos, saldos_map = self._criar_catalogo_e_estoque(
            tenant_id=tenant_id,
            template=template,
            fornecedores=fornecedores,
            matriz=matriz,
            filial=filial,
            agora=agora,
        )

        # 6. Vendas realistas (produtos, variações, serviços, split e crediário)
        vendas_criadas = self._criar_vendas_demo(
            tenant_id=tenant_id,
            matriz=matriz,
            filial=filial,
            dono=dono,
            gerente=gerente,
            clientes=clientes,
            produtos_simples=produtos_simples,
            variacoes=variacoes,
            servicos=servicos,
            saldos_map=saldos_map,
            agora=agora,
        )

        # 7. Despesas operacionais para DRE e Fluxo de Caixa
        for desp in template["despesas_exemplo"]:
            data_lanc = agora - timedelta(days=desp["dias_atras"])
            lanc = FinanceiroLancamentoModel(
                id=uuid4(),
                tenant_id=tenant_id,
                loja_id=matriz.id,
                tipo="DESPESA",
                valor=desp["valor"],
                categoria=desp["categoria"],
                status_pagamento=desp["status_pagamento"],
                data_lancamento=data_lanc,
                data_pagamento=data_lanc if desp["status_pagamento"] == "PAGO" else None,
            )
            self.db.add(lanc)

        # 8. Orçamentos (ABERTO, APROVADO e CONVERTIDO — incluindo serviços)
        self._criar_orcamentos_demo(
            tenant_id=tenant_id,
            matriz=matriz,
            filial=filial,
            dono=dono,
            clientes=clientes,
            produtos_simples=produtos_simples,
            variacoes=variacoes,
            servicos=servicos,
            venda_convertida=vendas_criadas[-1],
            agora=agora,
        )

        # 9. Transferências interlojas (1 recebida + 1 despachada em trânsito)
        prod_transf = produtos_simples[0]
        self.db.add(
            TransferenciaEstoqueModel(
                id=uuid4(),
                tenant_id=tenant_id,
                loja_origem_id=matriz.id,
                loja_destino_id=filial.id,
                produto_id=prod_transf.id,
                quantidade=4,
                status="RECEBIDO",
                solicitado_por_id=gerente.id,
                aprovado_por_id=dono.id,
                justificativa="Reposição programada da Filial",
                criado_em=agora - timedelta(days=3),
            )
        )
        self.db.add(
            TransferenciaEstoqueModel(
                id=uuid4(),
                tenant_id=tenant_id,
                loja_origem_id=matriz.id,
                loja_destino_id=filial.id,
                produto_id=produtos_simples[1].id,
                quantidade=3,
                status="DESPACHADO",
                solicitado_por_id=gerente.id,
                aprovado_por_id=dono.id,
                justificativa="Reforço de vitrine para fim de semana",
                criado_em=agora - timedelta(hours=5),
            )
        )

        # 10. Turnos de Caixa (1 fechado ontem na Filial + 1 aberto hoje na Matriz)
        self._criar_turnos_caixa_demo(
            tenant_id=tenant_id,
            matriz=matriz,
            filial=filial,
            dono=dono,
            gerente=gerente,
            agora=agora,
        )

        self.db.flush()

    def _criar_catalogo_e_estoque(
        self,
        tenant_id: UUID,
        template: dict[str, Any],
        fornecedores: list[FornecedorModel],
        matriz: LojaModel,
        filial: LojaModel,
        agora: datetime,
    ) -> tuple[list[ProdutoModel], list[ProdutoModel], list[ProdutoModel], dict[tuple[UUID, UUID], EstoqueSaldoModel]]:
        saldos_map: dict[tuple[UUID, UUID], EstoqueSaldoModel] = {}

        def _adicionar_estoque(loja: LojaModel, produto: ProdutoModel, qtd: int, motivo: str) -> None:
            saldo = EstoqueSaldoModel(
                id=uuid4(),
                tenant_id=tenant_id,
                loja_id=loja.id,
                produto_id=produto.id,
                quantidade=qtd,
            )
            self.db.add(saldo)
            saldos_map[(loja.id, produto.id)] = saldo
            if qtd > 0:
                self.db.add(
                    EstoqueMovimentacaoModel(
                        id=uuid4(),
                        tenant_id=tenant_id,
                        loja_id=loja.id,
                        produto_id=produto.id,
                        tipo="ENTRADA",
                        quantidade=qtd,
                        motivo=motivo,
                        data_movimentacao=agora - timedelta(days=9),
                    )
                )

        # Produtos simples
        produtos_simples: list[ProdutoModel] = []
        for p_data in template["produtos_simples"]:
            forn = fornecedores[p_data["fornecedor_idx"] % len(fornecedores)]
            prod = ProdutoModel(
                id=uuid4(),
                tenant_id=tenant_id,
                nome=p_data["nome"],
                sku=p_data["sku"],
                preco_custo=p_data["preco_custo"],
                preco_venda=p_data["preco_venda"],
                markup=p_data["markup"],
                codigo_barras=p_data["codigo_barras"],
                fornecedor_id=forn.id,
                ativo=True,
            )
            self.db.add(prod)
            produtos_simples.append(prod)

        self.db.flush()

        for idx, prod in enumerate(produtos_simples):
            if idx == 4:
                qtd_matriz, qtd_filial = 4, 8  # Estoque crítico (< 10)
            elif idx == 5:
                qtd_matriz, qtd_filial = 0, 6  # Ruptura na Matriz
            else:
                qtd_matriz, qtd_filial = 26 + idx * 4, 14 + idx * 2

            _adicionar_estoque(matriz, prod, qtd_matriz, "Carga inicial de demonstração")
            _adicionar_estoque(filial, prod, qtd_filial, "Carga inicial de demonstração")

        # Produtos com Grade
        variacoes: list[ProdutoModel] = []
        for g_data in template["produtos_grade"]:
            forn = fornecedores[g_data["fornecedor_idx"] % len(fornecedores)]
            custo_pai = g_data["preco_custo"]
            venda_pai = g_data["preco_venda"]
            markup_pai = round(((venda_pai / custo_pai) - 1.0) * 100.0, 2) if custo_pai > 0 else 100.0

            pai = ProdutoModel(
                id=uuid4(),
                tenant_id=tenant_id,
                nome=g_data["nome"],
                sku=g_data["sku_base"],
                preco_custo=custo_pai,
                preco_venda=venda_pai,
                markup=markup_pai,
                codigo_barras=None,
                fornecedor_id=forn.id,
                produto_pai_id=None,
                variacoes=None,
                ativo=True,
            )
            self.db.add(pai)
            self.db.flush()

            filhos_grade: list[ProdutoModel] = []
            for v_data in g_data["variacoes"]:
                custo_v = v_data.get("preco_custo", custo_pai)
                venda_v = v_data.get("preco_venda", venda_pai)
                markup_v = round(((venda_v / custo_v) - 1.0) * 100.0, 2) if custo_v > 0 else 100.0
                desc_attrs = " / ".join(v_data["atributos"].values())
                filho = ProdutoModel(
                    id=uuid4(),
                    tenant_id=tenant_id,
                    nome=f"{g_data['nome']} - {desc_attrs}",
                    sku=f"{g_data['sku_base']}-{v_data['sku_sufixo']}",
                    preco_custo=custo_v,
                    preco_venda=venda_v,
                    markup=markup_v,
                    codigo_barras=f"{g_data['codigo_barras_base']}{v_data['ean_sufixo']}",
                    fornecedor_id=forn.id,
                    produto_pai_id=pai.id,
                    variacoes=v_data["atributos"],
                    ativo=True,
                )
                self.db.add(filho)
                filhos_grade.append(filho)
                variacoes.append(filho)

            self.db.flush()

            for v_idx, filho in enumerate(filhos_grade):
                _adicionar_estoque(matriz, filho, 16 + v_idx * 3, "Carga inicial de grade (Demo)")
                _adicionar_estoque(filial, filho, 10 + v_idx * 2, "Carga inicial de grade (Demo)")

        # Serviços (Prestação de Serviços)
        servicos: list[ProdutoModel] = []
        for s_data in template["servicos"]:
            srv = ProdutoModel(
                id=uuid4(),
                tenant_id=tenant_id,
                nome=s_data["nome"],
                sku=s_data["sku"],
                preco_custo=s_data["preco_custo"],
                preco_venda=s_data["preco_venda"],
                markup=s_data["markup"],
                codigo_barras=None,
                ativo=True,
            )
            self.db.add(srv)
            servicos.append(srv)

        self.db.flush()

        for srv in servicos:
            # Saldo operacional amplo para serviços poderem ser vendidos/convertidos sem bloqueio no PDV
            _adicionar_estoque(matriz, srv, 999, "Disponibilidade inicial de serviço")
            _adicionar_estoque(filial, srv, 999, "Disponibilidade inicial de serviço")

        self.db.flush()
        return produtos_simples, variacoes, servicos, saldos_map

    def _criar_vendas_demo(
        self,
        tenant_id: UUID,
        matriz: LojaModel,
        filial: LojaModel,
        dono: UsuarioModel,
        gerente: UsuarioModel,
        clientes: list[ClienteModel],
        produtos_simples: list[ProdutoModel],
        variacoes: list[ProdutoModel],
        servicos: list[ProdutoModel],
        saldos_map: dict[tuple[UUID, UUID], EstoqueSaldoModel],
        agora: datetime,
    ) -> list[VendaModel]:
        def _registrar(
            loja: LojaModel,
            operador: UsuarioModel,
            cliente: ClienteModel | None,
            itens_spec: list[tuple[ProdutoModel, int]],
            pagamentos_spec: list[tuple[str, float]] | None,
            forma_unica: str,
            desconto: float,
            dias_atras: int,
        ) -> VendaModel:
            data_venda = agora - timedelta(days=dias_atras, hours=2)
            bruto = round(sum(prod.preco_venda * qtd for prod, qtd in itens_spec), 2)
            liquido = round(bruto - desconto, 2)

            pags = pagamentos_spec if pagamentos_spec is not None else [(forma_unica, liquido)]
            tem_crediario = any(fp == "CREDIARIO" for fp, _ in pags)
            forma_principal = pags[0][0] if len({fp for fp, _ in pags}) == 1 else "MULTIPLO"

            venda = VendaModel(
                id=uuid4(),
                tenant_id=tenant_id,
                loja_id=loja.id,
                cliente_id=cliente.id if cliente else None,
                usuario_id=operador.id,
                status="PENDENTE" if tem_crediario else "PAGO",
                forma_pagamento=forma_principal,
                valor_total=liquido,
                desconto=desconto,
                data_venda=data_venda,
            )
            self.db.add(venda)
            self.db.flush()

            for prod, qtd in itens_spec:
                self.db.add(
                    ItemVendaModel(
                        id=uuid4(),
                        tenant_id=tenant_id,
                        venda_id=venda.id,
                        produto_id=prod.id,
                        quantidade=qtd,
                        preco_unitario=prod.preco_venda,
                    )
                )
                saldo = saldos_map.get((loja.id, prod.id))
                if saldo is not None and saldo.quantidade >= qtd:
                    saldo.quantidade -= qtd
                self.db.add(
                    EstoqueMovimentacaoModel(
                        id=uuid4(),
                        tenant_id=tenant_id,
                        loja_id=loja.id,
                        produto_id=prod.id,
                        tipo="SAIDA",
                        quantidade=qtd,
                        motivo="Venda PDV (Demonstração)",
                        data_movimentacao=data_venda,
                    )
                )

            for fp, val in pags:
                self.db.add(
                    PagamentoVendaModel(
                        id=uuid4(),
                        tenant_id=tenant_id,
                        venda_id=venda.id,
                        forma_pagamento=fp,
                        valor=val,
                    )
                )
                if fp != "CREDITO_LOJA" and val > 0:
                    status_pag = "PENDENTE" if fp == "CREDIARIO" else "PAGO"
                    self.db.add(
                        FinanceiroLancamentoModel(
                            id=uuid4(),
                            tenant_id=tenant_id,
                            loja_id=loja.id,
                            cliente_id=cliente.id if cliente else None,
                            venda_id=venda.id,
                            tipo="RECEITA",
                            valor=val,
                            categoria="Venda de Produtos e Serviços",
                            status_pagamento=status_pag,
                            data_lancamento=data_venda,
                            data_pagamento=None if status_pag == "PENDENTE" else data_venda,
                        )
                    )
                if fp == "CREDIARIO" and cliente is not None:
                    cliente.saldo_devedor_crediario = round(cliente.saldo_devedor_crediario + val, 2)

            return venda

        v1 = _registrar(matriz, dono, clientes[0], [(produtos_simples[0], 2), (servicos[0], 1)], None, "PIX", 0.0, 6)
        v2 = _registrar(matriz, dono, clientes[1], [(variacoes[0], 2), (variacoes[1], 1)], None, "CARTAO_CREDITO", 10.0, 5)
        v3 = _registrar(filial, gerente, clientes[2], [(produtos_simples[1], 1), (produtos_simples[2], 2)], None, "CARTAO_DEBITO", 0.0, 4)
        # Venda exclusiva de prestação de serviço
        v4 = _registrar(matriz, dono, clientes[3], [(servicos[1], 1), (servicos[-1], 1)], None, "PIX", 0.0, 3)
        # Venda com split payment (PIX + Cartão)
        split_bruto = round(produtos_simples[3].preco_venda + variacoes[2].preco_venda, 2)
        parte_pix = round(split_bruto / 2, 2)
        parte_cartao = round(split_bruto - parte_pix, 2)
        v5 = _registrar(
            matriz,
            dono,
            clientes[0],
            [(produtos_simples[3], 1), (variacoes[2], 1)],
            [("PIX", parte_pix), ("CARTAO_CREDITO", parte_cartao)],
            "MULTIPLO",
            0.0,
            2,
        )
        # Venda no Crediário para demonstrar contas a receber / abate de fiado
        v6 = _registrar(matriz, dono, clientes[1], [(produtos_simples[0], 1), (servicos[0], 1)], None, "CREDIARIO", 0.0, 1)
        # Venda recente (hoje) convertida a partir do orçamento #3
        v7 = _registrar(filial, gerente, clientes[4], [(produtos_simples[2], 1), (servicos[0], 1)], None, "DINHEIRO", 0.0, 0)

        self.db.flush()
        return [v1, v2, v3, v4, v5, v6, v7]

    def _criar_orcamentos_demo(
        self,
        tenant_id: UUID,
        matriz: LojaModel,
        filial: LojaModel,
        dono: UsuarioModel,
        clientes: list[ClienteModel],
        produtos_simples: list[ProdutoModel],
        variacoes: list[ProdutoModel],
        servicos: list[ProdutoModel],
        venda_convertida: VendaModel,
        agora: datetime,
    ) -> None:
        # Orçamento #1: ABERTO (Produto + Serviço)
        itens_1 = [
            (produtos_simples[0], 1),
            (variacoes[0], 1),
            (servicos[0], 1),
        ]
        bruto_1 = round(sum(p.preco_venda * q for p, q in itens_1), 2)
        desc_1 = 15.0
        orc_1 = OrcamentoModel(
            id=uuid4(),
            tenant_id=tenant_id,
            loja_id=matriz.id,
            usuario_id=dono.id,
            cliente_id=clientes[0].id,
            numero=1,
            cliente_nome=clientes[0].nome,
            cliente_telefone="(11) 98888-1001",
            status="ABERTO",
            valor_bruto=bruto_1,
            desconto=desc_1,
            valor_total=round(bruto_1 - desc_1, 2),
            validade_em=agora + timedelta(days=7),
            condicoes_pagamento="À vista no PIX ou até 3x sem juros no cartão.",
            observacoes="Proposta comercial combinando produtos do catálogo e prestação de serviço.",
            criado_em=agora - timedelta(days=2),
        )
        self.db.add(orc_1)
        self.db.flush()
        for p, q in itens_1:
            self.db.add(
                ItemOrcamentoModel(
                    id=uuid4(),
                    tenant_id=tenant_id,
                    orcamento_id=orc_1.id,
                    produto_id=p.id,
                    descricao=p.nome,
                    quantidade=q,
                    preco_unitario=p.preco_venda,
                    subtotal=round(p.preco_venda * q, 2),
                )
            )

        # Orçamento #2: APROVADO (Foco em Prestação de Serviço + Item complementar)
        itens_2 = [
            (servicos[1], 1),
            (produtos_simples[2], 1),
        ]
        bruto_2 = round(sum(p.preco_venda * q for p, q in itens_2), 2)
        orc_2 = OrcamentoModel(
            id=uuid4(),
            tenant_id=tenant_id,
            loja_id=matriz.id,
            usuario_id=dono.id,
            cliente_id=clientes[2].id,
            numero=2,
            cliente_nome=clientes[2].nome,
            cliente_telefone="(11) 97777-2002",
            status="APROVADO",
            valor_bruto=bruto_2,
            desconto=0.0,
            valor_total=bruto_2,
            validade_em=agora + timedelta(days=10),
            condicoes_pagamento="50% na aprovação e 50% na entrega do serviço.",
            observacoes="Orçamento aprovado pelo cliente — pronto para converter em venda no PDV.",
            criado_em=agora - timedelta(days=1),
        )
        self.db.add(orc_2)
        self.db.flush()
        for p, q in itens_2:
            self.db.add(
                ItemOrcamentoModel(
                    id=uuid4(),
                    tenant_id=tenant_id,
                    orcamento_id=orc_2.id,
                    produto_id=p.id,
                    descricao=p.nome,
                    quantidade=q,
                    preco_unitario=p.preco_venda,
                    subtotal=round(p.preco_venda * q, 2),
                )
            )

        # Orçamento #3: CONVERTIDO (vinculado à venda v7)
        itens_3 = [
            (produtos_simples[2], 1),
            (servicos[0], 1),
        ]
        bruto_3 = round(sum(p.preco_venda * q for p, q in itens_3), 2)
        orc_3 = OrcamentoModel(
            id=uuid4(),
            tenant_id=tenant_id,
            loja_id=filial.id,
            usuario_id=dono.id,
            cliente_id=clientes[4].id,
            numero=3,
            cliente_nome=clientes[4].nome,
            cliente_telefone="(11) 96666-3003",
            status="CONVERTIDO",
            valor_bruto=bruto_3,
            desconto=0.0,
            valor_total=bruto_3,
            validade_em=agora + timedelta(days=5),
            condicoes_pagamento="Pagamento em dinheiro na retirada.",
            observacoes="Convertido automaticamente em venda.",
            venda_id=venda_convertida.id,
            criado_em=agora - timedelta(days=3),
        )
        self.db.add(orc_3)
        self.db.flush()
        for p, q in itens_3:
            self.db.add(
                ItemOrcamentoModel(
                    id=uuid4(),
                    tenant_id=tenant_id,
                    orcamento_id=orc_3.id,
                    produto_id=p.id,
                    descricao=p.nome,
                    quantidade=q,
                    preco_unitario=p.preco_venda,
                    subtotal=round(p.preco_venda * q, 2),
                )
            )

    def _criar_turnos_caixa_demo(
        self,
        tenant_id: UUID,
        matriz: LojaModel,
        filial: LojaModel,
        dono: UsuarioModel,
        gerente: UsuarioModel,
        agora: datetime,
    ) -> None:
        # Turno fechado de ontem na Filial (garante compatibilidade com índice único em SQLite e PostgreSQL)
        abertura_ontem = agora - timedelta(days=1, hours=10)
        fechamento_ontem = agora - timedelta(days=1, hours=2)
        turno_fechado = CaixaTurnoModel(
            id=uuid4(),
            tenant_id=tenant_id,
            loja_id=filial.id,
            usuario_id=gerente.id,
            operador_nome=gerente.nome,
            aberto=False,
            fundo_inicial=150.0,
            data_abertura=abertura_ontem,
            data_fechamento=fechamento_ontem,
            total_vendas_dinheiro=120.0,
            total_suprimentos=50.0,
            total_sangrias=40.0,
            saldo_esperado=280.0,
            saldo_informado=280.0,
            diferenca=0.0,
            observacao="Fechamento conferido sem divergências (Demo)",
        )
        self.db.add(turno_fechado)
        self.db.flush()

        self.db.add_all([
            CaixaOperacaoModel(
                id=uuid4(),
                tenant_id=tenant_id,
                turno_id=turno_fechado.id,
                loja_id=filial.id,
                usuario_id=gerente.id,
                tipo="ABERTURA",
                valor=150.0,
                motivo="Fundo de troco inicial",
                data_hora=abertura_ontem,
                operador_nome=gerente.nome,
            ),
            CaixaOperacaoModel(
                id=uuid4(),
                tenant_id=tenant_id,
                turno_id=turno_fechado.id,
                loja_id=filial.id,
                usuario_id=gerente.id,
                tipo="SUPRIMENTO",
                valor=50.0,
                motivo="Reforço de cédulas pequenas",
                data_hora=abertura_ontem + timedelta(hours=2),
                operador_nome=gerente.nome,
            ),
            CaixaOperacaoModel(
                id=uuid4(),
                tenant_id=tenant_id,
                turno_id=turno_fechado.id,
                loja_id=filial.id,
                usuario_id=gerente.id,
                tipo="SANGRIA",
                valor=40.0,
                motivo="Pagamento de motoboy / despesas rápidas",
                data_hora=abertura_ontem + timedelta(hours=5),
                operador_nome=gerente.nome,
            ),
            CaixaOperacaoModel(
                id=uuid4(),
                tenant_id=tenant_id,
                turno_id=turno_fechado.id,
                loja_id=filial.id,
                usuario_id=gerente.id,
                tipo="FECHAMENTO",
                valor=280.0,
                motivo="Conferência final de turno",
                data_hora=fechamento_ontem,
                operador_nome=gerente.nome,
            ),
        ])

        # Turno aberto hoje na Matriz (para o prospect testar o PDV imediatamente)
        abertura_hoje = agora - timedelta(hours=2)
        turno_aberto = CaixaTurnoModel(
            id=uuid4(),
            tenant_id=tenant_id,
            loja_id=matriz.id,
            usuario_id=dono.id,
            operador_nome=dono.nome,
            aberto=True,
            fundo_inicial=200.0,
            data_abertura=abertura_hoje,
            total_vendas_dinheiro=0.0,
            total_suprimentos=0.0,
            total_sangrias=0.0,
            saldo_esperado=200.0,
        )
        self.db.add(turno_aberto)
        self.db.flush()

        self.db.add(
            CaixaOperacaoModel(
                id=uuid4(),
                tenant_id=tenant_id,
                turno_id=turno_aberto.id,
                loja_id=matriz.id,
                usuario_id=dono.id,
                tipo="ABERTURA",
                valor=200.0,
                motivo="Abertura automática para demonstração no PDV",
                data_hora=abertura_hoje,
                operador_nome=dono.nome,
            )
        )
