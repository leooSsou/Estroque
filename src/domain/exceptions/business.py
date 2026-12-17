class DomainException(Exception):
    """
    Classe base para todas as exceções de negócio do domínio.
    """


class CnpjEmUsoException(DomainException):
    """
    Exceção lançada ao tentar cadastrar um Tenant com CNPJ já existente.
    """
    def __init__(self, cnpj: str) -> None:
        self.cnpj = cnpj
        super().__init__(f"O CNPJ '{cnpj}' já está cadastrado no sistema.")


class EmailEmUsoException(DomainException):
    """
    Exceção lançada ao tentar cadastrar um Usuário com e-mail já existente.
    """
    def __init__(self, email: str) -> None:
        self.email = email
        super().__init__(f"O e-mail '{email}' já está cadastrado no sistema.")


class CredenciaisInvalidasException(DomainException):
    """
    Exceção lançada quando a senha ou e-mail de login estão incorretos.
    """
    def __init__(self) -> None:
        super().__init__("Credenciais inválidas: e-mail ou senha incorretos.")


class TenantNaoEncontradoException(DomainException):
    """
    Exceção lançada quando o inquilino/Tenant não é encontrado.
    """
    def __init__(self, identifier: str) -> None:
        super().__init__(f"Tenant com identificador '{identifier}' não foi encontrado.")


class TenantSuspensoException(DomainException):
    """
    Exceção lançada quando um inquilino/Tenant está inativo ou suspenso.
    """
    def __init__(self, identifier: str = "") -> None:
        msg = f"Inquilino/Tenant '{identifier}' está suspenso ou inativo. Entre em contato com a administração." if identifier else "Inquilino/Tenant suspenso ou inativo. Entre em contato com a administração."
        super().__init__(msg)


class TenantDemoExpiradoException(DomainException):
    """
    Exceção lançada quando o período de demonstração de um Tenant demo expirou.
    """
    def __init__(self, identifier: str = "") -> None:
        msg = (
            f"O período de demonstração da conta '{identifier}' foi encerrado. Entre em contato com nossa equipe comercial para ativar seu plano."
            if identifier
            else "O período de demonstração foi encerrado. Entre em contato com nossa equipe comercial para ativar seu plano."
        )
        super().__init__(msg)


class LimitePlanoAtingidoException(DomainException):
    """
    Exceção lançada quando o limite de lojas ou usuários do plano é atingido.
    """
    def __init__(self, recurso: str, limite: int) -> None:
        self.recurso = recurso
        self.limite = limite
        super().__init__(f"Limite de {recurso} do plano atingido (máximo {limite}). Faça upgrade para continuar.")


class UsuarioNaoEncontradoException(DomainException):
    """
    Exceção lançada quando o Usuário não é encontrado.
    """
    def __init__(self, identifier: str) -> None:
        super().__init__(f"Usuário com identificador '{identifier}' não foi encontrado.")


class LojaNaoEncontradaException(DomainException):
    """
    Exceção lançada quando a busca por uma loja falha.
    """
    def __init__(self, identifier: str) -> None:
        super().__init__(f"Loja com identificador '{identifier}' não foi encontrada.")


class CnpjLojaEmUsoException(DomainException):
    """
    Exceção lançada quando há tentativa de cadastrar CNPJ duplicado na tabela de lojas.
    """
    def __init__(self, cnpj: str) -> None:
        self.cnpj = cnpj
        super().__init__(f"O CNPJ '{cnpj}' já está cadastrado em outra loja no sistema.")


class ProdutoNaoEncontradoException(DomainException):
    """
    Exceção lançada quando a busca por um produto falha.
    """
    def __init__(self, identifier: str) -> None:
        super().__init__(f"Produto com identificador '{identifier}' não foi encontrado.")


class SkuProdutoEmUsoException(DomainException):
    """
    Exceção lançada quando há tentativa de cadastrar SKU duplicado para o mesmo tenant.
    """
    def __init__(self, sku: str) -> None:
        self.sku = sku
        super().__init__(f"O SKU '{sku}' já está cadastrado em outro produto no sistema.")


class ClienteNaoEncontradoException(DomainException):
    """
    Exceção lançada quando a busca por um cliente falha.
    """
    def __init__(self, identifier: str) -> None:
        super().__init__(f"Cliente com identificador '{identifier}' não foi encontrado.")


class DocumentoClienteEmUsoException(DomainException):
    """
    Exceção lançada quando há tentativa de cadastrar documento (CPF/CNPJ) duplicado para o mesmo tenant.
    """
    def __init__(self, documento: str) -> None:
        self.documento = documento
        super().__init__(f"O documento '{documento}' já está cadastrado em outro cliente no sistema.")


class FornecedorNaoEncontradoException(DomainException):
    """
    Exceção lançada quando a busca por um fornecedor falha.
    """
    def __init__(self, identifier: str) -> None:
        super().__init__(f"Fornecedor com identificador '{identifier}' não foi encontrado.")


class CnpjFornecedorEmUsoException(DomainException):
    """
    Exceção lançada quando há tentativa de cadastrar CNPJ duplicado de fornecedor para o mesmo tenant.
    """
    def __init__(self, cnpj: str) -> None:
        self.cnpj = cnpj
        super().__init__(f"O CNPJ '{cnpj}' já está cadastrado em outro fornecedor no sistema.")


class EstoqueInsuficienteException(DomainException):
    """
    Exceção lançada quando a quantidade em estoque é insuficiente para realizar uma saída.
    """
    def __init__(self, produto_id: str, loja_id: str, disponivel: int, solicitado: int) -> None:
        self.produto_id = produto_id
        self.loja_id = loja_id
        self.disponivel = disponivel
        self.solicitado = solicitado
        super().__init__(
            f"Estoque insuficiente para o produto '{produto_id}' na loja '{loja_id}'. "
            f"Disponível: {disponivel}, Solicitado: {solicitado}."
        )


class TransferenciaNaoEncontradaException(DomainException):
    """
    Exceção lançada quando a busca por uma transferência de estoque falha.
    """
    def __init__(self, identifier: str) -> None:
        super().__init__(f"Transferência de estoque com identificador '{identifier}' não foi encontrada.")


class LimiteCreditoExcedidoException(DomainException):
    """
    Exceção lançada quando uma venda no crediário excede o limite de crédito do cliente.
    """
    def __init__(self, cliente_id: str, limite: float, saldo_atual: float, solicitado: float) -> None:
        self.cliente_id = cliente_id
        self.limite = limite
        self.saldo_atual = saldo_atual
        self.solicitado = solicitado
        super().__init__(
            f"Limite de crédito excedido para o cliente '{cliente_id}'. "
            f"Limite: {limite}, Saldo Devedor Atual: {saldo_atual}, Valor da Compra: {solicitado}."
        )





