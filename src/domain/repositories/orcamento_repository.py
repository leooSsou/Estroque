from abc import ABC, abstractmethod
from uuid import UUID

from src.domain.entities.orcamento import Orcamento


class OrcamentoRepository(ABC):
    """
    Contrato (Interface) para o repositório de orçamentos e propostas comerciais.
    """

    @abstractmethod
    def salvar(self, orcamento: Orcamento) -> Orcamento:
        """Persiste um novo orçamento ou atualiza um existente."""

    @abstractmethod
    def obter_por_id(self, id: UUID, tenant_id: UUID) -> Orcamento | None:
        """Obtém um orçamento pelo ID e tenant_id."""

    @abstractmethod
    def obter_por_id_com_lock(self, id: UUID, tenant_id: UUID) -> Orcamento | None:
        """Obtém um orçamento com lock pessimista para conversão atômica em venda."""

    @abstractmethod
    def listar_por_filtros(
        self,
        tenant_id: UUID,
        loja_id: UUID | None = None,
        status: str | None = None,
        cliente_id: UUID | None = None,
        busca: str | None = None,
    ) -> list[Orcamento]:
        """Lista os orçamentos aplicando filtros opcionais."""

    @abstractmethod
    def obter_proximo_numero(self, tenant_id: UUID) -> int:
        """Retorna o próximo número sequencial de orçamento para o tenant."""
