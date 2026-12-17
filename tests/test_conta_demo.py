import random
from uuid import UUID

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from src.domain.constants.demo_catalogo import CATALOGO_SEGMENTOS_DEMO, DEFAULT_DEMO_SENHA
from src.domain.entities.cliente import Cliente
from src.domain.utils.validation import validar_cnpj
from src.infrastructure.database.models import UsuarioModel
from src.infrastructure.security.jwt_handler import criar_token_acesso


def _gerar_cnpj() -> str:
    n = [random.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]

    def calc_digito(fator_inicial: int, digitos: list[int]) -> int:
        soma = 0
        fator = fator_inicial
        for d in digitos:
            soma += d * fator
            fator -= 1
            if fator < 2:
                fator = 9
        resto = soma % 11
        return 0 if resto < 2 else 11 - resto

    d1 = calc_digito(5, n)
    d2 = calc_digito(6, n + [d1])
    return "".join(map(str, n + [d1, d2]))


@pytest.fixture
def superadmin_ctx(client: TestClient, db_session):
    prefix = random.randint(100000, 999999)
    email_admin = f"admin_demo_{prefix}@estroque.com"
    senha = "admin_password_123"

    res_reg = client.post(
        "/auth/register",
        json={
            "nome_fantasia": f"Plataforma Admin {prefix}",
            "razao_social": f"Plataforma Admin {prefix} Ltda",
            "cnpj": _gerar_cnpj(),
            "dono_nome": "Super Administrador",
            "dono_email": email_admin,
            "dono_senha": senha,
        },
    )
    assert res_reg.status_code == 201, res_reg.text
    tenant_admin_id = res_reg.json()["tenant_id"]
    admin_id = res_reg.json()["dono_id"]

    db_session.info["ignore_tenant_filter"] = True
    user_db = db_session.query(UsuarioModel).filter(UsuarioModel.id == UUID(admin_id)).first()
    user_db.role = "ADMIN_SAAS"
    db_session.commit()
    db_session.info.pop("ignore_tenant_filter", None)

    token = criar_token_acesso(sub=str(admin_id), tenant_id=str(tenant_admin_id), role="ADMIN_SAAS")
    return {
        "headers": {"Authorization": f"Bearer {token}"},
        "tenant_id": tenant_admin_id,
    }


@pytest.fixture
def cliente_comercial_ctx(client: TestClient):
    prefix = random.randint(100000, 999999)
    email = f"comercial_{prefix}@empresa.com"
    senha = "cliente_pass_123"

    res = client.post(
        "/auth/register",
        json={
            "nome_fantasia": f"Loja Comercial {prefix}",
            "razao_social": f"Empresa Comercial {prefix} Ltda",
            "cnpj": _gerar_cnpj(),
            "dono_nome": "Dono Comercial",
            "dono_email": email,
            "dono_senha": senha,
        },
    )
    assert res.status_code == 201, res.text
    login_res = client.post("/auth/login", json={"email": email, "senha": senha})
    assert login_res.status_code == 200
    return {
        "tenant_id": res.json()["tenant_id"],
        "headers": {"Authorization": f"Bearer {login_res.json()['access_token']}"},
    }


def test_catalogo_demo_documentos_validos():
    for seg in CATALOGO_SEGMENTOS_DEMO.values():
        assert len(seg["servicos"]) >= 3
        for forn in seg["fornecedores"]:
            assert validar_cnpj(forn["cnpj"]), f"CNPJ inválido no template: {forn['cnpj']}"
        for cli in seg["clientes"]:
            assert Cliente._validar_cpf(cli["documento"]), f"CPF inválido no template: {cli['documento']}"


def test_demo_rbac_e_status_inicial(client: TestClient, superadmin_ctx, cliente_comercial_ctx):
    assert client.get("/admin/demo").status_code == status.HTTP_401_UNAUTHORIZED
    assert client.post("/admin/demo/resetar", json={"segmento": "MODA_VAREJO", "dias_validade": 7}).status_code == status.HTTP_401_UNAUTHORIZED
    assert client.patch("/admin/demo/validade", json={"dias_validade": 7}).status_code == status.HTTP_401_UNAUTHORIZED

    dono_headers = cliente_comercial_ctx["headers"]
    assert client.get("/admin/demo", headers=dono_headers).status_code == status.HTTP_403_FORBIDDEN
    assert client.post("/admin/demo/resetar", json={"segmento": "MODA_VAREJO", "dias_validade": 7}, headers=dono_headers).status_code == status.HTTP_403_FORBIDDEN
    assert client.patch("/admin/demo/validade", json={"dias_validade": 7}, headers=dono_headers).status_code == status.HTTP_403_FORBIDDEN

    res = client.get("/admin/demo", headers=superadmin_ctx["headers"])
    assert res.status_code == status.HTTP_200_OK
    body = res.json()
    assert body["existe"] is False
    assert {s["chave"] for s in body["segmentos_disponiveis"]} == {"MODA_VAREJO", "ELETRONICOS", "MERCADINHO"}


def test_provisionar_e_resetar_todos_segmentos_com_servicos(
    client: TestClient,
    superadmin_ctx,
    cliente_comercial_ctx,
):
    admin_headers = superadmin_ctx["headers"]
    email_demo = f"demo_{random.randint(1000, 9999)}@estroque.com.br"

    for seg in ("MODA_VAREJO", "ELETRONICOS", "MERCADINHO"):
        res_reset = client.post(
            "/admin/demo/resetar",
            json={
                "segmento": seg,
                "dias_validade": 14,
                "email_acesso": email_demo,
                "senha_acesso": DEFAULT_DEMO_SENHA,
            },
            headers=admin_headers,
        )
        assert res_reset.status_code == status.HTTP_200_OK, res_reset.text
        data = res_reset.json()
        assert data["existe"] is True
        assert data["segmento"] == seg
        assert data["ativo"] is True
        assert data["expirada"] is False
        assert data["dias_restantes"] >= 13
        assert data["total_lojas"] == 2
        assert data["total_servicos"] >= 3
        assert data["total_produtos"] >= 10
        assert data["total_clientes"] == 5
        assert data["total_vendas"] == 7
        assert data["total_orcamentos"] == 3
        assert data["senha_definida"] == DEFAULT_DEMO_SENHA

        # Login do cliente na conta demo
        login_res = client.post("/auth/login", json={"email": email_demo, "senha": DEFAULT_DEMO_SENHA})
        assert login_res.status_code == status.HTTP_200_OK, login_res.text
        demo_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        me_res = client.get("/auth/me", headers=demo_headers)
        assert me_res.status_code == status.HTTP_200_OK
        me = me_res.json()
        assert me["is_demo"] is True
        assert me["demo_segmento"] == seg
        assert me["demo_dias_restantes"] >= 13

        # Catálogo contém produtos simples, grade e serviços
        prods_res = client.get("/produtos/", headers=demo_headers)
        assert prods_res.status_code == status.HTTP_200_OK
        prods = prods_res.json()
        assert any(p["sku"].startswith("SRV-") for p in prods)

        # Dashboard Analytics tem métricas populadas (inclusive ruptura/crítico)
        dash_res = client.get("/analytics/dashboard", headers=demo_headers)
        assert dash_res.status_code == status.HTTP_200_OK
        dash = dash_res.json()
        assert dash["faturamento_liquido"] > 0
        assert dash["ruptura_count"] >= 1
        assert dash["estoque_critico_count"] >= 1

        # Orçamentos pré-carregados (ABERTO, APROVADO, CONVERTIDO)
        orcs_res = client.get("/orcamentos", headers=demo_headers)
        assert orcs_res.status_code == status.HTTP_200_OK
        assert len(orcs_res.json()) == 3

        # Caixa já aberto na Matriz para o prospect testar o PDV imediatamente
        lojas_res = client.get("/lojas/", headers=demo_headers)
        assert lojas_res.status_code == status.HTTP_200_OK
        matriz_id = next(loja["id"] for loja in lojas_res.json() if "matriz" in loja["nome"].lower())
        caixa_res = client.get(f"/caixa/turno-atual?loja_id={matriz_id}", headers=demo_headers)
        assert caixa_res.status_code == status.HTTP_200_OK
        assert caixa_res.json()["aberto"] is True

    # Garante que o tenant comercial não foi afetado pelos resets
    res_comercial = client.get("/lojas/", headers=cliente_comercial_ctx["headers"])
    assert res_comercial.status_code == status.HTTP_200_OK


def test_expiracao_e_renovacao_conta_demo_preservando_dados(client: TestClient, superadmin_ctx):
    admin_headers = superadmin_ctx["headers"]
    email_demo = f"demo_exp_{random.randint(1000, 9999)}@estroque.com.br"

    res_reset = client.post(
        "/admin/demo/resetar",
        json={
            "segmento": "ELETRONICOS",
            "dias_validade": 7,
            "email_acesso": email_demo,
            "senha_acesso": DEFAULT_DEMO_SENHA,
        },
        headers=admin_headers,
    )
    assert res_reset.status_code == status.HTTP_200_OK

    login_res = client.post("/auth/login", json={"email": email_demo, "senha": DEFAULT_DEMO_SENHA})
    assert login_res.status_code == status.HTTP_200_OK
    demo_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Encerra imediatamente (dias_validade = 0)
    res_exp = client.patch("/admin/demo/validade", json={"dias_validade": 0}, headers=admin_headers)
    assert res_exp.status_code == status.HTTP_200_OK
    assert res_exp.json()["expirada"] is True
    assert res_exp.json()["dias_restantes"] == 0

    # Sessão existente deve ser bloqueada com 403
    assert client.get("/auth/me", headers=demo_headers).status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/produtos/", headers=demo_headers).status_code == status.HTTP_403_FORBIDDEN

    # Novo login também deve ser bloqueado com 403 e mensagem comercial
    login_bloq = client.post("/auth/login", json={"email": email_demo, "senha": DEFAULT_DEMO_SENHA})
    assert login_bloq.status_code == status.HTTP_403_FORBIDDEN
    assert "demonstração" in login_bloq.json()["detail"].lower()

    # Renova por 14 dias sem apagar dados
    res_ren = client.patch("/admin/demo/validade", json={"dias_validade": 14}, headers=admin_headers)
    assert res_ren.status_code == status.HTTP_200_OK
    assert res_ren.json()["expirada"] is False
    assert res_ren.json()["total_vendas"] == 7

    login_ok = client.post("/auth/login", json={"email": email_demo, "senha": DEFAULT_DEMO_SENHA})
    assert login_ok.status_code == status.HTTP_200_OK


def test_metricas_saas_excluem_demo_e_preservam_metadados(
    client: TestClient,
    superadmin_ctx,
    cliente_comercial_ctx,
):
    admin_headers = superadmin_ctx["headers"]

    dash_antes = client.get("/admin/dashboard", headers=admin_headers).json()

    res_reset = client.post(
        "/admin/demo/resetar",
        json={
            "segmento": "MERCADINHO",
            "dias_validade": 7,
            "email_acesso": f"demo_kpi_{random.randint(1000, 9999)}@estroque.com.br",
            "senha_acesso": DEFAULT_DEMO_SENHA,
        },
        headers=admin_headers,
    )
    assert res_reset.status_code == status.HTTP_200_OK
    demo_tenant_id = res_reset.json()["tenant_id"]

    dash_depois = client.get("/admin/dashboard", headers=admin_headers).json()
    assert dash_depois["tenants_demo"] == 1
    assert dash_depois["total_tenants"] == dash_antes["total_tenants"]
    assert dash_depois["total_lojas"] == dash_antes["total_lojas"]
    assert dash_depois["total_usuarios"] == dash_antes["total_usuarios"]
    assert dash_depois["mrr_estimado"] == dash_antes["mrr_estimado"]
    assert dash_depois["gmv_total"] == dash_antes["gmv_total"]
    assert dash_depois["total_vendas"] == dash_antes["total_vendas"]

    # Alterar status ou módulos não deve apagar os metadados is_demo / demo_segmento
    res_status = client.patch(
        f"/admin/tenants/{demo_tenant_id}/status",
        json={"ativo": False},
        headers=admin_headers,
    )
    assert res_status.status_code == status.HTTP_200_OK
    assert res_status.json()["is_demo"] is True
    assert res_status.json()["demo_segmento"] == "MERCADINHO"

    res_mod = client.patch(
        f"/admin/tenants/{demo_tenant_id}/modulos",
        json={"modulos": {"nfe": False}},
        headers=admin_headers,
    )
    assert res_mod.status_code == status.HTTP_200_OK

    res_demo = client.get("/admin/demo", headers=admin_headers)
    assert res_demo.status_code == status.HTTP_200_OK
    assert res_demo.json()["existe"] is True
    assert res_demo.json()["segmento"] == "MERCADINHO"


def test_abrir_fechar_reabrir_turno_caixa_na_mesma_loja(client: TestClient, superadmin_ctx):
    admin_headers = superadmin_ctx["headers"]
    email_demo = f"demo_caixa_{random.randint(1000, 9999)}@estroque.com.br"

    res_reset = client.post(
        "/admin/demo/resetar",
        json={
            "segmento": "MODA_VAREJO",
            "dias_validade": 7,
            "email_acesso": email_demo,
            "senha_acesso": DEFAULT_DEMO_SENHA,
        },
        headers=admin_headers,
    )
    assert res_reset.status_code == status.HTTP_200_OK

    login_res = client.post("/auth/login", json={"email": email_demo, "senha": DEFAULT_DEMO_SENHA})
    assert login_res.status_code == status.HTTP_200_OK
    demo_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    lojas = client.get("/lojas/", headers=demo_headers).json()
    assert len(lojas) == 2

    matriz_id = next(loja["id"] for loja in lojas if "matriz" in loja["nome"].lower())
    filial_id = next(loja["id"] for loja in lojas if loja["id"] != matriz_id)

    # 1. Fecha turno aberto na Matriz e reabre novo turno na mesma loja
    res_fechar = client.post(
        "/caixa/fechar",
        json={"loja_id": matriz_id, "saldo_informado": 200.0, "observacao": "Fechamento teste"},
        headers=demo_headers,
    )
    assert res_fechar.status_code == status.HTTP_200_OK

    res_reabrir = client.post(
        "/caixa/abrir",
        json={"loja_id": matriz_id, "fundo_inicial": 150.0},
        headers=demo_headers,
    )
    assert res_reabrir.status_code == status.HTTP_201_CREATED, res_reabrir.text
    assert res_reabrir.json()["aberto"] is True

    # 2. Tentar abrir segundo turno simultâneo na mesma loja deve retornar 400
    res_dup = client.post(
        "/caixa/abrir",
        json={"loja_id": matriz_id, "fundo_inicial": 50.0},
        headers=demo_headers,
    )
    assert res_dup.status_code == status.HTTP_400_BAD_REQUEST

    # 3. Fecha novamente e abre terceiro turno na Matriz (garante múltiplos fechados no histórico)
    assert (
        client.post(
            "/caixa/fechar",
            json={"loja_id": matriz_id, "saldo_informado": 150.0},
            headers=demo_headers,
        ).status_code
        == status.HTTP_200_OK
    )
    res_terceiro = client.post(
        "/caixa/abrir",
        json={"loja_id": matriz_id, "fundo_inicial": 300.0},
        headers=demo_headers,
    )
    assert res_terceiro.status_code == status.HTTP_201_CREATED, res_terceiro.text

    # 4. Filial já possui turno fechado no histórico -> abrir novo turno deve funcionar
    res_filial = client.post(
        "/caixa/abrir",
        json={"loja_id": filial_id, "fundo_inicial": 100.0},
        headers=demo_headers,
    )
    assert res_filial.status_code == status.HTTP_201_CREATED, res_filial.text
    assert res_filial.json()["aberto"] is True
