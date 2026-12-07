import random
from datetime import datetime, timedelta, timezone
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


def test_converter_orcamento_preserva_preco_negociado_e_split_payment(client: TestClient) -> None:
    """
    Garante que ao converter um orçamento em venda, o valor unitário negociado no orçamento
    seja preservado na venda (mesmo após alteração posterior no catálogo) e compatível com Split Payment.
    """
    token, _ = registrar_e_autenticar(client, "OrcPreco")
    headers = {"Authorization": f"Bearer {token}"}

    loja_id = client.post(
        "/lojas/",
        json={"nome": "Loja Preco", "cnpj": gerar_cnpj_valido(), "endereco": "Rua Preco, 1"},
        headers=headers,
    ).json()["id"]

    prod_id = client.post(
        "/produtos/",
        json={
            "nome": "Bomba Piscina 1CV",
            "sku": f"BMP-{uuid4().hex[:4]}",
            "preco_custo": 500.0,
            "preco_venda": 1000.0,
            "markup": 100.0,
        },
        headers=headers,
    ).json()["id"]

    client.post(
        "/estoque/movimentar",
        json={"loja_id": loja_id, "produto_id": prod_id, "tipo": "ENTRADA", "quantidade": 5, "motivo": "Inicial"},
        headers=headers,
    )

    # Cria orçamento com preço unitário negociado de R$ 850,00 (catálogo era R$ 1000,00) + R$ 50,00 de desconto -> R$ 1650,00
    res_orc = client.post(
        "/orcamentos",
        json={
            "loja_id": loja_id,
            "cliente_nome": "Cliente Preco Negociado",
            "desconto": 50.0,
            "itens": [{"produto_id": prod_id, "quantidade": 2, "preco_unitario": 850.0}],
        },
        headers=headers,
    )
    assert res_orc.status_code == 201, res_orc.text
    orc = res_orc.json()
    assert orc["valor_bruto"] == 1700.0
    assert orc["valor_total"] == 1650.0

    # Simula reajuste posterior no catálogo para R$ 1200,00 antes de o cliente fechar a proposta
    res_upd_prod = client.put(
        f"/produtos/{prod_id}",
        json={
            "nome": "Bomba Piscina 1CV",
            "preco_custo": 500.0,
            "preco_venda": 1200.0,
            "markup": 140.0,
            "ativo": True,
        },
        headers=headers,
    )
    assert res_upd_prod.status_code == 200

    # Converte usando Split Payment somando exatamente R$ 1650,00
    res_conv = client.post(
        f"/orcamentos/{orc['id']}/converter-venda",
        json={
            "pagamentos": [
                {"forma_pagamento": "PIX", "valor": 1000.0},
                {"forma_pagamento": "DINHEIRO", "valor": 650.0},
            ]
        },
        headers=headers,
    )
    assert res_conv.status_code == 201, res_conv.text
    conv = res_conv.json()
    assert conv["venda"]["valor_total"] == 1650.0
    assert conv["venda"]["itens"][0]["preco_unitario"] == 850.0
    assert conv["orcamento"]["valor_total"] == 1650.0


def test_gerente_bloqueado_burlar_desconto_30_por_cento_via_preco_unitario(
    client: TestClient, db_session: Session
) -> None:
    """
    Garante que o GERENTE não consiga burlar a trava de 30% de desconto reduzindo o preco_unitario
    no orçamento abaixo do preço de catálogo.
    """
    token_dono, tenant_id = registrar_e_autenticar(client, "OrcGerDesc")
    headers_dono = {"Authorization": f"Bearer {token_dono}"}

    loja_id = client.post(
        "/lojas/",
        json={"nome": "Loja Gerente", "cnpj": gerar_cnpj_valido(), "endereco": "Rua Ger, 1"},
        headers=headers_dono,
    ).json()["id"]

    prod_id = client.post(
        "/produtos/",
        json={
            "nome": "Aquecedor Solar",
            "sku": f"AQC-{uuid4().hex[:4]}",
            "preco_custo": 50.0,
            "preco_venda": 100.0,
            "markup": 100.0,
        },
        headers=headers_dono,
    ).json()["id"]

    gerente = UsuarioModel(
        nome="Gerente Orc",
        email="gerente_bypass_orc@teste.com",
        senha_hash="hash",
        role="GERENTE",
        tenant_id=UUID(tenant_id),
        loja_atribuida_id=UUID(loja_id),
    )
    db_session.add(gerente)
    db_session.commit()

    token_ger = criar_token_acesso(sub=str(gerente.id), tenant_id=tenant_id, role="GERENTE")
    headers_ger = {"Authorization": f"Bearer {token_ger}"}

    # Tenta criar com preco_unitario=60.0 (40% abaixo do catálogo R$ 100,00) -> deve bloquear com 422
    res_preco_baixo = client.post(
        "/orcamentos",
        json={
            "loja_id": loja_id,
            "cliente_nome": "Tentativa Bypass Preco",
            "desconto": 0.0,
            "itens": [{"produto_id": prod_id, "quantidade": 1, "preco_unitario": 60.0}],
        },
        headers=headers_ger,
    )
    assert res_preco_baixo.status_code == 422

    # Tenta combinar preco_unitario=80.0 (20% abaixo) + desconto=15.0 (total 35% abaixo do catálogo) -> deve bloquear com 422
    res_combinado = client.post(
        "/orcamentos",
        json={
            "loja_id": loja_id,
            "cliente_nome": "Tentativa Bypass Combinado",
            "desconto": 15.0,
            "itens": [{"produto_id": prod_id, "quantidade": 1, "preco_unitario": 80.0}],
        },
        headers=headers_ger,
    )
    assert res_combinado.status_code == 422


def test_converter_orcamento_bloqueia_cliente_id_cross_tenant_ou_inexistente_no_pix(client: TestClient) -> None:
    """
    Garante que ao converter orçamento pagando à vista (PIX), informar um cliente_id
    inexistente ou de outro tenant retorne 404 (BOLA) sem converter o orçamento.
    """
    token_a, _ = registrar_e_autenticar(client, "OrcBolaA")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    token_b, _ = registrar_e_autenticar(client, "OrcBolaB")
    headers_b = {"Authorization": f"Bearer {token_b}"}

    loja_a = client.post(
        "/lojas/",
        json={"nome": "Loja BOLA A", "cnpj": gerar_cnpj_valido(), "endereco": "Rua A"},
        headers=headers_a,
    ).json()["id"]

    prod_a = client.post(
        "/produtos/",
        json={"nome": "Produto BOLA", "sku": f"BOL-{uuid4().hex[:4]}", "preco_custo": 10.0, "preco_venda": 50.0, "markup": 400.0},
        headers=headers_a,
    ).json()["id"]

    client.post(
        "/estoque/movimentar",
        json={"loja_id": loja_a, "produto_id": prod_a, "tipo": "ENTRADA", "quantidade": 5, "motivo": "Inicial"},
        headers=headers_a,
    )

    cliente_b = client.post(
        "/clientes/",
        json={"nome": "Cliente Tenant B", "email": "cli_b_orc@teste.com", "documento": "52998224725"},
        headers=headers_b,
    ).json()["id"]

    orc_a = client.post(
        "/orcamentos",
        json={
            "loja_id": loja_a,
            "cliente_nome": "Lead A",
            "itens": [{"produto_id": prod_a, "quantidade": 1}],
        },
        headers=headers_a,
    ).json()

    # Tenta converter passando cliente_id de outro tenant (BOLA)
    res_cross = client.post(
        f"/orcamentos/{orc_a['id']}/converter-venda",
        json={"forma_pagamento": "PIX", "cliente_id": cliente_b},
        headers=headers_a,
    )
    assert res_cross.status_code == 404

    # Tenta converter passando UUID inexistente
    res_inexistente = client.post(
        f"/orcamentos/{orc_a['id']}/converter-venda",
        json={"forma_pagamento": "PIX", "cliente_id": str(uuid4())},
        headers=headers_a,
    )
    assert res_inexistente.status_code == 404

    # Orçamento deve continuar ABERTO e estoque intacto
    orc_atual = client.get(f"/orcamentos/{orc_a['id']}", headers=headers_a).json()
    assert orc_atual["status"] == "ABERTO"
    assert orc_atual["venda_id"] is None
    saldos = client.get(f"/estoque/saldos?loja_id={loja_a}", headers=headers_a).json()
    assert saldos[0]["quantidade"] == 5


def test_orcamento_seguranca_gerente_sem_loja_e_idempotencia_por_loja(
    client: TestClient, db_session: Session
) -> None:
    """
    Garante:
    1) GERENTE sem loja_atribuida_id recebe 403 ao listar /orcamentos;
    2) GERENTE de outra loja não consegue ler cache de Idempotency-Key da loja alheia;
    3) Busca numérica grande (telefone > int32) não causa crash e encontra por telefone;
    4) status_filtro inválido e quantidade > int32 retornam 422.
    """
    token_dono, tenant_id = registrar_e_autenticar(client, "OrcSecLoja")
    headers_dono = {"Authorization": f"Bearer {token_dono}"}

    loja_1 = client.post(
        "/lojas/",
        json={"nome": "Loja Sec 1", "cnpj": gerar_cnpj_valido(), "endereco": "Rua 1"},
        headers=headers_dono,
    ).json()["id"]
    loja_2 = client.post(
        "/lojas/",
        json={"nome": "Loja Sec 2", "cnpj": gerar_cnpj_valido(), "endereco": "Rua 2"},
        headers=headers_dono,
    ).json()["id"]

    prod_id = client.post(
        "/produtos/",
        json={"nome": "Filtro Sec", "sku": f"FSEC-{uuid4().hex[:4]}", "preco_custo": 10.0, "preco_venda": 50.0, "markup": 400.0},
        headers=headers_dono,
    ).json()["id"]

    client.post(
        "/estoque/movimentar",
        json={"loja_id": loja_1, "produto_id": prod_id, "tipo": "ENTRADA", "quantidade": 5, "motivo": "Inicial"},
        headers=headers_dono,
    )

    orc = client.post(
        "/orcamentos",
        json={
            "loja_id": loja_1,
            "cliente_nome": "Cliente Tel Longo",
            "cliente_telefone": "71999999999",
            "itens": [{"produto_id": prod_id, "quantidade": 1}],
        },
        headers=headers_dono,
    ).json()

    # Busca por telefone (> int32) e validação de status/quantidade
    res_tel = client.get("/orcamentos?busca=71999999999", headers=headers_dono)
    assert res_tel.status_code == 200
    assert len(res_tel.json()) == 1
    assert res_tel.json()[0]["id"] == orc["id"]

    assert client.get("/orcamentos?status_filtro=INVALIDO", headers=headers_dono).status_code == 422
    assert (
        client.post(
            "/orcamentos",
            json={
                "loja_id": loja_1,
                "cliente_nome": "Overflow",
                "itens": [{"descricao": "Item", "quantidade": 10**12, "preco_unitario": 10.0}],
            },
            headers=headers_dono,
        ).status_code
        == 422
    )

    ger_loja_2 = UsuarioModel(
        nome="Gerente Loja 2",
        email="ger_loja2_orc@teste.com",
        senha_hash="hash",
        role="GERENTE",
        tenant_id=UUID(tenant_id),
        loja_atribuida_id=UUID(loja_2),
    )
    db_session.add(ger_loja_2)
    db_session.commit()

    tok_loja_2 = criar_token_acesso(sub=str(ger_loja_2.id), tenant_id=tenant_id, role="GERENTE")

    # 1) GERENTE sem loja atribuída (defesa em profundidade) recebe 403 ao listar /orcamentos
    from types import SimpleNamespace

    from fastapi import HTTPException

    from src.infrastructure.web.orcamentos import listar_orcamentos

    gerente_sem_loja_stub = SimpleNamespace(
        id=uuid4(),
        tenant_id=UUID(tenant_id),
        role="GERENTE",
        loja_atribuida_id=None,
    )
    try:
        listar_orcamentos(db=db_session, current_user=gerente_sem_loja_stub)  # type: ignore[arg-type]
        raise AssertionError("Deveria ter lançado HTTPException 403")
    except HTTPException as exc:
        assert exc.status_code == 403

    # GERENTE da Loja 2 não vê orçamento da Loja 1 na listagem
    res_list_l2 = client.get("/orcamentos", headers={"Authorization": f"Bearer {tok_loja_2}"})
    assert res_list_l2.status_code == 200
    assert len(res_list_l2.json()) == 0

    # 2) DONO converte com Idempotency-Key; GERENTE da Loja 2 não pode ler cache via replay
    idem = str(uuid4())
    res_conv = client.post(
        f"/orcamentos/{orc['id']}/converter-venda",
        json={"forma_pagamento": "PIX"},
        headers={**headers_dono, "Idempotency-Key": idem},
    )
    assert res_conv.status_code == 201

    res_replay_l2 = client.post(
        f"/orcamentos/{orc['id']}/converter-venda",
        json={"forma_pagamento": "PIX"},
        headers={"Authorization": f"Bearer {tok_loja_2}", "Idempotency-Key": idem},
    )
    assert res_replay_l2.status_code == 403


def test_orcamento_validade_limpeza_reprovacao_ao_editar_e_desconto_total(client: TestClient) -> None:
    """
    Garante:
    1) Editar orçamento APROVADO retorna o status para ABERTO e enviar validade_em=null limpa a validade;
    2) Converter orçamento com validade expirada retorna 400;
    3) Converter orçamento com 100% de desconto (valor_total=0) funciona sem falhar no financeiro.
    """
    token, _ = registrar_e_autenticar(client, "OrcEdge")
    headers = {"Authorization": f"Bearer {token}"}

    loja_id = client.post(
        "/lojas/",
        json={"nome": "Loja Edge", "cnpj": gerar_cnpj_valido(), "endereco": "Rua Edge"},
        headers=headers,
    ).json()["id"]

    prod_id = client.post(
        "/produtos/",
        json={"nome": "Brinde Edge", "sku": f"BRD-{uuid4().hex[:4]}", "preco_custo": 5.0, "preco_venda": 20.0, "markup": 300.0},
        headers=headers,
    ).json()["id"]

    client.post(
        "/estoque/movimentar",
        json={"loja_id": loja_id, "produto_id": prod_id, "tipo": "ENTRADA", "quantidade": 5, "motivo": "Inicial"},
        headers=headers,
    )

    orc = client.post(
        "/orcamentos",
        json={
            "loja_id": loja_id,
            "cliente_nome": "Cliente Edge",
            "validade_em": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
            "itens": [{"produto_id": prod_id, "quantidade": 1}],
        },
        headers=headers,
    ).json()

    assert client.patch(f"/orcamentos/{orc['id']}/status", json={"status": "APROVADO"}, headers=headers).status_code == 200

    # Editar orçamento APROVADO com validade_em=None deve voltar para ABERTO e limpar validade_em
    res_edit = client.put(
        f"/orcamentos/{orc['id']}",
        json={
            "cliente_nome": "Cliente Edge",
            "desconto": 20.0,
            "validade_em": None,
            "itens": [{"produto_id": prod_id, "quantidade": 1}],
        },
        headers=headers,
    )
    assert res_edit.status_code == 200
    edit_data = res_edit.json()
    assert edit_data["status"] == "ABERTO"
    assert edit_data["validade_em"] is None
    assert edit_data["valor_total"] == 0.0

    # Converte orçamento com 100% de desconto (valor_total == 0)
    res_zero = client.post(
        f"/orcamentos/{orc['id']}/converter-venda",
        json={"forma_pagamento": "DINHEIRO"},
        headers=headers,
    )
    assert res_zero.status_code == 201, res_zero.text
    assert res_zero.json()["venda"]["valor_total"] == 0.0
    assert len(client.get(f"/financeiro/lancamentos?loja_id={loja_id}", headers=headers).json()) == 0

    # Orçamento vencido não pode ser convertido
    orc_vencido = client.post(
        "/orcamentos",
        json={
            "loja_id": loja_id,
            "cliente_nome": "Cliente Vencido",
            "validade_em": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
            "itens": [{"produto_id": prod_id, "quantidade": 1}],
        },
        headers=headers,
    ).json()

    res_venc = client.post(
        f"/orcamentos/{orc_vencido['id']}/converter-venda",
        json={"forma_pagamento": "PIX"},
        headers=headers,
    )
    assert res_venc.status_code == 400
    assert "vencido" in res_venc.json()["detail"].lower()
