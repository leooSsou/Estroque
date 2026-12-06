import random
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.infrastructure.database.models import TenantModel, UsuarioModel
from src.infrastructure.security.jwt_handler import criar_token_acesso


def gerar_cnpj_valido() -> str:
    """Gera um CNPJ matematicamente válido."""
    base = [random.randint(0, 9) for _ in range(12)]
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    r1 = sum(base[i] * pesos1[i] for i in range(12)) % 11
    base.append(0 if r1 < 2 else 11 - r1)
    pesos2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    r2 = sum(base[i] * pesos2[i] for i in range(13)) % 11
    base.append(0 if r2 < 2 else 11 - r2)
    return "".join(map(str, base))


def registrar_e_autenticar(client: TestClient, prefix: str) -> tuple[str, str]:
    res_reg = client.post(
        "/auth/register",
        json={
            "nome_fantasia": f"{prefix} Rede",
            "razao_social": f"{prefix} Razao Social S/A",
            "cnpj": gerar_cnpj_valido(),
            "dono_nome": f"Dono {prefix}",
            "dono_email": f"{prefix.lower()}@email.com",
            "dono_senha": "senha_segura_123",
        },
    )
    assert res_reg.status_code == 201, res_reg.text
    tenant_id = res_reg.json()["tenant_id"]

    login = client.post(
        "/auth/login",
        json={"email": f"{prefix.lower()}@email.com", "senha": "senha_segura_123"},
    )
    assert login.status_code == 200
    return login.json()["access_token"], tenant_id


def test_ciclo_completo_orcamento_e_conversao_venda(client: TestClient) -> None:
    token, _ = registrar_e_autenticar(client, "OrcCiclo")
    headers = {"Authorization": f"Bearer {token}"}

    loja_id = client.post(
        "/lojas/",
        json={"nome": "Loja Piscinas", "cnpj": gerar_cnpj_valido(), "endereco": "Av Mar, 100"},
        headers=headers,
    ).json()["id"]

    prod_id = client.post(
        "/produtos/",
        json={
            "nome": "Filtro Areia iGUi",
            "sku": f"FIL-{uuid4().hex[:4]}",
            "preco_custo": 400.0,
            "preco_venda": 800.0,
            "markup": 100.0,
        },
        headers=headers,
    ).json()["id"]

    client.post(
        "/estoque/movimentar",
        json={"loja_id": loja_id, "produto_id": prod_id, "tipo": "ENTRADA", "quantidade": 5, "motivo": "Inicial"},
        headers=headers,
    )

    # 1. Criar orçamento com item do catálogo + item/serviço avulso
    res_orc_1 = client.post(
        "/orcamentos",
        json={
            "loja_id": loja_id,
            "cliente_nome": "Carlos Piscinas",
            "cliente_telefone": "71999990000",
            "desconto": 50.0,
            "condicoes_pagamento": "50% entrada + 50% entrega",
            "observacoes": "Instalação em 5 dias",
            "itens": [
                {"produto_id": prod_id, "quantidade": 2},
                {"descricao": "Frete e Instalação", "quantidade": 1, "preco_unitario": 250.0},
            ],
        },
        headers=headers,
    )
    assert res_orc_1.status_code == 201, res_orc_1.text
    orc1 = res_orc_1.json()
    assert orc1["numero"] == 1
    assert orc1["status"] == "ABERTO"
    assert orc1["valor_bruto"] == 1850.0
    assert orc1["valor_total"] == 1800.0
    assert len(orc1["itens"]) == 2

    # Garante que orçamento NÃO alterou estoque nem financeiro
    saldos = client.get(f"/estoque/saldos?loja_id={loja_id}", headers=headers).json()
    assert saldos[0]["quantidade"] == 5
    lancs = client.get(f"/financeiro/lancamentos?loja_id={loja_id}", headers=headers).json()
    assert len(lancs) == 0

    # 2. Tentativa de converter com item avulso deve retornar 400 orientando vínculo
    res_conv_avulso = client.post(
        f"/orcamentos/{orc1['id']}/converter-venda",
        json={"forma_pagamento": "PIX"},
        headers=headers,
    )
    assert res_conv_avulso.status_code == 400
    assert "avulso" in res_conv_avulso.json()["detail"].lower()

    # 3. Edita orçamento deixando apenas item do catálogo e aprova
    res_edit = client.put(
        f"/orcamentos/{orc1['id']}",
        json={
            "cliente_nome": "Carlos Piscinas",
            "cliente_telefone": "71999990000",
            "desconto": 100.0,
            "itens": [{"produto_id": prod_id, "quantidade": 2}],
        },
        headers=headers,
    )
    assert res_edit.status_code == 200
    assert res_edit.json()["valor_bruto"] == 1600.0
    assert res_edit.json()["valor_total"] == 1500.0

    res_aprovar = client.patch(
        f"/orcamentos/{orc1['id']}/status",
        json={"status": "APROVADO"},
        headers=headers,
    )
    assert res_aprovar.status_code == 200
    assert res_aprovar.json()["status"] == "APROVADO"

    # 4. Converte em venda com Idempotency-Key
    idem_key = str(uuid4())
    res_conv = client.post(
        f"/orcamentos/{orc1['id']}/converter-venda",
        json={"forma_pagamento": "PIX"},
        headers={**headers, "Idempotency-Key": idem_key},
    )
    assert res_conv.status_code == 201, res_conv.text
    conv_data = res_conv.json()
    assert conv_data["orcamento"]["status"] == "CONVERTIDO"
    assert conv_data["orcamento"]["venda_id"] == conv_data["venda"]["id"]
    assert conv_data["venda"]["valor_total"] == 1500.0

    # Repetição idempotente retorna mesma resposta sem duplicar venda
    res_conv_idem = client.post(
        f"/orcamentos/{orc1['id']}/converter-venda",
        json={"forma_pagamento": "PIX"},
        headers={**headers, "Idempotency-Key": idem_key},
    )
    assert res_conv_idem.status_code == 201
    assert res_conv_idem.json()["venda"]["id"] == conv_data["venda"]["id"]

    # Segunda conversão com outra chave falha com 400
    res_conv_dup = client.post(
        f"/orcamentos/{orc1['id']}/converter-venda",
        json={"forma_pagamento": "PIX"},
        headers=headers,
    )
    assert res_conv_dup.status_code == 400

    # Estoque foi baixado (5 - 2 = 3) e receita foi lançada
    saldos_pos = client.get(f"/estoque/saldos?loja_id={loja_id}", headers=headers).json()
    assert saldos_pos[0]["quantidade"] == 3
    lancs_pos = client.get(f"/financeiro/lancamentos?loja_id={loja_id}&tipo=RECEITA", headers=headers).json()
    assert len(lancs_pos) == 1
    assert lancs_pos[0]["valor"] == 1500.0

    # 5. Segundo orçamento tem numeração sequencial #2 e pode ser cancelado
    res_orc_2 = client.post(
        "/orcamentos",
        json={
            "loja_id": loja_id,
            "cliente_nome": "Lead Segundo",
            "itens": [{"produto_id": prod_id, "quantidade": 1}],
        },
        headers=headers,
    )
    assert res_orc_2.status_code == 201
    orc2 = res_orc_2.json()
    assert orc2["numero"] == 2

    res_cancel = client.patch(
        f"/orcamentos/{orc2['id']}/status",
        json={"status": "CANCELADO"},
        headers=headers,
    )
    assert res_cancel.status_code == 200
    assert res_cancel.json()["status"] == "CANCELADO"

    # Orçamento cancelado não pode ser editado
    res_edit_canc = client.put(
        f"/orcamentos/{orc2['id']}",
        json={"cliente_nome": "Lead Segundo", "itens": [{"produto_id": prod_id, "quantidade": 1}]},
        headers=headers,
    )
    assert res_edit_canc.status_code == 400


def test_orcamento_isolamento_multi_tenant_bola_e_desconto_gerente(
    client: TestClient, db_session: Session
) -> None:
    token_a, tenant_a_id = registrar_e_autenticar(client, "OrcTenantA")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    token_b, tenant_b_id = registrar_e_autenticar(client, "OrcTenantB")
    headers_b = {"Authorization": f"Bearer {token_b}"}

    loja_a1 = client.post(
        "/lojas/",
        json={"nome": "Loja A1", "cnpj": gerar_cnpj_valido(), "endereco": "Rua A1"},
        headers=headers_a,
    ).json()["id"]
    loja_a2 = client.post(
        "/lojas/",
        json={"nome": "Loja A2", "cnpj": gerar_cnpj_valido(), "endereco": "Rua A2"},
        headers=headers_a,
    ).json()["id"]

    prod_a = client.post(
        "/produtos/",
        json={"nome": "Cloro 10kg", "sku": "CLO-10", "preco_custo": 50.0, "preco_venda": 100.0, "markup": 100.0},
        headers=headers_a,
    ).json()["id"]

    gerente = UsuarioModel(
        nome="Gerente A1",
        email="gerente_orc_a1@teste.com",
        senha_hash="hash",
        role="GERENTE",
        tenant_id=UUID(tenant_a_id),
        loja_atribuida_id=UUID(loja_a1),
    )
    db_session.add(gerente)
    db_session.commit()

    token_ger = criar_token_acesso(sub=str(gerente.id), tenant_id=tenant_a_id, role="GERENTE")
    headers_ger = {"Authorization": f"Bearer {token_ger}"}

    # 1. GERENTE não pode aplicar desconto > 30%
    res_desc_err = client.post(
        "/orcamentos",
        json={
            "loja_id": loja_a1,
            "cliente_nome": "Cliente Desconto",
            "desconto": 40.0,
            "itens": [{"produto_id": prod_a, "quantidade": 1}],
        },
        headers=headers_ger,
    )
    assert res_desc_err.status_code == 422

    # 2. GERENTE cria na sua loja com 20% desconto -> sucesso
    res_ok = client.post(
        "/orcamentos",
        json={
            "loja_id": loja_a1,
            "cliente_nome": "Cliente Loja A1",
            "desconto": 20.0,
            "itens": [{"produto_id": prod_a, "quantidade": 1}],
        },
        headers=headers_ger,
    )
    assert res_ok.status_code == 201
    orc_id = res_ok.json()["id"]

    # 3. BOLA: GERENTE não pode criar nem listar loja_a2
    assert (
        client.post(
            "/orcamentos",
            json={
                "loja_id": loja_a2,
                "cliente_nome": "Invasor",
                "itens": [{"produto_id": prod_a, "quantidade": 1}],
            },
            headers=headers_ger,
        ).status_code
        == 403
    )
    assert client.get(f"/orcamentos?loja_id={loja_a2}", headers=headers_ger).status_code == 403

    # 4. Multi-tenant: Tenant B não enxerga orçamento do Tenant A
    assert client.get(f"/orcamentos/{orc_id}", headers=headers_b).status_code == 404
    assert len(client.get("/orcamentos", headers=headers_b).json()) == 0

    # 5. Controle de plano: Tenant STARTER sem módulo 'orcamentos' recebe 403
    tenant_b = db_session.query(TenantModel).filter(TenantModel.id == UUID(tenant_b_id)).first()
    tenant_b.plano = "STARTER"
    db_session.commit()

    res_starter = client.get("/orcamentos", headers=headers_b)
    assert res_starter.status_code == 403
