import re
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    """
    Schema para requisição de criação de Tenant e seu Usuário proprietário inicial.
    """
    nome_fantasia: str = Field(..., min_length=1, max_length=150, description="Nome comercial da rede de lojas.")
    razao_social: str = Field(..., min_length=1, max_length=150, description="Razão social jurídica oficial.")
    cnpj: str | None = Field(default=None, description="CNPJ (com ou sem pontuação, opcional).")
    dono_nome: str = Field(..., min_length=1, max_length=100, description="Nome completo do dono da conta.")
    dono_email: EmailStr = Field(..., description="E-mail de acesso do dono.")
    dono_senha: str = Field(..., min_length=8, max_length=100, description="Senha de acesso do dono (mínimo 8 caracteres).")

class RegisterResponse(BaseModel):
    """
    Schema para retorno do cadastro realizado com sucesso.
    """
    tenant_id: UUID
    nome_fantasia: str
    dono_id: UUID
    dono_email: str

    model_config = ConfigDict(from_attributes=True)

class LoginRequest(BaseModel):
    """
    Schema para requisição de autenticação de usuário.
    """
    email: EmailStr = Field(..., description="E-mail do usuário.")
    senha: str = Field(..., min_length=1, description="Senha do usuário.")

class LoginResponse(BaseModel):
    """
    Schema para retorno de autenticação bem-sucedida com token JWT.
    """
    access_token: str
    token_type: str = "bearer"

class AlterarSenhaRequest(BaseModel):
    """
    Schema para requisição de alteração de senha do usuário logado.
    """
    senha_atual: str = Field(..., min_length=1, description="Senha atual do usuário.")
    nova_senha: str = Field(
        ...,
        min_length=8,
        max_length=100,
        description="Nova senha de acesso (mínimo 8 caracteres, contendo letras e números)."
    )

    @field_validator("nova_senha")
    @classmethod
    def validar_complexidade_senha(cls, v: str) -> str:
        if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
            raise ValueError("A nova senha deve conter pelo menos uma letra e pelo menos um número.")
        return v

class MensagemResponse(BaseModel):
    """
    Schema genérico de retorno de mensagem de confirmação.
    """
    mensagem: str

class UserResponse(BaseModel):
    """
    Schema para retorno de dados do usuário autenticado.
    """
    id: UUID
    nome: str
    email: str
    role: str
    tenant_id: UUID
    loja_atribuida_id: UUID | None = None
    plano: str | None = None
    modulos_ativos: dict[str, bool] = Field(default_factory=dict)
    is_demo: bool = False
    demo_segmento: str | None = None
    demo_expira_em: datetime | None = None
    demo_dias_restantes: int | None = None

    model_config = ConfigDict(from_attributes=True)


class UsuarioCreateRequest(BaseModel):
    """
    Schema para requisição de cadastro de um novo colaborador/gerente no Tenant.
    """
    nome: str = Field(..., min_length=1, max_length=100, description="Nome completo do colaborador.")
    email: EmailStr = Field(..., description="E-mail de acesso do colaborador.")
    senha: str = Field(..., min_length=8, max_length=100, description="Senha inicial de acesso (mínimo 8 caracteres).")
    role: str = Field(default="GERENTE", pattern="^(DONO|GERENTE|ADMIN_SAAS)$", description="Perfil de acesso: DONO, GERENTE ou ADMIN_SAAS.")
    loja_atribuida_id: UUID | None = Field(None, description="ID da loja física vinculada (obrigatório para GERENTE).")



class LojaCreateRequest(BaseModel):
    """
    Schema para requisição de criação de uma nova Loja.
    """
    nome: str = Field(..., min_length=1, max_length=100, description="Nome da filial/loja.")
    cnpj: str | None = Field(default=None, description="CNPJ da filial/loja (opcional).")
    endereco: str = Field(..., min_length=1, max_length=255, description="Endereço físico completo.")


class LojaUpdateRequest(BaseModel):
    """
    Schema para requisição de atualização dos dados da Loja.
    """
    nome: str = Field(..., min_length=1, max_length=100, description="Nome da filial/loja.")
    endereco: str = Field(..., min_length=1, max_length=255, description="Endereço físico completo.")
    ativo: bool = Field(..., description="Status de atividade da loja.")


class LojaResponse(BaseModel):
    """
    Schema para retorno das informações de uma Loja.
    """
    id: UUID
    nome: str
    cnpj: str | None = None
    endereco: str
    tenant_id: UUID
    ativo: bool

    model_config = ConfigDict(from_attributes=True)


class ProdutoCreateRequest(BaseModel):
    """
    Schema para requisição de criação de um novo Produto.
    """
    nome: str = Field(..., min_length=1, max_length=150, description="Nome do produto.")
    sku: str = Field(..., min_length=1, max_length=50, description="SKU de identificação.")
    preco_custo: float = Field(..., ge=0.0, description="Preço de custo.")
    preco_venda: float = Field(..., ge=0.0, description="Preço de venda.")
    markup: float = Field(..., description="Markup do produto.")
    codigo_barras: str | None = Field(None, max_length=50, description="Código de barras do produto.")
    imagem_url: str | None = Field(None, description="URL ou dados da imagem do produto (opcional).")
    fornecedor_id: UUID | None = Field(None, description="ID do fornecedor associado.")


class ProdutoUpdateRequest(BaseModel):
    """
    Schema para requisição de atualização dos dados de um Produto.
    """
    nome: str = Field(..., min_length=1, max_length=150, description="Nome do produto.")
    preco_custo: float = Field(..., ge=0.0, description="Preço de custo.")
    preco_venda: float = Field(..., ge=0.0, description="Preço de venda.")
    markup: float = Field(..., description="Markup do produto.")
    codigo_barras: str | None = Field(None, max_length=50, description="Código de barras do produto.")
    imagem_url: str | None = Field(None, description="URL ou dados da imagem do produto (opcional).")
    fornecedor_id: UUID | None = Field(None, description="ID do fornecedor associado.")
    ativo: bool = Field(..., description="Status de atividade do produto.")


class ProdutoResponse(BaseModel):
    """
    Schema para retorno das informações de um Produto.
    """
    id: UUID
    nome: str
    sku: str
    preco_custo: float
    preco_venda: float
    markup: float
    tenant_id: UUID
    codigo_barras: str | None = None
    imagem_url: str | None = None
    fornecedor_id: UUID | None = None
    produto_pai_id: UUID | None = None
    variacoes: dict[str, str] | None = None
    ativo: bool

    model_config = ConfigDict(from_attributes=True)


class AtributoGradeSchema(BaseModel):
    """
    Schema para atributo de grade (ex: Cor -> [Preto, Branco]).
    """
    nome: str = Field(..., min_length=1, max_length=50, description="Nome do atributo, ex: Cor, Tamanho, Voltagem.")
    valores: list[str] = Field(..., min_length=1, description="Valores possíveis para o atributo.")


class ProdutoGradeCreateRequest(BaseModel):
    """
    Schema para criação de produto com grade (produto cartesiano de variações).
    """
    nome: str = Field(..., min_length=1, max_length=150, description="Nome do produto pai.")
    sku_base: str = Field(..., min_length=1, max_length=50, description="SKU base para o produto e prefixo das variações.")
    preco_custo: float = Field(..., ge=0.0, description="Preço de custo base.")
    preco_venda: float = Field(..., ge=0.0, description="Preço de venda base.")
    markup: float = Field(..., description="Markup do produto.")
    atributos: list[AtributoGradeSchema] = Field(..., min_length=1, description="Lista de atributos de variação.")
    codigo_barras_base: str | None = Field(None, max_length=50, description="Código de barras base.")
    imagem_url: str | None = Field(None, description="URL ou dados da imagem do produto pai (opcional).")
    fornecedor_id: UUID | None = Field(None, description="ID do fornecedor associado.")
    loja_id: UUID | None = Field(None, description="ID da loja para estoque inicial.")
    estoque_inicial_por_variacao: int = Field(default=0, ge=0, description="Estoque inicial adicionado a cada variação.")


class AdicionarVariacaoRequest(BaseModel):
    """
    Schema para adicionar uma variação individual a um produto pai existente.
    """
    variacoes: dict[str, str] = Field(..., description="Dicionário de variações (ex: {'Tamanho': 'GG', 'Cor': 'Azul'}).")
    sku: str | None = Field(None, max_length=50, description="SKU customizado para a variação (opcional).")
    codigo_barras: str | None = Field(None, max_length=50, description="Código de barras da variação.")
    imagem_url: str | None = Field(None, description="URL ou dados da imagem da variação (opcional).")
    preco_custo: float | None = Field(None, ge=0.0, description="Preço de custo específico da variação.")
    preco_venda: float | None = Field(None, ge=0.0, description="Preço de venda específico da variação.")
    markup: float | None = Field(None, description="Markup específico da variação.")


class ProdutoComGradeResponse(BaseModel):
    """
    Schema de resposta para produto pai com lista de variações filhas.
    """
    produto_pai: ProdutoResponse
    variacoes: list[ProdutoResponse]



class ClienteCreateRequest(BaseModel):
    """
    Schema para requisição de criação de um novo Cliente.
    """
    nome: str = Field(..., min_length=1, max_length=100, description="Nome do cliente.")
    email: EmailStr = Field(..., description="E-mail do cliente.")
    documento: str = Field(..., min_length=11, max_length=18, description="CPF ou CNPJ do cliente.")
    limite_credito: float = Field(default=0.0, ge=0.0, description="Limite de crédito do cliente.")


class ClienteUpdateRequest(BaseModel):
    """
    Schema para requisição de atualização dos dados de um Cliente.
    """
    nome: str = Field(..., min_length=1, max_length=100, description="Nome do cliente.")
    email: EmailStr = Field(..., description="E-mail do cliente.")
    ativo: bool = Field(..., description="Status de atividade do cliente.")
    limite_credito: float = Field(default=0.0, ge=0.0, description="Limite de crédito do cliente.")
    saldo_devedor_crediario: float = Field(default=0.0, ge=0.0, description="Saldo devedor do crediário.")
    credito_loja: float = Field(default=0.0, ge=0.0, description="Saldo de crédito do cliente na loja.")


class ClienteResponse(BaseModel):
    """
    Schema para retorno das informações de um Cliente.
    """
    id: UUID
    nome: str
    email: str
    documento: str
    tenant_id: UUID
    ativo: bool
    limite_credito: float
    saldo_devedor_crediario: float
    credito_loja: float = 0.0

    model_config = ConfigDict(from_attributes=True)


class ReceberCrediarioRequest(BaseModel):
    """
    Schema para requisição de recebimento/baixa de crediário de um Cliente.
    """
    loja_id: UUID = Field(..., description="ID da loja física onde o pagamento foi recebido.")
    valor: float = Field(..., gt=0, description="Valor recebido para abater do saldo devedor.")



class FornecedorCreateRequest(BaseModel):
    """
    Schema para requisição de criação de um novo Fornecedor.
    """
    nome_fantasia: str = Field(..., min_length=1, max_length=100, description="Nome fantasia.")
    razao_social: str = Field(..., min_length=1, max_length=100, description="Razão social.")
    cnpj: str = Field(..., min_length=14, max_length=18, description="CNPJ do fornecedor.")


class FornecedorUpdateRequest(BaseModel):
    """
    Schema para requisição de atualização dos dados de um Fornecedor.
    """
    nome_fantasia: str = Field(..., min_length=1, max_length=100, description="Nome fantasia.")
    razao_social: str = Field(..., min_length=1, max_length=100, description="Razão social.")
    ativo: bool = Field(..., description="Status de atividade do fornecedor.")


class FornecedorResponse(BaseModel):
    """
    Schema para retorno das informações de um Fornecedor.
    """
    id: UUID
    nome_fantasia: str
    razao_social: str
    cnpj: str
    tenant_id: UUID
    ativo: bool

    model_config = ConfigDict(from_attributes=True)


class MovimentacaoEstoqueRequest(BaseModel):
    """
    Schema para requisição de nova movimentação de estoque.
    """
    loja_id: UUID = Field(..., description="ID da loja física.")
    produto_id: UUID = Field(..., description="ID do produto.")
    tipo: str = Field(..., pattern="^(ENTRADA|SAIDA)$", description="Tipo de movimentação: ENTRADA ou SAIDA.")
    quantidade: int = Field(..., gt=0, le=1000000, description="Quantidade a ser movimentada (máximo 1.000.000).")
    motivo: str = Field(..., min_length=1, max_length=255, description="Motivo da movimentação.")


class MovimentacaoEstoqueResponse(BaseModel):
    """
    Schema para retorno de uma movimentação registrada (ledger).
    """
    id: UUID
    loja_id: UUID
    produto_id: UUID
    tipo: str
    quantidade: int
    motivo: str
    tenant_id: UUID
    data_movimentacao: datetime
    saldo_anterior: int | None = None
    saldo_resultante: int | None = None

    model_config = ConfigDict(from_attributes=True)


class EstoqueSaldoResponse(BaseModel):
    """
    Schema para retorno del saldo consolidado de estoque.
    """
    id: UUID
    loja_id: UUID
    produto_id: UUID
    quantidade: int
    tenant_id: UUID

    model_config = ConfigDict(from_attributes=True)


class RegistroMovimentacaoEstoqueResponse(BaseModel):
    """
    Schema para retorno de sucesso da movimentação com saldo atualizado e histórico registrado.
    """
    saldo: EstoqueSaldoResponse
    movimentacao: MovimentacaoEstoqueResponse

    model_config = ConfigDict(from_attributes=True)


class ItemImportadoNFeResponse(BaseModel):
    """
    Schema para retorno de cada item processado no XML de NF-e.
    """
    produto: ProdutoResponse
    quantidade_importada: float
    valor_unitario_nfe: float
    novo_produto_cadastrado: bool

    model_config = ConfigDict(from_attributes=True)


class ImportarNFeResponse(BaseModel):
    """
    Schema para resposta consolidada da importação de NF-e.
    """
    fornecedor: FornecedorResponse
    itens_processados: list[ItemImportadoNFeResponse]

    model_config = ConfigDict(from_attributes=True)


class TransferenciaEstoqueSolicitarRequest(BaseModel):
    """
    Schema para solicitação de uma nova transferência de estoque interlojas.
    """
    loja_origem_id: UUID = Field(..., description="ID da loja física remetente dos itens.")
    loja_destino_id: UUID = Field(..., description="ID da loja física destinatária.")
    produto_id: UUID = Field(..., description="ID do produto a ser transferido.")
    quantidade: int = Field(..., gt=0, le=1000000, description="Quantidade a ser transferida.")


class TransferenciaEstoqueReceberRequest(BaseModel):
    """
    Schema para confirmação de recebimento de transferência de estoque.
    """
    quantidade_recebida: int = Field(..., ge=0, le=1000000, description="Quantidade física recebida.")
    justificativa: str | None = Field(None, max_length=255, description="Justificativa obrigatória em caso de divergência.")


class TransferenciaEstoqueResponse(BaseModel):
    """
    Schema de resposta para uma transferência de estoque.
    """
    id: UUID
    tenant_id: UUID
    loja_origem_id: UUID
    loja_destino_id: UUID
    produto_id: UUID
    quantidade: int
    status: str
    solicitado_por_id: UUID
    aprovado_por_id: UUID | None = None
    justificativa: str | None = None
    criado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class ItemAuditoriaRequest(BaseModel):
    produto_id: UUID = Field(..., description="ID do produto.")
    quantidade_fisica: int = Field(..., ge=0, description="Quantidade física contada.")


class AuditarEstoqueRequest(BaseModel):
    loja_id: UUID = Field(..., description="ID da loja onde a auditoria ocorreu.")
    itens: list[ItemAuditoriaRequest] = Field(..., min_length=1, description="Lista de itens contados.")


class AuditoriaFisicaItemResponse(BaseModel):
    id: UUID
    produto_id: UUID
    quantidade_fisica: int
    quantidade_sistema: int

    model_config = ConfigDict(from_attributes=True)


class AuditoriaFisicaResponse(BaseModel):
    id: UUID
    loja_id: UUID
    tenant_id: UUID
    data_auditoria: datetime | None = None
    itens: list[AuditoriaFisicaItemResponse]

    model_config = ConfigDict(from_attributes=True)


class AuditarEstoqueResponse(BaseModel):
    auditoria: AuditoriaFisicaResponse
    movimentacoes_geradas: list[MovimentacaoEstoqueResponse]

    model_config = ConfigDict(from_attributes=True)


class ItemVendaRequest(BaseModel):
    produto_id: UUID = Field(..., description="ID do produto vendido.")
    quantidade: int = Field(..., gt=0, description="Quantidade vendida.")


class PagamentoVendaRequest(BaseModel):
    forma_pagamento: str = Field(..., description="Forma de pagamento (DINHEIRO, CARTAO_CREDITO, CARTAO_DEBITO, PIX, CREDIARIO).")
    valor: float = Field(..., gt=0, description="Valor pago nesta forma.")


class PagamentoVendaResponse(BaseModel):
    id: UUID
    forma_pagamento: str
    valor: float

    model_config = ConfigDict(from_attributes=True)


class RegistrarVendaRequest(BaseModel):
    loja_id: UUID = Field(..., description="ID da loja de origem da venda.")
    cliente_id: UUID | None = Field(None, description="ID do cliente (obrigatório se forma_pagamento ou parcela for CREDIARIO).")
    forma_pagamento: str | None = Field(None, description="Forma de pagamento único (DINHEIRO, CARTAO_CREDITO, CARTAO_DEBITO, PIX, CREDIARIO, CREDITO_LOJA).")
    desconto: float = Field(default=0.0, ge=0.0, description="Valor do desconto aplicado.")
    itens: list[ItemVendaRequest] = Field(..., min_length=1, description="Lista de produtos e quantidades.")
    pagamentos: list[PagamentoVendaRequest] | None = Field(None, description="Lista de pagamentos para Split Payment.")


class ItemDevolucaoRequest(BaseModel):
    item_venda_id: UUID = Field(..., description="ID do item da venda original.")
    quantidade: int = Field(..., gt=0, description="Quantidade a ser devolvida.")
    retornar_ao_estoque: bool = Field(default=True, description="Se o produto volta ao estoque vendável.")
    condicao: str = Field(default="PERFEITO", pattern="^(PERFEITO|AVARIADO)$", description="Condição física do item.")


class RegistrarDevolucaoRequest(BaseModel):
    tipo: str = Field(default="DEVOLUCAO", pattern="^(DEVOLUCAO|TROCA)$", description="Tipo de operação (DEVOLUCAO ou TROCA).")
    tipo_resolucao: str = Field(..., pattern="^(CREDITO_LOJA|REEMBOLSO_CAIXA|ABATIMENTO_CREDIARIO)$", description="Forma de resolução financeira.")
    motivo: str = Field(..., min_length=1, max_length=255, description="Motivo da devolução ou troca.")
    itens: list[ItemDevolucaoRequest] = Field(..., min_length=1, description="Lista de itens a serem devolvidos.")


class ItemDevolucaoResponse(BaseModel):
    id: UUID
    devolucao_id: UUID | None = None
    item_venda_id: UUID
    produto_id: UUID
    quantidade: int
    preco_unitario: float
    valor_total: float
    retornar_ao_estoque: bool
    condicao: str
    tenant_id: UUID

    model_config = ConfigDict(from_attributes=True)


class DevolucaoResponse(BaseModel):
    id: UUID
    venda_id: UUID
    loja_id: UUID
    usuario_id: UUID
    cliente_id: UUID | None = None
    tipo: str
    tipo_resolucao: str
    valor_total: float
    motivo: str
    data_devolucao: datetime | None = None
    tenant_id: UUID
    itens: list[ItemDevolucaoResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ItemVendaResponse(BaseModel):
    id: UUID
    produto_id: UUID
    quantidade: int
    preco_unitario: float
    tenant_id: UUID

    model_config = ConfigDict(from_attributes=True)


class VendaResponse(BaseModel):
    id: UUID
    loja_id: UUID
    cliente_id: UUID | None = None
    usuario_id: UUID
    status: str
    forma_pagamento: str
    valor_total: float
    desconto: float
    data_venda: datetime | None = None
    tenant_id: UUID
    itens: list[ItemVendaResponse]
    pagamentos: list[PagamentoVendaResponse] = Field(default_factory=list)
    devolucoes: list[DevolucaoResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class RegistrarDespesaRequest(BaseModel):
    loja_id: UUID = Field(..., description="ID da loja associada à despesa.")
    valor: float = Field(..., gt=0, description="Valor da despesa.")
    categoria: str = Field(..., min_length=1, max_length=50, description="Categoria da despesa.")
    status_pagamento: str = Field(..., description="Status do pagamento (PENDENTE ou PAGO).")
    data_pagamento: datetime | None = Field(None, description="Data de efetivação do pagamento.")


class RegistrarReceitaRequest(BaseModel):
    loja_id: UUID = Field(..., description="ID da loja associada à receita.")
    valor: float = Field(..., gt=0, description="Valor da receita.")
    categoria: str = Field(..., min_length=1, max_length=50, description="Categoria da receita (ex: Suprimento de Caixa).")
    status_pagamento: str = Field(default="PAGO", description="Status do recebimento (PENDENTE ou PAGO).")
    data_pagamento: datetime | None = Field(None, description="Data de efetivação do recebimento.")



class FinanceiroLancamentoResponse(BaseModel):
    id: UUID
    loja_id: UUID
    tipo: str
    valor: float
    categoria: str
    status_pagamento: str
    data_lancamento: datetime
    data_pagamento: datetime | None = None
    tenant_id: UUID
    cliente_id: UUID | None = None
    venda_id: UUID | None = None

    model_config = ConfigDict(from_attributes=True)


class DashboardAnalyticsResponse(BaseModel):
    ticket_medio: float
    faturamento_bruto: float
    faturamento_liquido: float
    desconto_total: float
    total_devolucoes: float = 0.0
    cmv: float
    lucro_liquido: float
    margem_lucro: float
    estoque_critico_count: int
    ruptura_count: int

    model_config = ConfigDict(from_attributes=True)


class CurvaABCItemResponse(BaseModel):
    produto_id: UUID
    nome: str
    sku: str
    faturamento: float
    percentual: float
    percentual_acumulado: float
    classe: str

    model_config = ConfigDict(from_attributes=True)


class CurvaABCOResponse(BaseModel):
    itens: list[CurvaABCItemResponse]

    model_config = ConfigDict(from_attributes=True)


class ModuloDetalheResponse(BaseModel):
    chave: str
    nome: str
    descricao: str
    icone: str
    rota: str
    ativo: bool
    incluso_no_plano: bool
    origem: str  # 'PLANO' | 'BONUS' | 'BLOQUEADO' | 'DESATIVADO'

    model_config = ConfigDict(from_attributes=True)


class TenantModulosResponse(BaseModel):
    tenant_id: UUID
    plano: str
    modulos_customizados: dict[str, bool]
    modulos: list[ModuloDetalheResponse]

    model_config = ConfigDict(from_attributes=True)


class AtualizarModulosTenantRequest(BaseModel):
    modulos: dict[str, bool] = Field(
        ...,
        description="Mapeamento de módulo para status liberado/bloqueado. Ex: {'nfe': True, 'pdv': False}"
    )


class TenantAdminResponse(BaseModel):
    id: UUID
    nome_fantasia: str
    razao_social: str
    cnpj: str | None = None
    data_cadastro: datetime
    ativo: bool
    plano: str
    limite_lojas: int
    limite_usuarios: int
    total_lojas: int = 0
    total_usuarios: int = 0
    total_vendas_valor: float = 0.0
    total_vendas_qtd: int = 0
    modulos_customizados: dict[str, bool] = Field(default_factory=dict)
    modulos_ativos: dict[str, bool] = Field(default_factory=dict)
    is_demo: bool = False
    demo_segmento: str | None = None
    demo_expira_em: datetime | None = None
    demo_dias_restantes: int | None = None

    model_config = ConfigDict(from_attributes=True)


class AlterarStatusTenantRequest(BaseModel):
    ativo: bool


class AlterarPlanoTenantRequest(BaseModel):
    plano: str = Field(..., pattern="^(STARTER|PRO|ENTERPRISE|starter|pro|enterprise)$")
    limite_lojas: int | None = Field(default=None, ge=1)
    limite_usuarios: int | None = Field(default=None, ge=1)


class PlataformaDashboardResponse(BaseModel):
    total_tenants: int
    tenants_ativos: int
    tenants_suspensos: int
    total_lojas: int
    total_usuarios: int
    mrr_estimado: float
    gmv_total: float
    total_vendas: int
    tenants_demo: int = 0

    model_config = ConfigDict(from_attributes=True)


class TenantLojaResumoResponse(BaseModel):
    id: UUID
    nome: str
    cnpj: str | None = None
    endereco: str | None = None

    model_config = ConfigDict(from_attributes=True)


class TenantUsuarioResumoResponse(BaseModel):
    id: UUID
    nome: str
    email: str
    role: str
    loja_atribuida_id: UUID | None = None
    loja_nome: str | None = None

    model_config = ConfigDict(from_attributes=True)


class TenantDetalhesCompletosResponse(BaseModel):
    id: UUID
    nome_fantasia: str
    razao_social: str
    cnpj: str | None = None
    data_cadastro: datetime
    ativo: bool
    plano: str
    limite_lojas: int
    limite_usuarios: int
    total_produtos: int = 0
    total_vendas_qtd: int = 0
    total_vendas_valor: float = 0.0
    lojas: list[TenantLojaResumoResponse] = Field(default_factory=list)
    usuarios: list[TenantUsuarioResumoResponse] = Field(default_factory=list)
    modulos_customizados: dict[str, bool] = Field(default_factory=dict)
    modulos: list[ModuloDetalheResponse] = Field(default_factory=list)
    is_demo: bool = False
    demo_segmento: str | None = None
    demo_expira_em: datetime | None = None
    demo_dias_restantes: int | None = None

    model_config = ConfigDict(from_attributes=True)


class PlanoConfigResponse(BaseModel):
    id: str
    nome: str
    descricao: str
    preco_mensal: float
    limite_lojas: int
    limite_usuarios: int
    recursos: list[str] = Field(default_factory=list)
    badge_variant: str = "neutral"
    destaque: bool = False

    model_config = ConfigDict(from_attributes=True)


class AtualizarPlanoConfigRequest(BaseModel):
    preco_mensal: float = Field(..., ge=0.0, description="Valor mensal da assinatura do plano")
    limite_lojas: int = Field(..., ge=1, description="Limite padrão de filiais")
    limite_usuarios: int = Field(..., ge=1, description="Limite padrão de colaboradores")
    recursos: list[str] = Field(..., description="Lista de recursos/módulos liberados no plano")
    nome: str | None = Field(default=None, max_length=50)
    descricao: str | None = Field(default=None, max_length=100)
    destaque: bool | None = Field(default=None)


class CriarTenantSuperAdminRequest(BaseModel):
    nome_fantasia: str = Field(..., min_length=1, max_length=150, description="Nome comercial da rede/loja.")
    razao_social: str | None = Field(default=None, max_length=150, description="Razão social jurídica oficial.")
    cnpj: str | None = Field(default=None, description="CNPJ da empresa (opcional, com ou sem pontuação).")
    plano: str = Field(default="PRO", pattern="^(STARTER|PRO|ENTERPRISE|starter|pro|enterprise)$")
    limite_lojas: int | None = Field(default=None, ge=1)
    limite_usuarios: int | None = Field(default=None, ge=1)
    nome_loja: str | None = Field(default=None, max_length=150, description="Nome da loja matriz inicial.")
    endereco_loja: str | None = Field(default=None, max_length=255, description="Endereço da loja matriz.")
    dono_nome: str = Field(..., min_length=1, max_length=100, description="Nome do titular/administrador.")
    dono_email: EmailStr = Field(..., description="E-mail corporativo de acesso do titular.")
    dono_senha: str = Field(..., min_length=6, max_length=100, description="Senha inicial de acesso do titular.")


class CriarLojaSuperAdminRequest(BaseModel):
    nome: str = Field(..., min_length=1, max_length=150, description="Nome da filial/loja.")
    cnpj: str | None = Field(default=None, description="CNPJ da filial (opcional).")
    endereco: str | None = Field(default=None, max_length=255, description="Endereço físico da filial.")


class RedefinirSenhaUsuarioAdminRequest(BaseModel):
    """
    Schema para redefinição de senha de qualquer usuário pelo Super-Admin da plataforma.
    """
    nova_senha: str = Field(
        ...,
        min_length=8,
        max_length=100,
        description="Nova senha de acesso (mínimo 8 caracteres, contendo letras e números)."
    )

    @field_validator("nova_senha")
    @classmethod
    def validar_complexidade_senha(cls, v: str) -> str:
        if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
            raise ValueError("A nova senha deve conter pelo menos uma letra e pelo menos um número.")
        return v


class OperacaoCaixaRequest(BaseModel):
    tipo: str = Field(..., pattern="^(SANGRIA|SUPRIMENTO)$", description="Tipo da operação de caixa.")
    valor: float = Field(..., gt=0.0, description="Valor da movimentação.")
    motivo: str = Field(..., min_length=1, max_length=255, description="Motivo ou justificativa da operação.")
    loja_id: UUID | None = Field(default=None, description="ID da loja física vinculada.")


class OperacaoCaixaResponse(BaseModel):
    id: UUID
    turno_id: UUID
    tipo: str
    valor: float
    motivo: str
    data_hora: datetime
    operador_nome: str

    model_config = ConfigDict(from_attributes=True)


class AbrirCaixaRequest(BaseModel):
    loja_id: UUID = Field(..., description="ID da loja onde o turno será aberto.")
    fundo_inicial: float = Field(default=0.0, ge=0.0, description="Fundo de troco inicial em dinheiro.")


class FecharCaixaRequest(BaseModel):
    loja_id: UUID = Field(..., description="ID da loja física do turno a ser encerrado.")
    saldo_informado: float = Field(..., ge=0.0, description="Contagem física de dinheiro em caixa informada pelo operador.")
    observacao: str | None = Field(default=None, max_length=255, description="Observação ou justificativa para quebra/sobra.")


class CaixaTurnoResponse(BaseModel):
    id: UUID | None = None
    aberto: bool
    operador_nome: str
    data_abertura: datetime | None = None
    fundo_inicial: float = 0.0
    operacoes: list[OperacaoCaixaResponse] = Field(default_factory=list)
    loja_id: UUID | None = None

    model_config = ConfigDict(from_attributes=True)


class TurnoFechadoHistoricoResponse(BaseModel):
    id: UUID
    loja_id: UUID
    operador_nome: str
    data_abertura: datetime
    data_fechamento: datetime | None
    fundo_inicial: float
    total_vendas_dinheiro: float
    total_suprimentos: float
    total_sangrias: float
    saldo_esperado: float
    saldo_informado: float | None
    diferenca: float | None
    observacao: str | None
    operacoes: list[OperacaoCaixaResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ItemOrcamentoRequest(BaseModel):
    produto_id: UUID | None = Field(default=None, description="ID do produto do catálogo (opcional para item avulso).")
    descricao: str | None = Field(default=None, max_length=180, description="Descrição do item ou serviço avulso.")
    quantidade: int = Field(..., gt=0, le=2_147_483_647, description="Quantidade orçada.")
    preco_unitario: float | None = Field(
        default=None, gt=0, allow_inf_nan=False, description="Preço unitário (usa preço do produto se omitido)."
    )


class OrcamentoCreateRequest(BaseModel):
    loja_id: UUID = Field(..., description="ID da loja de origem do orçamento.")
    cliente_id: UUID | None = Field(default=None, description="ID do cliente cadastrado (opcional).")
    cliente_nome: str | None = Field(default=None, max_length=120, description="Nome do cliente ou lead avulso.")
    cliente_telefone: str | None = Field(default=None, max_length=30, description="Telefone/WhatsApp do cliente.")
    desconto: float = Field(default=0.0, ge=0.0, allow_inf_nan=False, description="Valor do desconto em reais.")
    validade_em: datetime | None = Field(default=None, description="Data de validade da proposta.")
    condicoes_pagamento: str | None = Field(default=None, max_length=255, description="Condições comerciais e prazos.")
    observacoes: str | None = Field(default=None, max_length=2000, description="Observações gerais e garantias.")
    itens: list[ItemOrcamentoRequest] = Field(..., min_length=1, description="Itens do orçamento.")


class OrcamentoUpdateRequest(BaseModel):
    cliente_id: UUID | None = Field(default=None, description="ID do cliente cadastrado (opcional).")
    cliente_nome: str | None = Field(default=None, max_length=120, description="Nome do cliente ou lead avulso.")
    cliente_telefone: str | None = Field(default=None, max_length=30, description="Telefone/WhatsApp do cliente.")
    desconto: float = Field(default=0.0, ge=0.0, allow_inf_nan=False, description="Valor do desconto em reais.")
    validade_em: datetime | None = Field(default=None, description="Data de validade da proposta.")
    condicoes_pagamento: str | None = Field(default=None, max_length=255, description="Condições comerciais e prazos.")
    observacoes: str | None = Field(default=None, max_length=2000, description="Observações gerais e garantias.")
    itens: list[ItemOrcamentoRequest] = Field(..., min_length=1, description="Itens do orçamento.")


class OrcamentoStatusRequest(BaseModel):
    status: str = Field(..., pattern="^(ABERTO|APROVADO|CANCELADO)$", description="Novo status do orçamento.")


class ConverterOrcamentoRequest(BaseModel):
    forma_pagamento: str | None = Field(default=None, description="Forma de pagamento única.")
    pagamentos: list[PagamentoVendaRequest] | None = Field(default=None, description="Split payment.")
    cliente_id: UUID | None = Field(default=None, description="ID do cliente cadastrado (opcional, sobrescreve se informado).")


class ItemOrcamentoResponse(BaseModel):
    id: UUID
    orcamento_id: UUID | None = None
    produto_id: UUID | None = None
    descricao: str
    quantidade: int
    preco_unitario: float
    subtotal: float
    tenant_id: UUID

    model_config = ConfigDict(from_attributes=True)


class OrcamentoResponse(BaseModel):
    id: UUID
    loja_id: UUID
    usuario_id: UUID
    cliente_id: UUID | None = None
    numero: int
    cliente_nome: str
    cliente_telefone: str | None = None
    status: str
    valor_bruto: float
    desconto: float
    valor_total: float
    validade_em: datetime | None = None
    condicoes_pagamento: str | None = None
    observacoes: str | None = None
    venda_id: UUID | None = None
    criado_em: datetime
    tenant_id: UUID
    itens: list[ItemOrcamentoResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ConverterOrcamentoResponse(BaseModel):
    orcamento: OrcamentoResponse
    venda: VendaResponse
    mensagem: str

    model_config = ConfigDict(from_attributes=True)


class DemoSegmentoInfoResponse(BaseModel):
    chave: str
    nome: str
    nome_fantasia: str
    descricao: str
    destaques: list[str] = Field(default_factory=list)
    qtd_produtos_base: int = 0
    qtd_servicos: int = 0

    model_config = ConfigDict(from_attributes=True)


class DemoContaStatusResponse(BaseModel):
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
    segmentos_disponiveis: list[DemoSegmentoInfoResponse] = Field(default_factory=list)
    senha_definida: str | None = None

    model_config = ConfigDict(from_attributes=True)


class ResetarDemoRequest(BaseModel):
    segmento: str = Field(
        default="MODA_VAREJO",
        pattern="^(MODA_VAREJO|ELETRONICOS|MERCADINHO|moda_varejo|eletronicos|mercadinho)$",
        description="Segmento comercial pré-carregado na conta demonstrativa.",
    )
    dias_validade: int = Field(default=7, ge=1, le=90, description="Validade da conta demo em dias (1 a 90).")
    email_acesso: EmailStr | None = Field(default=None, description="E-mail de acesso (opcional; padrão demo@estroque.com.br).")
    senha_acesso: str | None = Field(default=None, min_length=6, max_length=100, description="Senha de acesso (opcional).")


class AtualizarValidadeDemoRequest(BaseModel):
    dias_validade: int = Field(..., ge=0, le=90, description="Novo prazo em dias (0 encerra imediatamente).")








