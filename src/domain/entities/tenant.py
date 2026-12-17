import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.domain.constants.modulos import CATALOGO_MODULOS
from src.domain.utils.validation import validar_cnpj

PLANOS_PERMITIDOS = {"STARTER", "PRO", "ENTERPRISE"}
SEGMENTOS_DEMO_PERMITIDOS = {"MODA_VAREJO", "ELETRONICOS", "MERCADINHO"}


@dataclass(frozen=True)
class Tenant:
    """
    Entidade de domínio pura que representa uma empresa cliente do SaaS.
    """
    nome_fantasia: str
    razao_social: str
    cnpj: str | None = None
    id: UUID = field(default_factory=uuid4)
    data_cadastro: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    ativo: bool = True
    plano: str = "PRO"
    limite_lojas: int = 5
    limite_usuarios: int = 10
    modulos_customizados: dict[str, bool] = field(default_factory=dict)
    is_demo: bool = False
    demo_segmento: str | None = None
    demo_expira_em: datetime | None = None

    def __post_init__(self) -> None:
        # Validação de tipos iniciais
        if not isinstance(self.nome_fantasia, str) or not self.nome_fantasia.strip():
            raise ValueError("O nome fantasia deve ser uma string não vazia.")
            
        if not isinstance(self.razao_social, str) or not self.razao_social.strip():
            raise ValueError("A razão social deve ser uma string não vazia.")

        if self.cnpj is not None and str(self.cnpj).strip():
            if not isinstance(self.cnpj, str):
                raise ValueError("O CNPJ deve ser uma string.")
            cnpj_limpo = re.sub(r"\D", "", self.cnpj)
            if not cnpj_limpo:
                object.__setattr__(self, "cnpj", None)
            else:
                if not validar_cnpj(cnpj_limpo):
                    raise ValueError("CNPJ inválido.")
                object.__setattr__(self, "cnpj", cnpj_limpo)
        else:
            object.__setattr__(self, "cnpj", None)

        if not isinstance(self.ativo, bool):
            raise ValueError("O campo ativo deve ser um booleano.")

        if not isinstance(self.plano, str) or self.plano.upper() not in PLANOS_PERMITIDOS:
            raise ValueError(f"O plano deve ser um dos seguintes: {', '.join(sorted(PLANOS_PERMITIDOS))}.")
        object.__setattr__(self, "plano", self.plano.upper())

        if not isinstance(self.limite_lojas, int) or self.limite_lojas <= 0:
            raise ValueError("O limite de lojas deve ser um número inteiro positivo.")

        if not isinstance(self.limite_usuarios, int) or self.limite_usuarios <= 0:
            raise ValueError("O limite de usuários deve ser um número inteiro positivo.")

        if not isinstance(self.modulos_customizados, dict):
            raise ValueError("O campo modulos_customizados deve ser um dicionário.")

        for k, v in self.modulos_customizados.items():
            if k not in CATALOGO_MODULOS:
                raise ValueError(f"Módulo '{k}' inválido. Módulos válidos: {', '.join(sorted(CATALOGO_MODULOS.keys()))}.")
            if not isinstance(v, bool):
                raise ValueError(f"O valor para o módulo '{k}' deve ser um booleano.")

        if not isinstance(self.is_demo, bool):
            raise ValueError("O campo is_demo deve ser um booleano.")

        if self.demo_segmento is not None:
            if not isinstance(self.demo_segmento, str):
                raise ValueError("O segmento demo deve ser uma string.")
            seg_limpo = self.demo_segmento.strip().upper()
            if not seg_limpo:
                object.__setattr__(self, "demo_segmento", None)
            else:
                if seg_limpo not in SEGMENTOS_DEMO_PERMITIDOS:
                    raise ValueError(
                        f"Segmento demo inválido. Permitidos: {', '.join(sorted(SEGMENTOS_DEMO_PERMITIDOS))}."
                    )
                object.__setattr__(self, "demo_segmento", seg_limpo)

        if self.demo_expira_em is not None and not isinstance(self.demo_expira_em, datetime):
            raise ValueError("O campo demo_expira_em deve ser um datetime.")

    @property
    def is_demo_expirado(self) -> bool:
        if not self.is_demo or self.demo_expira_em is None:
            return False
        expira_utc = (
            self.demo_expira_em
            if self.demo_expira_em.tzinfo is not None
            else self.demo_expira_em.replace(tzinfo=timezone.utc)
        )
        return datetime.now(timezone.utc) >= expira_utc

    @property
    def dias_restantes_demo(self) -> int | None:
        if not self.is_demo or self.demo_expira_em is None:
            return None
        expira_utc = (
            self.demo_expira_em
            if self.demo_expira_em.tzinfo is not None
            else self.demo_expira_em.replace(tzinfo=timezone.utc)
        )
        restante = (expira_utc - datetime.now(timezone.utc)).total_seconds()
        if restante <= 0:
            return 0
        return math.ceil(restante / 86400)


