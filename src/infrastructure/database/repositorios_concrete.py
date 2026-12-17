from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload, selectinload

from src.domain.entities.auditoria_fisica import AuditoriaFisica, AuditoriaFisicaItem
from src.domain.entities.cliente import Cliente
from src.domain.entities.devolucao import Devolucao, ItemDevolucao
from src.domain.entities.estoque_movimentacao import EstoqueMovimentacao
from src.domain.entities.estoque_saldo import EstoqueSaldo
from src.domain.entities.financeiro_lancamento import FinanceiroLancamento
from src.domain.entities.fornecedor import Fornecedor
from src.domain.entities.item_venda import ItemVenda
from src.domain.entities.loja import Loja
from src.domain.entities.orcamento import ItemOrcamento, Orcamento
from src.domain.entities.pagamento_venda import PagamentoVenda
from src.domain.entities.produto import Produto
from src.domain.entities.tenant import Tenant
from src.domain.entities.transferencia_estoque import TransferenciaEstoque
from src.domain.entities.usuario import Usuario
from src.domain.entities.venda import Venda
from src.domain.repositories.auditoria_fisica_repository import (
    AuditoriaFisicaRepository,
)
from src.domain.repositories.cliente_repository import ClienteRepository
from src.domain.repositories.devolucao_repository import DevolucaoRepository
from src.domain.repositories.estoque_movimentacao_repository import (
    EstoqueMovimentacaoRepository,
)
from src.domain.repositories.estoque_saldo_repository import EstoqueSaldoRepository
from src.domain.repositories.financeiro_lancamento_repository import (
    FinanceiroLancamentoRepository,
)
from src.domain.repositories.fornecedor_repository import FornecedorRepository
from src.domain.repositories.loja_repository import LojaRepository
from src.domain.repositories.orcamento_repository import OrcamentoRepository
from src.domain.repositories.produto_repository import ProdutoRepository
from src.domain.repositories.tenant_repository import TenantRepository
from src.domain.repositories.transferencia_estoque_repository import (
    TransferenciaEstoqueRepository,
)
from src.domain.repositories.usuario_repository import UsuarioRepository
from src.domain.repositories.venda_repository import VendaRepository
from src.infrastructure.database.models import (
    AuditoriaFisicaItemModel,
    AuditoriaFisicaModel,
    ClienteModel,
    DevolucaoModel,
    EstoqueMovimentacaoModel,
    EstoqueSaldoModel,
    FinanceiroLancamentoModel,
    FornecedorModel,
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


class RepositorioTenantSQLAlchemy(TenantRepository):
    """
    Implementação concreta do repositório de Tenant usando SQLAlchemy.
    """
    def __init__(self, db: Session) -> None:
        self.db = db

    def _para_entidade(self, model: TenantModel) -> Tenant:
        return Tenant(
            id=model.id,
            nome_fantasia=model.nome_fantasia,
            razao_social=model.razao_social,
            cnpj=model.cnpj,
            data_cadastro=model.data_cadastro,
            ativo=model.ativo if model.ativo is not None else True,
            plano=model.plano or "PRO",
            limite_lojas=model.limite_lojas or 5,
            limite_usuarios=model.limite_usuarios or 10,
            modulos_customizados=model.modulos_customizados if isinstance(model.modulos_customizados, dict) else {},
            is_demo=bool(model.is_demo) if model.is_demo is not None else False,
            demo_segmento=model.demo_segmento,
            demo_expira_em=model.demo_expira_em,
        )

    def salvar(self, tenant: Tenant) -> Tenant:
        model = self.db.query(TenantModel).filter(TenantModel.id == tenant.id).first()
        if not model:
            model = TenantModel(
                id=tenant.id,
                nome_fantasia=tenant.nome_fantasia,
                razao_social=tenant.razao_social,
                cnpj=tenant.cnpj,
                data_cadastro=tenant.data_cadastro,
                ativo=tenant.ativo,
                plano=tenant.plano,
                limite_lojas=tenant.limite_lojas,
                limite_usuarios=tenant.limite_usuarios,
                modulos_customizados=tenant.modulos_customizados or {},
                is_demo=tenant.is_demo,
                demo_segmento=tenant.demo_segmento,
                demo_expira_em=tenant.demo_expira_em,
            )
            self.db.add(model)
        else:
            model.nome_fantasia = tenant.nome_fantasia
            model.razao_social = tenant.razao_social
            model.cnpj = tenant.cnpj
            model.data_cadastro = tenant.data_cadastro
            model.ativo = tenant.ativo
            model.plano = tenant.plano
            model.limite_lojas = tenant.limite_lojas
            model.limite_usuarios = tenant.limite_usuarios
            model.modulos_customizados = tenant.modulos_customizados or {}
            model.is_demo = tenant.is_demo
            model.demo_segmento = tenant.demo_segmento
            model.demo_expira_em = tenant.demo_expira_em
            
        # O commit agora é delegado para a transação geral da rota/caso de uso.
        # Apenas damos flush para carregar possíveis IDs e gerados pelo banco.
        self.db.flush()
        
        return self._para_entidade(model)

    def obter_por_cnpj(self, cnpj: str | None) -> Tenant | None:
        if not cnpj or not str(cnpj).strip():
            return None
        cnpj_limpo = "".join(filter(str.isdigit, str(cnpj)))
        if not cnpj_limpo:
            return None
        model = self.db.query(TenantModel).filter(TenantModel.cnpj == cnpj_limpo).first()
        if not model:
            return None
        return self._para_entidade(model)

    def obter_por_id(self, id: UUID) -> Tenant | None:
        model = self.db.query(TenantModel).filter(TenantModel.id == id).first()
        if not model:
            return None
        return self._para_entidade(model)

    def obter_por_id_com_lock(self, id: UUID) -> Tenant | None:
        model = self.db.query(TenantModel).filter(TenantModel.id == id).with_for_update().first()
        if not model:
            return None
        return self._para_entidade(model)

    def listar_todos(self, busca: str | None = None, apenas_ativos: bool | None = None) -> list[Tenant]:
        query = self.db.query(TenantModel)
        if apenas_ativos is not None:
            query = query.filter(TenantModel.ativo == apenas_ativos)
        if busca and busca.strip():
            termo = f"%{busca.strip()}%"
            query = query.filter(
                (TenantModel.nome_fantasia.ilike(termo)) |
                (TenantModel.razao_social.ilike(termo)) |
                (TenantModel.cnpj.ilike(termo))
            )
        models = query.order_by(TenantModel.data_cadastro.desc()).all()
        return [self._para_entidade(m) for m in models]

    def obter_demo(self) -> Tenant | None:
        model = self.db.query(TenantModel).filter(TenantModel.is_demo.is_(True)).first()
        if not model:
            return None
        return self._para_entidade(model)


class RepositorioUsuarioSQLAlchemy(UsuarioRepository):
    """
    Implementação concreta do repositório de Usuario usando SQLAlchemy.
    """
    def __init__(self, db: Session) -> None:
        self.db = db

    def _para_entidade(self, model: UsuarioModel) -> Usuario:
        # Perfis DONO e ADMIN_SAAS gerenciam o tenant como um todo e não possuem loja específica atribuída
        loja_id = None if model.role in {"DONO", "ADMIN_SAAS"} else model.loja_atribuida_id
        return Usuario(
            id=model.id,
            nome=model.nome,
            email=model.email,
            senha_hash=model.senha_hash,
            role=model.role,
            tenant_id=model.tenant_id,
            loja_atribuida_id=loja_id,
        )

    def salvar(self, usuario: Usuario) -> Usuario:
        loja_id = None if usuario.role in {"DONO", "ADMIN_SAAS"} else usuario.loja_atribuida_id
        model = self.db.query(UsuarioModel).filter(UsuarioModel.id == usuario.id).first()
        if not model:
            model = UsuarioModel(
                id=usuario.id,
                nome=usuario.nome,
                email=usuario.email,
                senha_hash=usuario.senha_hash,
                role=usuario.role,
                tenant_id=usuario.tenant_id,
                loja_atribuida_id=loja_id
            )
            self.db.add(model)
        else:
            model.nome = usuario.nome
            model.email = usuario.email
            model.senha_hash = usuario.senha_hash
            model.role = usuario.role
            model.loja_atribuida_id = loja_id
            model.tenant_id = usuario.tenant_id
            
        self.db.flush()
        
        return self._para_entidade(model)

    def obter_por_email(self, email: str) -> Usuario | None:
        model = self.db.query(UsuarioModel).filter(UsuarioModel.email == email).first()
        if not model:
            return None
        return self._para_entidade(model)

    def obter_por_id(self, id: UUID) -> Usuario | None:
        model = self.db.query(UsuarioModel).filter(UsuarioModel.id == id).first()
        if not model:
            return None
        return self._para_entidade(model)

    def listar_por_tenant(self, tenant_id: UUID) -> list[Usuario]:
        self.db.info["tenant_id"] = tenant_id
        models = self.db.query(UsuarioModel).filter(UsuarioModel.tenant_id == tenant_id).all()
        return [self._para_entidade(m) for m in models]



class RepositorioLojaSQLAlchemy(LojaRepository):
    """
    Implementação concreta do repositório de Loja usando SQLAlchemy.
    """
    def __init__(self, db: Session) -> None:
        self.db = db

    def salvar(self, loja: Loja) -> Loja:
        self.db.info["tenant_id"] = loja.tenant_id
        model = self.db.query(LojaModel).filter(LojaModel.id == loja.id).first()
        
        if not model:
            model = LojaModel(
                id=loja.id,
                nome=loja.nome,
                cnpj=loja.cnpj,
                endereco=loja.endereco,
                tenant_id=loja.tenant_id,
                ativo=loja.ativo
            )
            self.db.add(model)
        else:
            model.nome = loja.nome
            model.cnpj = loja.cnpj
            model.endereco = loja.endereco
            model.ativo = loja.ativo
            
        self.db.flush()
        
        return Loja(
            id=model.id,
            nome=model.nome,
            cnpj=model.cnpj,
            endereco=model.endereco,
            tenant_id=model.tenant_id,
            ativo=model.ativo
        )

    def obter_por_id(self, id: UUID, tenant_id: UUID) -> Loja | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(LojaModel).filter(LojaModel.tenant_id == tenant_id, LojaModel.id == id).first()
        if not model:
            return None
        return Loja(
            id=model.id,
            nome=model.nome,
            cnpj=model.cnpj,
            endereco=model.endereco,
            tenant_id=model.tenant_id,
            ativo=model.ativo
        )

    def obter_por_cnpj(self, cnpj: str | None, tenant_id: UUID) -> Loja | None:
        if not cnpj or not str(cnpj).strip():
            return None
        self.db.info["tenant_id"] = tenant_id
        cnpj_limpo = "".join(filter(str.isdigit, str(cnpj)))
        if not cnpj_limpo:
            return None
        model = self.db.query(LojaModel).filter(LojaModel.tenant_id == tenant_id, LojaModel.cnpj == cnpj_limpo).first()
        if not model:
            return None
        return Loja(
            id=model.id,
            nome=model.nome,
            cnpj=model.cnpj,
            endereco=model.endereco,
            tenant_id=model.tenant_id,
            ativo=model.ativo
        )

    def listar_todas(self, tenant_id: UUID) -> list[Loja]:
        self.db.info["tenant_id"] = tenant_id
        models = self.db.query(LojaModel).filter(LojaModel.tenant_id == tenant_id).all()
        return [
            Loja(
                id=m.id,
                nome=m.nome,
                cnpj=m.cnpj,
                endereco=m.endereco,
                tenant_id=m.tenant_id,
                ativo=m.ativo
            )
            for m in models
        ]


class RepositorioProdutoSQLAlchemy(ProdutoRepository):
    """
    Implementação concreta do repositório de Produto usando SQLAlchemy.
    """
    def __init__(self, db: Session) -> None:
        self.db = db

    def _to_domain(self, model: ProdutoModel) -> Produto:
        return Produto(
            id=model.id,
            nome=model.nome,
            sku=model.sku,
            preco_custo=model.preco_custo,
            preco_venda=model.preco_venda,
            markup=model.markup,
            tenant_id=model.tenant_id,
            codigo_barras=model.codigo_barras,
            imagem_url=model.imagem_url,
            fornecedor_id=model.fornecedor_id,
            produto_pai_id=model.produto_pai_id,
            variacoes=model.variacoes,
            ativo=model.ativo
        )

    def salvar(self, produto: Produto) -> Produto:
        self.db.info["tenant_id"] = produto.tenant_id
        model = self.db.query(ProdutoModel).filter(ProdutoModel.id == produto.id).first()
        
        if not model:
            model = ProdutoModel(
                id=produto.id,
                nome=produto.nome,
                sku=produto.sku,
                preco_custo=produto.preco_custo,
                preco_venda=produto.preco_venda,
                markup=produto.markup,
                codigo_barras=produto.codigo_barras,
                imagem_url=produto.imagem_url,
                fornecedor_id=produto.fornecedor_id,
                produto_pai_id=produto.produto_pai_id,
                variacoes=produto.variacoes,
                tenant_id=produto.tenant_id,
                ativo=produto.ativo
            )
            self.db.add(model)
        else:
            model.nome = produto.nome
            model.sku = produto.sku
            model.preco_custo = produto.preco_custo
            model.preco_venda = produto.preco_venda
            model.markup = produto.markup
            model.codigo_barras = produto.codigo_barras
            model.imagem_url = produto.imagem_url
            model.fornecedor_id = produto.fornecedor_id
            model.produto_pai_id = produto.produto_pai_id
            model.variacoes = produto.variacoes
            model.ativo = produto.ativo
            
        self.db.flush()
        return self._to_domain(model)

    def obter_por_id(self, id: UUID, tenant_id: UUID) -> Produto | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(ProdutoModel).filter(ProdutoModel.id == id).first()
        if not model:
            return None
        return self._to_domain(model)

    def obter_por_sku(self, sku: str, tenant_id: UUID) -> Produto | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(ProdutoModel).filter(ProdutoModel.sku == sku).first()
        if not model:
            return None
        return self._to_domain(model)

    def obter_por_codigo_barras(self, codigo_barras: str, tenant_id: UUID) -> Produto | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(ProdutoModel).filter(ProdutoModel.codigo_barras == codigo_barras.strip()).first()
        if not model:
            return None
        return self._to_domain(model)

    def listar_todos(self, tenant_id: UUID, termo: str | None = None) -> list[Produto]:
        self.db.info["tenant_id"] = tenant_id
        query = self.db.query(ProdutoModel)
        if termo and termo.strip():
            filtro = f"%{termo.strip()}%"
            query = query.filter(
                or_(
                    ProdutoModel.nome.ilike(filtro),
                    ProdutoModel.sku.ilike(filtro),
                    ProdutoModel.codigo_barras.ilike(filtro),
                )
            )
        models = query.all()
        return [self._to_domain(m) for m in models]

    def listar_pais(self, tenant_id: UUID, termo: str | None = None) -> list[Produto]:
        self.db.info["tenant_id"] = tenant_id
        query = self.db.query(ProdutoModel).filter(ProdutoModel.produto_pai_id.is_(None))
        if termo and termo.strip():
            filtro = f"%{termo.strip()}%"
            query = query.filter(
                or_(
                    ProdutoModel.nome.ilike(filtro),
                    ProdutoModel.sku.ilike(filtro),
                    ProdutoModel.codigo_barras.ilike(filtro),
                )
            )
        models = query.all()
        return [self._to_domain(m) for m in models]

    def listar_variacoes(self, produto_pai_id: UUID, tenant_id: UUID) -> list[Produto]:
        self.db.info["tenant_id"] = tenant_id
        models = (
            self.db.query(ProdutoModel)
            .filter(
                ProdutoModel.produto_pai_id == produto_pai_id,
                ProdutoModel.ativo == True  # noqa: E712
            )
            .all()
        )
        return [self._to_domain(m) for m in models]

    def salvar_em_lote(self, produtos: list[Produto]) -> list[Produto]:
        salvos = []
        for p in produtos:
            salvos.append(self.salvar(p))
        return salvos



class RepositorioClienteSQLAlchemy(ClienteRepository):
    """
    Implementação concreta do repositório de Cliente usando SQLAlchemy.
    """
    def __init__(self, db: Session) -> None:
        self.db = db

    def salvar(self, cliente: Cliente) -> Cliente:
        self.db.info["tenant_id"] = cliente.tenant_id
        model = self.db.query(ClienteModel).filter(ClienteModel.id == cliente.id).first()
        
        if not model:
            model = ClienteModel(
                id=cliente.id,
                nome=cliente.nome,
                email=cliente.email,
                documento=cliente.documento,
                tenant_id=cliente.tenant_id,
                ativo=cliente.ativo,
                limite_credito=cliente.limite_credito,
                saldo_devedor_crediario=cliente.saldo_devedor_crediario,
                credito_loja=cliente.credito_loja
            )
            self.db.add(model)
        else:
            model.nome = cliente.nome
            model.email = cliente.email
            model.documento = cliente.documento
            model.ativo = cliente.ativo
            model.limite_credito = cliente.limite_credito
            model.saldo_devedor_crediario = cliente.saldo_devedor_crediario
            model.credito_loja = cliente.credito_loja
            
        self.db.flush()
        
        return Cliente(
            id=model.id,
            nome=model.nome,
            email=model.email,
            documento=model.documento,
            tenant_id=model.tenant_id,
            ativo=model.ativo,
            limite_credito=model.limite_credito,
            saldo_devedor_crediario=model.saldo_devedor_crediario,
            credito_loja=getattr(model, "credito_loja", 0.0)
        )

    def obter_por_id(self, id: UUID, tenant_id: UUID) -> Cliente | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(ClienteModel).filter(ClienteModel.id == id).first()
        if not model:
            return None
        return Cliente(
            id=model.id,
            nome=model.nome,
            email=model.email,
            documento=model.documento,
            tenant_id=model.tenant_id,
            ativo=model.ativo,
            limite_credito=model.limite_credito,
            saldo_devedor_crediario=model.saldo_devedor_crediario,
            credito_loja=getattr(model, "credito_loja", 0.0)
        )

    def obter_por_id_com_lock(self, id: UUID, tenant_id: UUID) -> Cliente | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(ClienteModel).filter(ClienteModel.id == id).with_for_update().first()
        if not model:
            return None
        return Cliente(
            id=model.id,
            nome=model.nome,
            email=model.email,
            documento=model.documento,
            tenant_id=model.tenant_id,
            ativo=model.ativo,
            limite_credito=model.limite_credito,
            saldo_devedor_crediario=model.saldo_devedor_crediario,
            credito_loja=getattr(model, "credito_loja", 0.0)
        )

    def obter_por_documento(self, documento: str, tenant_id: UUID) -> Cliente | None:
        self.db.info["tenant_id"] = tenant_id
        doc_limpo = "".join(filter(str.isdigit, documento))
        model = self.db.query(ClienteModel).filter(ClienteModel.documento == doc_limpo).first()
        if not model:
            return None
        return Cliente(
            id=model.id,
            nome=model.nome,
            email=model.email,
            documento=model.documento,
            tenant_id=model.tenant_id,
            ativo=model.ativo,
            limite_credito=model.limite_credito,
            saldo_devedor_crediario=model.saldo_devedor_crediario,
            credito_loja=getattr(model, "credito_loja", 0.0)
        )

    def listar_todos(self, tenant_id: UUID) -> list[Cliente]:
        self.db.info["tenant_id"] = tenant_id
        models = self.db.query(ClienteModel).filter(ClienteModel.tenant_id == tenant_id).all()
        return [
            Cliente(
                id=m.id,
                nome=m.nome,
                email=m.email,
                documento=m.documento,
                tenant_id=m.tenant_id,
                ativo=m.ativo,
                limite_credito=m.limite_credito,
                saldo_devedor_crediario=m.saldo_devedor_crediario,
                credito_loja=getattr(m, "credito_loja", 0.0)
            )
            for m in models
        ]


class RepositorioFornecedorSQLAlchemy(FornecedorRepository):
    """
    Implementação concreta do repositório de Fornecedor usando SQLAlchemy.
    """
    def __init__(self, db: Session) -> None:
        self.db = db

    def salvar(self, fornecedor: Fornecedor) -> Fornecedor:
        self.db.info["tenant_id"] = fornecedor.tenant_id
        model = self.db.query(FornecedorModel).filter(FornecedorModel.id == fornecedor.id).first()
        
        if not model:
            model = FornecedorModel(
                id=fornecedor.id,
                nome_fantasia=fornecedor.nome_fantasia,
                razao_social=fornecedor.razao_social,
                cnpj=fornecedor.cnpj,
                tenant_id=fornecedor.tenant_id,
                ativo=fornecedor.ativo
            )
            self.db.add(model)
        else:
            model.nome_fantasia = fornecedor.nome_fantasia
            model.razao_social = fornecedor.razao_social
            model.cnpj = fornecedor.cnpj
            model.ativo = fornecedor.ativo
            
        self.db.flush()
        
        return Fornecedor(
            id=model.id,
            nome_fantasia=model.nome_fantasia,
            razao_social=model.razao_social,
            cnpj=model.cnpj,
            tenant_id=model.tenant_id,
            ativo=model.ativo
        )

    def obter_por_id(self, id: UUID, tenant_id: UUID) -> Fornecedor | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(FornecedorModel).filter(FornecedorModel.id == id).first()
        if not model:
            return None
        return Fornecedor(
            id=model.id,
            nome_fantasia=model.nome_fantasia,
            razao_social=model.razao_social,
            cnpj=model.cnpj,
            tenant_id=model.tenant_id,
            ativo=model.ativo
        )

    def obter_por_cnpj(self, cnpj: str, tenant_id: UUID) -> Fornecedor | None:
        self.db.info["tenant_id"] = tenant_id
        cnpj_limpo = "".join(filter(str.isdigit, cnpj))
        model = self.db.query(FornecedorModel).filter(FornecedorModel.cnpj == cnpj_limpo).first()
        if not model:
            return None
        return Fornecedor(
            id=model.id,
            nome_fantasia=model.nome_fantasia,
            razao_social=model.razao_social,
            cnpj=model.cnpj,
            tenant_id=model.tenant_id,
            ativo=model.ativo
        )

    def listar_todos(self, tenant_id: UUID) -> list[Fornecedor]:
        self.db.info["tenant_id"] = tenant_id
        models = self.db.query(FornecedorModel).filter(FornecedorModel.tenant_id == tenant_id).all()
        return [
            Fornecedor(
                id=m.id,
                nome_fantasia=m.nome_fantasia,
                razao_social=m.razao_social,
                cnpj=m.cnpj,
                tenant_id=m.tenant_id,
                ativo=m.ativo
            )
            for m in models
        ]


class RepositorioEstoqueSaldoSQLAlchemy(EstoqueSaldoRepository):
    """
    Implementação concreta do repositório de saldos de estoque usando SQLAlchemy.
    """
    def __init__(self, db: Session) -> None:
        self.db = db

    def salvar(self, saldo: EstoqueSaldo) -> EstoqueSaldo:
        model = self.db.query(EstoqueSaldoModel).filter(EstoqueSaldoModel.id == saldo.id).first()
        if not model:
            model = self.db.query(EstoqueSaldoModel).filter(
                EstoqueSaldoModel.loja_id == saldo.loja_id,
                EstoqueSaldoModel.produto_id == saldo.produto_id
            ).first()

        if not model:
            model = EstoqueSaldoModel(
                id=saldo.id,
                loja_id=saldo.loja_id,
                produto_id=saldo.produto_id,
                quantidade=saldo.quantidade,
                tenant_id=saldo.tenant_id
            )
            self.db.add(model)
        else:
            model.quantidade = saldo.quantidade

        self.db.flush()
        return EstoqueSaldo(
            id=model.id,
            loja_id=model.loja_id,
            produto_id=model.produto_id,
            quantidade=model.quantidade,
            tenant_id=model.tenant_id
        )

    def obter_por_loja_e_produto(
        self, loja_id: UUID, produto_id: UUID, tenant_id: UUID
    ) -> EstoqueSaldo | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(EstoqueSaldoModel).filter(
            EstoqueSaldoModel.loja_id == loja_id,
            EstoqueSaldoModel.produto_id == produto_id
        ).first()
        if not model:
            return None
        return EstoqueSaldo(
            id=model.id,
            loja_id=model.loja_id,
            produto_id=model.produto_id,
            quantidade=model.quantidade,
            tenant_id=model.tenant_id
        )

    def obter_por_loja_e_produto_com_lock(
        self, loja_id: UUID, produto_id: UUID, tenant_id: UUID
    ) -> EstoqueSaldo | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(EstoqueSaldoModel).filter(
            EstoqueSaldoModel.loja_id == loja_id,
            EstoqueSaldoModel.produto_id == produto_id
        ).with_for_update().first()
        if not model:
            return None
        return EstoqueSaldo(
            id=model.id,
            loja_id=model.loja_id,
            produto_id=model.produto_id,
            quantidade=model.quantidade,
            tenant_id=model.tenant_id
        )

    def listar_todos(self, tenant_id: UUID) -> list[EstoqueSaldo]:
        self.db.info["tenant_id"] = tenant_id
        models = self.db.query(EstoqueSaldoModel).filter(EstoqueSaldoModel.tenant_id == tenant_id).all()
        return [
            EstoqueSaldo(
                id=m.id,
                loja_id=m.loja_id,
                produto_id=m.produto_id,
                quantidade=m.quantidade,
                tenant_id=m.tenant_id
            )
            for m in models
        ]


class RepositorioEstoqueMovimentacaoSQLAlchemy(EstoqueMovimentacaoRepository):
    """
    Implementação concreta do repositório de histórico/ledger de movimentações usando SQLAlchemy.
    """
    def __init__(self, db: Session) -> None:
        self.db = db

    def salvar(self, movimentacao: EstoqueMovimentacao) -> EstoqueMovimentacao:
        model = EstoqueMovimentacaoModel(
            id=movimentacao.id,
            loja_id=movimentacao.loja_id,
            produto_id=movimentacao.produto_id,
            tipo=movimentacao.tipo,
            quantidade=movimentacao.quantidade,
            motivo=movimentacao.motivo,
            tenant_id=movimentacao.tenant_id,
            data_movimentacao=movimentacao.data_movimentacao or datetime.now(timezone.utc)
        )
        self.db.add(model)
        self.db.flush()
        return EstoqueMovimentacao(
            id=model.id,
            loja_id=model.loja_id,
            produto_id=model.produto_id,
            tipo=model.tipo,
            quantidade=model.quantidade,
            motivo=model.motivo,
            tenant_id=model.tenant_id,
            data_movimentacao=model.data_movimentacao
        )

    def listar_por_loja_e_produto(
        self, loja_id: UUID, produto_id: UUID, tenant_id: UUID
    ) -> list[EstoqueMovimentacao]:
        self.db.info["tenant_id"] = tenant_id
        models = self.db.query(EstoqueMovimentacaoModel).filter(
            EstoqueMovimentacaoModel.loja_id == loja_id,
            EstoqueMovimentacaoModel.produto_id == produto_id
        ).order_by(EstoqueMovimentacaoModel.data_movimentacao.asc()).all()
        return [
            EstoqueMovimentacao(
                id=m.id,
                loja_id=m.loja_id,
                produto_id=m.produto_id,
                tipo=m.tipo,
                quantidade=m.quantidade,
                motivo=m.motivo,
                tenant_id=m.tenant_id,
                data_movimentacao=m.data_movimentacao
            )
            for m in models
        ]

    def listar_todas(self, tenant_id: UUID) -> list[EstoqueMovimentacao]:
        self.db.info["tenant_id"] = tenant_id
        models = (
            self.db.query(EstoqueMovimentacaoModel)
            .filter(EstoqueMovimentacaoModel.tenant_id == tenant_id)
            .order_by(EstoqueMovimentacaoModel.data_movimentacao.desc())
            .all()
        )
        return [
            EstoqueMovimentacao(
                id=m.id,
                loja_id=m.loja_id,
                produto_id=m.produto_id,
                tipo=m.tipo,
                quantidade=m.quantidade,
                motivo=m.motivo,
                tenant_id=m.tenant_id,
                data_movimentacao=m.data_movimentacao
            )
            for m in models
        ]


class RepositorioTransferenciaEstoqueSQLAlchemy(TransferenciaEstoqueRepository):
    """
    Implementação concreta do repositório de Transferência de Estoque usando SQLAlchemy.
    """
    def __init__(self, db: Session) -> None:
        self.db = db

    def _to_entity(self, model: TransferenciaEstoqueModel) -> TransferenciaEstoque:
        return TransferenciaEstoque(
            id=model.id,
            tenant_id=model.tenant_id,
            loja_origem_id=model.loja_origem_id,
            loja_destino_id=model.loja_destino_id,
            produto_id=model.produto_id,
            quantidade=model.quantidade,
            status=model.status,
            solicitado_por_id=model.solicitado_por_id,
            aprovado_por_id=model.aprovado_por_id,
            justificativa=model.justificativa,
            criado_em=model.criado_em
        )

    def salvar(self, transferencia: TransferenciaEstoque) -> TransferenciaEstoque:
        self.db.info["tenant_id"] = transferencia.tenant_id
        model = self.db.query(TransferenciaEstoqueModel).filter(
            TransferenciaEstoqueModel.id == transferencia.id
        ).first()

        if not model:
            model = TransferenciaEstoqueModel(
                id=transferencia.id,
                tenant_id=transferencia.tenant_id,
                loja_origem_id=transferencia.loja_origem_id,
                loja_destino_id=transferencia.loja_destino_id,
                produto_id=transferencia.produto_id,
                quantidade=transferencia.quantidade,
                status=transferencia.status,
                solicitado_por_id=transferencia.solicitado_por_id,
                aprovado_por_id=transferencia.aprovado_por_id,
                justificativa=transferencia.justificativa
            )
            self.db.add(model)
        else:
            model.status = transferencia.status
            model.aprovado_por_id = transferencia.aprovado_por_id
            model.justificativa = transferencia.justificativa

        self.db.flush()
        return self._to_entity(model)

    def obter_por_id(self, id: UUID, tenant_id: UUID) -> TransferenciaEstoque | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(TransferenciaEstoqueModel).filter(
            TransferenciaEstoqueModel.id == id
        ).first()
        if not model:
            return None
        return self._to_entity(model)

    def obter_por_id_com_lock(
        self, id: UUID, tenant_id: UUID
    ) -> TransferenciaEstoque | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(TransferenciaEstoqueModel).filter(
            TransferenciaEstoqueModel.id == id
        ).with_for_update().first()
        if not model:
            return None
        return self._to_entity(model)

    def listar_por_loja_origem(self, loja_origem_id: UUID, tenant_id: UUID) -> list[TransferenciaEstoque]:
        self.db.info["tenant_id"] = tenant_id
        models = self.db.query(TransferenciaEstoqueModel).filter(
            TransferenciaEstoqueModel.loja_origem_id == loja_origem_id
        ).order_by(TransferenciaEstoqueModel.criado_em.desc()).all()
        return [self._to_entity(m) for m in models]

    def listar_por_loja_destino(self, loja_destino_id: UUID, tenant_id: UUID) -> list[TransferenciaEstoque]:
        self.db.info["tenant_id"] = tenant_id
        models = self.db.query(TransferenciaEstoqueModel).filter(
            TransferenciaEstoqueModel.loja_destino_id == loja_destino_id
        ).order_by(TransferenciaEstoqueModel.criado_em.desc()).all()
        return [self._to_entity(m) for m in models]

    def listar_todas(self, tenant_id: UUID) -> list[TransferenciaEstoque]:
        self.db.info["tenant_id"] = tenant_id
        models = (
            self.db.query(TransferenciaEstoqueModel)
            .filter(TransferenciaEstoqueModel.tenant_id == tenant_id)
            .order_by(TransferenciaEstoqueModel.criado_em.desc())
            .all()
        )
        return [self._to_entity(m) for m in models]


class RepositorioAuditoriaFisicaSQLAlchemy(AuditoriaFisicaRepository):
    """
    Implementação concreta do repositório de Auditoria Física usando SQLAlchemy.
    """
    def __init__(self, db: Session) -> None:
        self.db = db

    def _to_entity(self, model: AuditoriaFisicaModel) -> AuditoriaFisica:
        itens_entity = [
            AuditoriaFisicaItem(
                id=item_model.id,
                produto_id=item_model.produto_id,
                quantidade_fisica=item_model.quantidade_fisica,
                quantidade_sistema=item_model.quantidade_sistema
            )
            for item_model in model.itens
        ]
        return AuditoriaFisica(
            id=model.id,
            loja_id=model.loja_id,
            tenant_id=model.tenant_id,
            itens=itens_entity,
            data_auditoria=model.data_auditoria
        )

    def salvar(self, auditoria: AuditoriaFisica) -> AuditoriaFisica:
        self.db.info["tenant_id"] = auditoria.tenant_id
        model = self.db.query(AuditoriaFisicaModel).filter(
            AuditoriaFisicaModel.id == auditoria.id
        ).first()

        if not model:
            model = AuditoriaFisicaModel(
                id=auditoria.id,
                loja_id=auditoria.loja_id,
                tenant_id=auditoria.tenant_id,
                data_auditoria=auditoria.data_auditoria
            )
            for item in auditoria.itens:
                item_model = AuditoriaFisicaItemModel(
                    id=item.id,
                    auditoria_id=auditoria.id,
                    produto_id=item.produto_id,
                    quantidade_fisica=item.quantidade_fisica,
                    quantidade_sistema=item.quantidade_sistema
                )
                model.itens.append(item_model)
            self.db.add(model)
        else:
            pass

        self.db.flush()
        return self._to_entity(model)

    def obter_por_id(self, id: UUID, tenant_id: UUID) -> AuditoriaFisica | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(AuditoriaFisicaModel).filter(
            AuditoriaFisicaModel.id == id
        ).first()
        
        if not model:
            return None
        return self._to_entity(model)


class RepositorioVendaSQLAlchemy(VendaRepository):
    """
    Implementação concreta do repositório de Venda usando SQLAlchemy.
    """
    def __init__(self, db: Session) -> None:
        self.db = db

    def _to_entity(self, model: VendaModel) -> Venda:
        itens_entity = [
            ItemVenda(
                id=item_model.id,
                produto_id=item_model.produto_id,
                quantidade=item_model.quantidade,
                preco_unitario=item_model.preco_unitario,
                tenant_id=item_model.tenant_id
            )
            for item_model in model.itens
        ]
        pagamentos_entity = [
            PagamentoVenda(
                id=pag_model.id,
                venda_id=pag_model.venda_id,
                forma_pagamento=pag_model.forma_pagamento,
                valor=pag_model.valor,
                tenant_id=pag_model.tenant_id
            )
            for pag_model in getattr(model, "pagamentos", [])
        ]
        if not pagamentos_entity and model.forma_pagamento != "MULTIPLO" and model.valor_total > 0:
            pagamentos_entity = [
                PagamentoVenda(
                    venda_id=model.id,
                    forma_pagamento=model.forma_pagamento,
                    valor=model.valor_total,
                    tenant_id=model.tenant_id
                )
            ]
        devolucoes_entity = [
            Devolucao(
                id=d.id,
                venda_id=d.venda_id,
                loja_id=d.loja_id,
                usuario_id=d.usuario_id,
                cliente_id=d.cliente_id,
                tipo=d.tipo,
                tipo_resolucao=d.tipo_resolucao,
                valor_total=d.valor_total,
                motivo=d.motivo,
                tenant_id=d.tenant_id,
                itens=[
                    ItemDevolucao(
                        id=it.id,
                        devolucao_id=it.devolucao_id,
                        item_venda_id=it.item_venda_id,
                        produto_id=it.produto_id,
                        quantidade=it.quantidade,
                        preco_unitario=it.preco_unitario,
                        valor_total=it.valor_total,
                        retornar_ao_estoque=it.retornar_ao_estoque,
                        condicao=it.condicao,
                        tenant_id=it.tenant_id,
                    )
                    for it in getattr(d, "itens", [])
                ],
                data_devolucao=d.data_devolucao,
            )
            for d in getattr(model, "devolucoes", [])
        ]
        return Venda(
            id=model.id,
            loja_id=model.loja_id,
            usuario_id=model.usuario_id,
            cliente_id=model.cliente_id,
            status=model.status,
            forma_pagamento=model.forma_pagamento,
            valor_total=model.valor_total,
            desconto=model.desconto,
            tenant_id=model.tenant_id,
            itens=itens_entity,
            pagamentos=pagamentos_entity,
            data_venda=model.data_venda,
            devolucoes=devolucoes_entity,
        )

    def salvar(self, venda: Venda) -> Venda:
        self.db.info["tenant_id"] = venda.tenant_id
        model = self.db.query(VendaModel).filter(VendaModel.id == venda.id).first()

        if not model:
            model = VendaModel(
                id=venda.id,
                loja_id=venda.loja_id,
                usuario_id=venda.usuario_id,
                cliente_id=venda.cliente_id,
                status=venda.status,
                forma_pagamento=venda.forma_pagamento,
                valor_total=venda.valor_total,
                desconto=venda.desconto,
                tenant_id=venda.tenant_id,
                data_venda=venda.data_venda or datetime.now(timezone.utc)
            )
            for item in venda.itens:
                item_model = ItemVendaModel(
                    id=item.id,
                    venda_id=venda.id,
                    produto_id=item.produto_id,
                    quantidade=item.quantidade,
                    preco_unitario=item.preco_unitario,
                    tenant_id=item.tenant_id
                )
                model.itens.append(item_model)
            for pag in venda.pagamentos:
                pag_model = PagamentoVendaModel(
                    id=pag.id,
                    venda_id=venda.id,
                    forma_pagamento=pag.forma_pagamento,
                    valor=pag.valor,
                    tenant_id=pag.tenant_id
                )
                model.pagamentos.append(pag_model)
            self.db.add(model)
        else:
            model.status = venda.status
            model.forma_pagamento = venda.forma_pagamento
            model.valor_total = venda.valor_total
            model.desconto = venda.desconto
            model.cliente_id = venda.cliente_id
            if venda.pagamentos:
                existentes = {(p.id, p.forma_pagamento, p.valor) for p in model.pagamentos}
                novos = {(p.id, p.forma_pagamento, p.valor) for p in venda.pagamentos}
                if existentes != novos:
                    model.pagamentos.clear()
                    self.db.flush()
                    for pag in venda.pagamentos:
                        pag_model = PagamentoVendaModel(
                            id=pag.id,
                            venda_id=venda.id,
                            forma_pagamento=pag.forma_pagamento,
                            valor=pag.valor,
                            tenant_id=pag.tenant_id
                        )
                        model.pagamentos.append(pag_model)

        self.db.flush()
        return self._to_entity(model)

    def obter_por_id(self, id: UUID, tenant_id: UUID) -> Venda | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(VendaModel).filter(VendaModel.id == id).first()
        if not model:
            return None
        return self._to_entity(model)

    def obter_por_id_com_lock(self, id: UUID, tenant_id: UUID) -> Venda | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(VendaModel).filter(VendaModel.id == id).with_for_update().first()
        if not model:
            return None
        return self._to_entity(model)

    def listar_todas(
        self,
        tenant_id: UUID,
        loja_id: UUID | None = None,
        data_inicio: datetime | None = None,
        data_fim: datetime | None = None
    ) -> list[Venda]:
        self.db.info["tenant_id"] = tenant_id
        query = self.db.query(VendaModel)
        if loja_id:
            query = query.filter(VendaModel.loja_id == loja_id)
        if data_inicio:
            query = query.filter(VendaModel.data_venda >= data_inicio)
        if data_fim:
            query = query.filter(VendaModel.data_venda <= data_fim)
        query = query.order_by(VendaModel.data_venda.desc())
        models = query.all()
        return [self._to_entity(m) for m in models]


class RepositorioFinanceiroLancamentoSQLAlchemy(FinanceiroLancamentoRepository):
    """
    Implementação concreta do repositório de lançamentos financeiros usando SQLAlchemy.
    """
    def __init__(self, db: Session) -> None:
        self.db = db

    def _to_entity(self, model: FinanceiroLancamentoModel) -> FinanceiroLancamento:
        return FinanceiroLancamento(
            id=model.id,
            loja_id=model.loja_id,
            tipo=model.tipo,
            valor=model.valor,
            categoria=model.categoria,
            status_pagamento=model.status_pagamento,
            tenant_id=model.tenant_id,
            data_lancamento=model.data_lancamento,
            data_pagamento=model.data_pagamento,
            cliente_id=model.cliente_id,
            venda_id=model.venda_id,
        )

    def salvar(self, lancamento: FinanceiroLancamento) -> FinanceiroLancamento:
        self.db.info["tenant_id"] = lancamento.tenant_id
        model = self.db.query(FinanceiroLancamentoModel).filter(
            FinanceiroLancamentoModel.id == lancamento.id
        ).first()

        if not model:
            model = FinanceiroLancamentoModel(
                id=lancamento.id,
                loja_id=lancamento.loja_id,
                tipo=lancamento.tipo,
                valor=lancamento.valor,
                categoria=lancamento.categoria,
                status_pagamento=lancamento.status_pagamento,
                tenant_id=lancamento.tenant_id,
                data_lancamento=lancamento.data_lancamento,
                data_pagamento=lancamento.data_pagamento,
                cliente_id=lancamento.cliente_id,
                venda_id=lancamento.venda_id,
            )
            self.db.add(model)
        else:
            model.tipo = lancamento.tipo
            model.valor = lancamento.valor
            model.categoria = lancamento.categoria
            model.status_pagamento = lancamento.status_pagamento
            model.data_pagamento = lancamento.data_pagamento
            model.cliente_id = lancamento.cliente_id
            model.venda_id = lancamento.venda_id

        self.db.flush()
        return self._to_entity(model)

    def obter_por_id(self, id: UUID, tenant_id: UUID) -> FinanceiroLancamento | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(FinanceiroLancamentoModel).filter(
            FinanceiroLancamentoModel.id == id
        ).first()
        if not model:
            return None
        return self._to_entity(model)

    def listar_por_filtros(
        self,
        tenant_id: UUID,
        loja_id: UUID | None = None,
        tipo: str | None = None,
        data_inicio: datetime | None = None,
        data_fim: datetime | None = None
    ) -> list[FinanceiroLancamento]:
        self.db.info["tenant_id"] = tenant_id
        query = self.db.query(FinanceiroLancamentoModel)
        if loja_id:
            query = query.filter(FinanceiroLancamentoModel.loja_id == loja_id)
        if tipo:
            query = query.filter(FinanceiroLancamentoModel.tipo == tipo)
        if data_inicio:
            query = query.filter(FinanceiroLancamentoModel.data_lancamento >= data_inicio)
        if data_fim:
            query = query.filter(FinanceiroLancamentoModel.data_lancamento <= data_fim)

        models = query.order_by(FinanceiroLancamentoModel.data_lancamento.asc()).all()
        return [self._to_entity(m) for m in models]

    def excluir(self, id: UUID, tenant_id: UUID) -> None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(FinanceiroLancamentoModel).filter(
            FinanceiroLancamentoModel.id == id
        ).first()
        if model:
            self.db.delete(model)
            self.db.flush()


class RepositorioDevolucaoSQLAlchemy(DevolucaoRepository):
    """
    Implementação concreta do repositório de Devoluções e Trocas usando SQLAlchemy.
    """
    def __init__(self, db: Session) -> None:
        self.db = db

    def _para_entidade(self, model: DevolucaoModel) -> Devolucao:
        itens = [
            ItemDevolucao(
                id=item_m.id,
                devolucao_id=item_m.devolucao_id,
                item_venda_id=item_m.item_venda_id,
                produto_id=item_m.produto_id,
                quantidade=item_m.quantidade,
                preco_unitario=item_m.preco_unitario,
                valor_total=item_m.valor_total,
                retornar_ao_estoque=item_m.retornar_ao_estoque,
                condicao=item_m.condicao,
                tenant_id=item_m.tenant_id,
            )
            for item_m in model.itens
        ]
        return Devolucao(
            id=model.id,
            venda_id=model.venda_id,
            loja_id=model.loja_id,
            usuario_id=model.usuario_id,
            cliente_id=model.cliente_id,
            tipo=model.tipo,
            tipo_resolucao=model.tipo_resolucao,
            valor_total=model.valor_total,
            motivo=model.motivo,
            tenant_id=model.tenant_id,
            itens=itens,
            data_devolucao=model.data_devolucao,
        )

    def salvar(self, devolucao: Devolucao) -> Devolucao:
        self.db.info["tenant_id"] = devolucao.tenant_id
        model = self.db.query(DevolucaoModel).filter(DevolucaoModel.id == devolucao.id).first()
        if not model:
            model = DevolucaoModel(
                id=devolucao.id,
                venda_id=devolucao.venda_id,
                loja_id=devolucao.loja_id,
                usuario_id=devolucao.usuario_id,
                cliente_id=devolucao.cliente_id,
                tipo=devolucao.tipo,
                tipo_resolucao=devolucao.tipo_resolucao,
                valor_total=devolucao.valor_total,
                motivo=devolucao.motivo,
                tenant_id=devolucao.tenant_id,
                data_devolucao=devolucao.data_devolucao,
            )
            self.db.add(model)
            for item in devolucao.itens:
                item_m = ItemDevolucaoModel(
                    id=item.id,
                    devolucao_id=devolucao.id,
                    item_venda_id=item.item_venda_id,
                    produto_id=item.produto_id,
                    quantidade=item.quantidade,
                    preco_unitario=item.preco_unitario,
                    valor_total=item.valor_total,
                    retornar_ao_estoque=item.retornar_ao_estoque,
                    condicao=item.condicao,
                    tenant_id=devolucao.tenant_id,
                )
                model.itens.append(item_m)
        self.db.flush()
        venda_model = self.db.get(VendaModel, devolucao.venda_id)
        if venda_model is not None:
            self.db.expire(venda_model, ["devolucoes"])
        return self._para_entidade(model)

    def obter_por_id(self, id: UUID, tenant_id: UUID) -> Devolucao | None:
        self.db.info["tenant_id"] = tenant_id
        model = self.db.query(DevolucaoModel).filter(DevolucaoModel.id == id).first()
        if not model:
            return None
        return self._para_entidade(model)

    def listar_por_venda(self, venda_id: UUID, tenant_id: UUID) -> list[Devolucao]:
        self.db.info["tenant_id"] = tenant_id
        models = (
            self.db.query(DevolucaoModel)
            .filter(DevolucaoModel.venda_id == venda_id)
            .order_by(DevolucaoModel.data_devolucao.desc())
            .all()
        )
        return [self._para_entidade(m) for m in models]

    def listar_por_tenant(self, tenant_id: UUID, loja_id: UUID | None = None) -> list[Devolucao]:
        self.db.info["tenant_id"] = tenant_id
        query = self.db.query(DevolucaoModel)
        if loja_id:
            query = query.filter(DevolucaoModel.loja_id == loja_id)
        models = query.order_by(DevolucaoModel.data_devolucao.desc()).all()
        return [self._para_entidade(m) for m in models]

    def obter_total_devolvido_por_item_venda(self, item_venda_id: UUID, tenant_id: UUID) -> int:
        self.db.info["tenant_id"] = tenant_id
        itens = self.db.query(ItemDevolucaoModel).filter(
            ItemDevolucaoModel.item_venda_id == item_venda_id,
            ItemDevolucaoModel.tenant_id == tenant_id
        ).all()
        return sum(i.quantidade for i in itens)


class RepositorioOrcamentoSQLAlchemy(OrcamentoRepository):
    """
    Implementação concreta do repositório de Orçamentos usando SQLAlchemy.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def _to_entity(self, model: OrcamentoModel) -> Orcamento:
        itens = [
            ItemOrcamento(
                id=item_m.id,
                orcamento_id=item_m.orcamento_id,
                produto_id=item_m.produto_id,
                descricao=item_m.descricao,
                quantidade=item_m.quantidade,
                preco_unitario=item_m.preco_unitario,
                subtotal=item_m.subtotal,
                tenant_id=item_m.tenant_id,
            )
            for item_m in getattr(model, "itens", [])
        ]
        return Orcamento(
            id=model.id,
            loja_id=model.loja_id,
            usuario_id=model.usuario_id,
            cliente_id=model.cliente_id,
            numero=model.numero,
            cliente_nome=model.cliente_nome,
            cliente_telefone=model.cliente_telefone,
            status=model.status,
            valor_bruto=model.valor_bruto,
            desconto=model.desconto,
            valor_total=model.valor_total,
            validade_em=model.validade_em,
            condicoes_pagamento=model.condicoes_pagamento,
            observacoes=model.observacoes,
            venda_id=model.venda_id,
            itens=itens,
            tenant_id=model.tenant_id,
            criado_em=model.criado_em,
        )

    def salvar(self, orcamento: Orcamento) -> Orcamento:
        self.db.info["tenant_id"] = orcamento.tenant_id
        model = (
            self.db.query(OrcamentoModel)
            .filter(OrcamentoModel.id == orcamento.id)
            .first()
        )

        if not model:
            model = OrcamentoModel(
                id=orcamento.id,
                loja_id=orcamento.loja_id,
                usuario_id=orcamento.usuario_id,
                cliente_id=orcamento.cliente_id,
                numero=orcamento.numero,
                cliente_nome=orcamento.cliente_nome,
                cliente_telefone=orcamento.cliente_telefone,
                status=orcamento.status,
                valor_bruto=orcamento.valor_bruto,
                desconto=orcamento.desconto,
                valor_total=orcamento.valor_total,
                validade_em=orcamento.validade_em,
                condicoes_pagamento=orcamento.condicoes_pagamento,
                observacoes=orcamento.observacoes,
                venda_id=orcamento.venda_id,
                tenant_id=orcamento.tenant_id,
                criado_em=orcamento.criado_em,
            )
            for item in orcamento.itens:
                model.itens.append(
                    ItemOrcamentoModel(
                        id=item.id,
                        orcamento_id=orcamento.id,
                        produto_id=item.produto_id,
                        descricao=item.descricao,
                        quantidade=item.quantidade,
                        preco_unitario=item.preco_unitario,
                        subtotal=item.subtotal or round(item.quantidade * item.preco_unitario, 2),
                        tenant_id=orcamento.tenant_id,
                    )
                )
            self.db.add(model)
        else:
            model.cliente_id = orcamento.cliente_id
            model.cliente_nome = orcamento.cliente_nome
            model.cliente_telefone = orcamento.cliente_telefone
            model.status = orcamento.status
            model.valor_bruto = orcamento.valor_bruto
            model.desconto = orcamento.desconto
            model.valor_total = orcamento.valor_total
            model.validade_em = orcamento.validade_em
            model.condicoes_pagamento = orcamento.condicoes_pagamento
            model.observacoes = orcamento.observacoes
            model.venda_id = orcamento.venda_id

            itens_atuais = [
                (
                    i.id,
                    i.produto_id,
                    i.descricao,
                    i.quantidade,
                    i.preco_unitario,
                    i.subtotal,
                )
                for i in model.itens
            ]
            itens_novos = [
                (
                    item.id,
                    item.produto_id,
                    item.descricao,
                    item.quantidade,
                    item.preco_unitario,
                    item.subtotal or round(item.quantidade * item.preco_unitario, 2),
                )
                for item in orcamento.itens
            ]
            if itens_atuais != itens_novos:
                model.itens.clear()
                self.db.flush()
                for item in orcamento.itens:
                    model.itens.append(
                        ItemOrcamentoModel(
                            id=item.id,
                            orcamento_id=orcamento.id,
                            produto_id=item.produto_id,
                            descricao=item.descricao,
                            quantidade=item.quantidade,
                            preco_unitario=item.preco_unitario,
                            subtotal=item.subtotal or round(item.quantidade * item.preco_unitario, 2),
                            tenant_id=orcamento.tenant_id,
                        )
                    )

        self.db.flush()
        return self._to_entity(model)

    def obter_por_id(self, id: UUID, tenant_id: UUID) -> Orcamento | None:
        self.db.info["tenant_id"] = tenant_id
        model = (
            self.db.query(OrcamentoModel)
            .options(joinedload(OrcamentoModel.itens))
            .filter(OrcamentoModel.id == id)
            .first()
        )
        if not model:
            return None
        return self._to_entity(model)

    def obter_por_id_com_lock(self, id: UUID, tenant_id: UUID) -> Orcamento | None:
        self.db.info["tenant_id"] = tenant_id
        model = (
            self.db.query(OrcamentoModel)
            .filter(OrcamentoModel.id == id)
            .with_for_update()
            .first()
        )
        if not model:
            return None
        return self._to_entity(model)

    def listar_por_filtros(
        self,
        tenant_id: UUID,
        loja_id: UUID | None = None,
        status: str | None = None,
        cliente_id: UUID | None = None,
        busca: str | None = None,
    ) -> list[Orcamento]:
        self.db.info["tenant_id"] = tenant_id
        query = self.db.query(OrcamentoModel).options(selectinload(OrcamentoModel.itens))
        if loja_id:
            query = query.filter(OrcamentoModel.loja_id == loja_id)
        if status:
            query = query.filter(OrcamentoModel.status == status)
        if cliente_id:
            query = query.filter(OrcamentoModel.cliente_id == cliente_id)
        if busca and busca.strip():
            busca_limpa = busca.strip()
            termo = f"%{busca_limpa}%"
            condicoes = [
                OrcamentoModel.cliente_nome.ilike(termo),
                OrcamentoModel.cliente_telefone.ilike(termo),
                OrcamentoModel.observacoes.ilike(termo),
            ]
            if busca_limpa.isdigit():
                num_busca = int(busca_limpa)
                if 1 <= num_busca <= 2_147_483_647:
                    condicoes.append(OrcamentoModel.numero == num_busca)
            query = query.filter(or_(*condicoes))

        models = query.order_by(OrcamentoModel.criado_em.desc()).all()
        return [self._to_entity(m) for m in models]

    def obter_proximo_numero(self, tenant_id: UUID) -> int:
        self.db.info["tenant_id"] = tenant_id
        # Bloqueia o registro do tenant durante a transação para serializar a numeração no PostgreSQL
        self.db.query(TenantModel.id).filter(TenantModel.id == tenant_id).with_for_update().first()
        max_num = (
            self.db.query(func.coalesce(func.max(OrcamentoModel.numero), 0))
            .filter(OrcamentoModel.tenant_id == tenant_id)
            .scalar()
        )
        return int(max_num or 0) + 1



