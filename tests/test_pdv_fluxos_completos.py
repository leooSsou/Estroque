import random
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

CNPJ_TENANT = "61.452.124/0001-00"
CNPJ_LOJA = "81.681.861/0001-84"


def gerar_cnpj_valido() -> str:
    """Gera um CNPJ matematicamente válido."""
    base = [random.randint(0, 9) for _ in range(12)]
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    s1 = sum(base[i] * pesos1[i] for i in range(12))
    r1 = s1 % 11
    d1 = 0 if r1 < 2 else 11 - r1
    base.append(d1)
    pesos2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    s2 = sum(base[i] * pesos2[i] for i in range(13))
    r2 = s2 % 11
    d2 = 0 if r2 < 2 else 11 - r2
    base.append(d2)
    return "".join(map(str, base))

def registrar_e_autenticar(client: TestClient, prefix: str, cnpj: str) -> str:
    res_reg = client.post("/auth/register", json={
        "nome_fantasia": f"{prefix} Rede",
        "razao_social": f"{prefix} Razao Social S/A",
        "cnpj": cnpj,
        "dono_nome": f"Dono {prefix}",
        "dono_email": f"{prefix.lower()}@email.com",
        "dono_senha": "senha_segura_123"
    })
    assert res_reg.status_code == 201, f"Falha no registro: {res_reg.text}"

    login = client.post("/auth/login", json={
        "email": f"{prefix.lower()}@email.com",
        "senha": "senha_segura_123"
    })
    assert login.status_code == 200, f"Falha no login: {login.text}"
    return login.json()["access_token"]


def test_fluxo_venda_e_estorno_com_devolucao_estoque(client: TestClient) -> None:
    token = registrar_e_autenticar(client, "PDVEstorno", CNPJ_TENANT)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Criar Loja
    res_loja = client.post("/lojas/", json={
        "nome": "Loja Centro PDV",
        "cnpj": CNPJ_LOJA,
        "endereco": "Rua das Flores, 123"
    }, headers=headers)
    loja_id = res_loja.json()["id"]

    # 2. Criar Produto
    res_prod = client.post("/produtos/", json={
        "nome": "Mouse Gamer Pro",
        "sku": "MOU-PRO-01",
        "preco_custo": 80.0,
        "preco_venda": 150.0,
        "markup": 87.5
    }, headers=headers)
    prod_id = res_prod.json()["id"]

    # 3. Adicionar Estoque (10 un)
    client.post("/estoque/movimentar", json={
        "loja_id": loja_id,
        "produto_id": prod_id,
        "tipo": "ENTRADA",
        "quantidade": 10,
        "motivo": "Estoque Inicial"
    }, headers=headers)

    # 4. Realizar Venda de 4 unidades
    res_venda = client.post("/vendas", json={
        "loja_id": loja_id,
        "forma_pagamento": "PIX",
        "desconto": 20.0,
        "itens": [{"produto_id": prod_id, "quantidade": 4}]
    }, headers=headers)
    assert res_venda.status_code == 201
    venda = res_venda.json()
    assert venda["status"] == "PAGO"
    assert venda["valor_total"] == 580.0  # (4 * 150) - 20 = 580
    venda_id = venda["id"]

    # 5. Verifica estoque debitado (10 - 4 = 6)
    res_saldos = client.get(f"/estoque/saldos?loja_id={loja_id}", headers=headers)
    saldo_atual = next(s["quantidade"] for s in res_saldos.json() if s["produto_id"] == prod_id)
    assert saldo_atual == 6

    # 6. Realizar Estorno da Venda
    res_estorno = client.post(f"/vendas/{venda_id}/estornar?motivo=Cliente+desistiu", headers=headers)
    assert res_estorno.status_code == 200, f"Falha estorno 1: {res_estorno.text}"
    venda_cancelada = res_estorno.json()
    assert venda_cancelada["status"] in ("CANCELADA", "CANCELADO")

    # 7. Verifica que o estoque foi restituído (6 + 4 = 10)
    res_saldos_pos = client.get(f"/estoque/saldos?loja_id={loja_id}", headers=headers)
    saldo_restituido = next(s["quantidade"] for s in res_saldos_pos.json() if s["produto_id"] == prod_id)
    assert saldo_restituido == 10

    # 8. Tentar estornar novamente deve falhar (400)
    res_duplicado = client.post(f"/vendas/{venda_id}/estornar", headers=headers)
    assert res_duplicado.status_code == 400


def test_fluxo_crediario_e_estorno_recompoem_limite(client: TestClient) -> None:
    token = registrar_e_autenticar(client, "CrediarioEstorno", "34.453.367/0001-82")
    headers = {"Authorization": f"Bearer {token}"}

    # Loja e Produto
    res_loja = client.post("/lojas/", json={
        "nome": "Loja Filial Sul",
        "cnpj": "09.218.022/0001-05",
        "endereco": "Av Central, 500"
    }, headers=headers)
    loja_id = res_loja.json()["id"]

    res_prod = client.post("/produtos/", json={
        "nome": "Cadeira Ergonomica",
        "sku": "CAD-ERGO-01",
        "preco_custo": 400.0,
        "preco_venda": 700.0,
        "markup": 75.0
    }, headers=headers)
    prod_id = res_prod.json()["id"]

    client.post("/estoque/movimentar", json={
        "loja_id": loja_id,
        "produto_id": prod_id,
        "tipo": "ENTRADA",
        "quantidade": 5,
        "motivo": "Estoque Inicial"
    }, headers=headers)

    # Cliente com Limite de R$ 1.500
    res_cli = client.post("/clientes/", json={
        "nome": "Marcos Silveira",
        "email": "marcos@teste.com",
        "documento": "52998224725",
        "limite_credito": 1500.0
    }, headers=headers)
    cli_id = res_cli.json()["id"]

    # Venda no Crediário: R$ 700
    res_venda = client.post("/vendas", json={
        "loja_id": loja_id,
        "cliente_id": cli_id,
        "forma_pagamento": "CREDIARIO",
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 1}]
    }, headers=headers)
    assert res_venda.status_code == 201
    venda_id = res_venda.json()["id"]

    # Saldo devedor deve ser 700
    res_cli_after = client.get("/clientes/", headers=headers)
    cli_data = next(c for c in res_cli_after.json() if c["id"] == cli_id)
    assert cli_data["saldo_devedor_crediario"] == 700.0

    # Estorno da Venda
    res_estorno = client.post(f"/vendas/{venda_id}/estornar", headers=headers)
    assert res_estorno.status_code == 200, f"Falha estorno 2: {res_estorno.text}"

    # Saldo devedor deve voltar a 0
    res_cli_revert = client.get("/clientes/", headers=headers)
    cli_revert = next(c for c in res_cli_revert.json() if c["id"] == cli_id)
    assert cli_revert["saldo_devedor_crediario"] == 0.0


def test_listar_vendas_com_filtro_periodo(client: TestClient) -> None:
    token = registrar_e_autenticar(client, "PeriodoVendas", "45.723.174/0001-10")
    headers = {"Authorization": f"Bearer {token}"}

    # Loja e Produto
    res_loja = client.post("/lojas/", json={
        "nome": "Loja Matriz Periodo",
        "cnpj": "52.843.729/0001-23",
        "endereco": "Rua Comercial, 100"
    }, headers=headers)
    loja_id = res_loja.json()["id"]

    res_prod = client.post("/produtos/", json={
        "nome": "Teclado Mecânico RGB",
        "sku": "TEC-RGB-01",
        "preco_custo": 120.0,
        "preco_venda": 250.0,
        "markup": 108.33
    }, headers=headers)
    prod_id = res_prod.json()["id"]

    # Estoque inicial
    client.post("/estoque/movimentar", json={
        "loja_id": loja_id,
        "produto_id": prod_id,
        "tipo": "ENTRADA",
        "quantidade": 5,
        "motivo": "Entrada de teste"
    }, headers=headers)

    # Realiza venda
    agora = datetime.now(timezone.utc)
    res_venda = client.post("/vendas", json={
        "loja_id": loja_id,
        "forma_pagamento": "DINHEIRO",
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 2}]
    }, headers=headers)
    assert res_venda.status_code == 201

    # 1. Filtro cobrindo o momento atual (deve retornar a venda)
    inicio = (agora - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S")
    fim = (agora + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S")
    res_com_filtro = client.get(f"/vendas?data_inicio={inicio}&data_fim={fim}", headers=headers)
    assert res_com_filtro.status_code == 200
    vendas = res_com_filtro.json()
    assert len(vendas) == 1
    assert vendas[0]["forma_pagamento"] == "DINHEIRO"

    # 2. Filtro no passado distante (não deve retornar nenhuma venda)
    passado_inicio = "2020-01-01T00:00:00"
    passado_fim = "2020-01-02T00:00:00"
    res_passado = client.get(f"/vendas?data_inicio={passado_inicio}&data_fim={passado_fim}", headers=headers)
    assert res_passado.status_code == 200
    assert len(res_passado.json()) == 0


def test_estorno_venda_preserva_e_devolve_credito_loja_e_abate_crediario(client: TestClient) -> None:
    token = registrar_e_autenticar(client, "EstornoCredLoja", gerar_cnpj_valido())
    headers = {"Authorization": f"Bearer {token}"}

    res_loja = client.post("/lojas/", json={
        "nome": "Loja Estorno Crédito",
        "cnpj": gerar_cnpj_valido(),
        "endereco": "Av Teste, 300",
    }, headers=headers)
    assert res_loja.status_code == 201
    loja_id = res_loja.json()["id"]

    res_prod = client.post("/produtos/", json={
        "nome": "Fone Studio",
        "sku": "FON-STD-01",
        "preco_custo": 50.0,
        "preco_venda": 100.0,
        "markup": 1.0,
    }, headers=headers)
    assert res_prod.status_code == 201
    prod_id = res_prod.json()["id"]

    client.post("/estoque/movimentar", json={
        "loja_id": loja_id,
        "produto_id": prod_id,
        "tipo": "ENTRADA",
        "quantidade": 10,
        "motivo": "Estoque inicial",
    }, headers=headers)

    res_cli = client.post("/clientes/", json={
        "nome": "Marina Vale",
        "email": "marina@vale.com",
        "documento": "52998224725",
        "limite_credito": 500.0,
    }, headers=headers)
    assert res_cli.status_code == 201
    cli_id = res_cli.json()["id"]

    # 1. Gera R$ 100.00 de credito_loja via devolução
    res_v1 = client.post("/vendas", json={
        "loja_id": loja_id,
        "cliente_id": cli_id,
        "forma_pagamento": "PIX",
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 1}],
    }, headers=headers)
    assert res_v1.status_code == 201
    v1 = res_v1.json()

    res_dev = client.post(f"/vendas/{v1['id']}/devolver", json={
        "tipo": "DEVOLUCAO",
        "tipo_resolucao": "CREDITO_LOJA",
        "motivo": "Devolução para vale-crédito",
        "itens": [{"item_venda_id": v1["itens"][0]["id"], "quantidade": 1, "retornar_ao_estoque": True}],
    }, headers=headers)
    assert res_dev.status_code == 201

    # 2. Venda split de R$ 300.00: R$ 60 CREDITO_LOJA + R$ 140 CREDIARIO + R$ 100 PIX
    res_v2 = client.post("/vendas", json={
        "loja_id": loja_id,
        "cliente_id": cli_id,
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 3}],
        "pagamentos": [
            {"forma_pagamento": "CREDITO_LOJA", "valor": 60.0},
            {"forma_pagamento": "CREDIARIO", "valor": 140.0},
            {"forma_pagamento": "PIX", "valor": 100.0},
        ],
    }, headers=headers)
    assert res_v2.status_code == 201
    v2_id = res_v2.json()["id"]

    cli_mid = client.get(f"/clientes/{cli_id}", headers=headers).json()
    assert cli_mid["credito_loja"] == 40.0
    assert cli_mid["saldo_devedor_crediario"] == 140.0

    # 3. Estorna venda split: credito_loja deve voltar para 100.0, crediário para 0.0,
    #    pendente de crediário abatido, e despesa de estorno igual apenas ao valor pago no caixa (100.0)
    res_estorno = client.post(f"/vendas/{v2_id}/estornar", headers=headers)
    assert res_estorno.status_code == 200

    cli_pos = client.get(f"/clientes/{cli_id}", headers=headers).json()
    assert cli_pos["credito_loja"] == 100.0
    assert cli_pos["saldo_devedor_crediario"] == 0.0

    lancs = client.get(f"/financeiro/lancamentos?loja_id={loja_id}", headers=headers).json()
    pendentes = [x for x in lancs if x["tipo"] == "RECEITA" and x["status_pagamento"] == "PENDENTE"]
    receitas_pagas = [x for x in lancs if x["tipo"] == "RECEITA" and x["status_pagamento"] == "PAGO"]
    estornos = [x for x in lancs if x["categoria"] == "Estorno de Venda PDV"]
    assert len(pendentes) == 0
    # Apenas os 2 pagamentos em PIX (R$ 100 da v1 + R$ 100 da v2 = R$ 200), sem receita fantasma de CREDITO_LOJA
    assert sum(x["valor"] for x in receitas_pagas) == 200.0
    assert len(estornos) == 1
    assert estornos[0]["valor"] == 100.0


def test_estorno_crediario_parcialmente_pago_e_bloqueio_pos_devolucao(client: TestClient) -> None:
    token = registrar_e_autenticar(client, "EstornoCredParcial", gerar_cnpj_valido())
    headers = {"Authorization": f"Bearer {token}"}

    res_loja = client.post("/lojas/", json={
        "nome": "Loja Cred Parcial",
        "cnpj": gerar_cnpj_valido(),
        "endereco": "Rua Central, 100",
    }, headers=headers)
    assert res_loja.status_code == 201
    loja_id = res_loja.json()["id"]

    res_prod = client.post("/produtos/", json={
        "nome": "Teclado Compacto",
        "sku": "TEC-CMP-01",
        "preco_custo": 50.0,
        "preco_venda": 100.0,
        "markup": 1.0,
    }, headers=headers)
    assert res_prod.status_code == 201
    prod_id = res_prod.json()["id"]

    client.post("/estoque/movimentar", json={
        "loja_id": loja_id,
        "produto_id": prod_id,
        "tipo": "ENTRADA",
        "quantidade": 10,
        "motivo": "Estoque inicial",
    }, headers=headers)

    res_cli = client.post("/clientes/", json={
        "nome": "Rafael Costa",
        "email": "rafael@costa.com",
        "documento": "12345678909",
        "limite_credito": 500.0,
    }, headers=headers)
    assert res_cli.status_code == 201
    cli_id = res_cli.json()["id"]

    # 1. Venda de R$ 100.00 no crediário
    res_v1 = client.post("/vendas", json={
        "loja_id": loja_id,
        "cliente_id": cli_id,
        "forma_pagamento": "CREDIARIO",
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 1}],
    }, headers=headers)
    assert res_v1.status_code == 201
    v1_id = res_v1.json()["id"]

    # 2. Cliente paga parcialmente R$ 60.00 (ficam R$ 40.00 pendentes)
    res_rec = client.post(f"/clientes/{cli_id}/receber-crediario", json={
        "loja_id": loja_id,
        "valor": 60.0,
    }, headers=headers)
    assert res_rec.status_code == 200
    assert res_rec.json()["saldo_devedor_crediario"] == 40.0

    # 3. Estorna venda v1: abate R$ 40.00 pendentes e gera despesa de estorno apenas dos R$ 60.00 pagos no caixa
    res_est = client.post(f"/vendas/{v1_id}/estornar", headers=headers)
    assert res_est.status_code == 200

    cli_pos = client.get(f"/clientes/{cli_id}", headers=headers).json()
    assert cli_pos["saldo_devedor_crediario"] == 0.0

    lancs = client.get(f"/financeiro/lancamentos?loja_id={loja_id}", headers=headers).json()
    pendentes = [x for x in lancs if x["tipo"] == "RECEITA" and x["status_pagamento"] == "PENDENTE"]
    estornos = [x for x in lancs if x["categoria"] == "Estorno de Venda PDV"]
    assert len(pendentes) == 0
    assert len(estornos) == 1
    assert estornos[0]["valor"] == 60.0

    # 4. Venda com devolução registrada (PARCIALMENTE_DEVOLVIDA) não pode ser estornada integralmente (400)
    res_v2 = client.post("/vendas", json={
        "loja_id": loja_id,
        "cliente_id": cli_id,
        "forma_pagamento": "PIX",
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 2}],
    }, headers=headers)
    assert res_v2.status_code == 201
    v2 = res_v2.json()

    res_dev = client.post(f"/vendas/{v2['id']}/devolver", json={
        "tipo": "DEVOLUCAO",
        "tipo_resolucao": "REEMBOLSO_CAIXA",
        "motivo": "Devolução parcial",
        "itens": [{"item_venda_id": v2["itens"][0]["id"], "quantidade": 1, "retornar_ao_estoque": True}],
    }, headers=headers)
    assert res_dev.status_code == 201

    res_est_bloqueado = client.post(f"/vendas/{v2['id']}/estornar", headers=headers)
    assert res_est_bloqueado.status_code == 400
    assert "já possui devolução registrada" in res_est_bloqueado.json()["detail"]


def test_estorno_crediario_duas_vendas_com_pagamento_parcial_mantem_paridade(client: TestClient) -> None:
    token = registrar_e_autenticar(client, "EstornoCredDuas", gerar_cnpj_valido())
    headers = {"Authorization": f"Bearer {token}"}

    res_loja = client.post("/lojas/", json={
        "nome": "Loja Cred Duas Vendas",
        "cnpj": gerar_cnpj_valido(),
        "endereco": "Rua Paridade, 200",
    }, headers=headers)
    assert res_loja.status_code == 201
    loja_id = res_loja.json()["id"]

    res_prod = client.post("/produtos/", json={
        "nome": "Webcam HD",
        "sku": "WEB-HD-01",
        "preco_custo": 50.0,
        "preco_venda": 100.0,
        "markup": 1.0,
    }, headers=headers)
    assert res_prod.status_code == 201
    prod_id = res_prod.json()["id"]

    client.post("/estoque/movimentar", json={
        "loja_id": loja_id,
        "produto_id": prod_id,
        "tipo": "ENTRADA",
        "quantidade": 10,
        "motivo": "Estoque inicial",
    }, headers=headers)

    res_cli = client.post("/clientes/", json={
        "nome": "Bruno Mendes",
        "email": "bruno@mendes.com",
        "documento": "52998224725",
        "limite_credito": 500.0,
    }, headers=headers)
    assert res_cli.status_code == 201
    cli_id = res_cli.json()["id"]

    # 1. Duas vendas de R$ 100.00 no crediário (dívida total = R$ 200.00)
    res_v1 = client.post("/vendas", json={
        "loja_id": loja_id,
        "cliente_id": cli_id,
        "forma_pagamento": "CREDIARIO",
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 1}],
    }, headers=headers)
    assert res_v1.status_code == 201
    v1_id = res_v1.json()["id"]

    res_v2 = client.post("/vendas", json={
        "loja_id": loja_id,
        "cliente_id": cli_id,
        "forma_pagamento": "CREDIARIO",
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 1}],
    }, headers=headers)
    assert res_v2.status_code == 201
    v2_id = res_v2.json()["id"]

    # 2. Cliente paga R$ 60.00 (saldo_devedor = 140; pendentes: v1=40, v2=100)
    res_rec = client.post(f"/clientes/{cli_id}/receber-crediario", json={
        "loja_id": loja_id,
        "valor": 60.0,
    }, headers=headers)
    assert res_rec.status_code == 200
    assert res_rec.json()["saldo_devedor_crediario"] == 140.0

    # 3. Estorna v1 (R$ 100.00): dívida cai para R$ 40.00 e pendentes devem somar exatamente R$ 40.00 (apenas v2)
    res_est = client.post(f"/vendas/{v1_id}/estornar", headers=headers)
    assert res_est.status_code == 200

    cli_pos = client.get(f"/clientes/{cli_id}", headers=headers).json()
    assert cli_pos["saldo_devedor_crediario"] == 40.0

    lancs = client.get(f"/financeiro/lancamentos?loja_id={loja_id}", headers=headers).json()
    pendentes = [x for x in lancs if x["tipo"] == "RECEITA" and x["status_pagamento"] == "PENDENTE"]
    estornos = [x for x in lancs if x["categoria"] == "Estorno de Venda PDV"]
    assert len(pendentes) == 1
    assert pendentes[0]["venda_id"] == v2_id
    assert pendentes[0]["valor"] == 40.0
    assert len(estornos) == 0


def test_estorno_crediario_v1_ja_quitada_abate_v2_do_mesmo_cliente(client: TestClient) -> None:
    token = registrar_e_autenticar(client, "EstornoCredQuitada", gerar_cnpj_valido())
    headers = {"Authorization": f"Bearer {token}"}

    res_loja = client.post("/lojas/", json={
        "nome": "Loja Cred Quitada",
        "cnpj": gerar_cnpj_valido(),
        "endereco": "Rua Quitada, 300",
    }, headers=headers)
    assert res_loja.status_code == 201
    loja_id = res_loja.json()["id"]

    res_prod = client.post("/produtos/", json={
        "nome": "Hub USB-C",
        "sku": "HUB-USBC-01",
        "preco_custo": 50.0,
        "preco_venda": 100.0,
        "markup": 1.0,
    }, headers=headers)
    assert res_prod.status_code == 201
    prod_id = res_prod.json()["id"]

    client.post("/estoque/movimentar", json={
        "loja_id": loja_id,
        "produto_id": prod_id,
        "tipo": "ENTRADA",
        "quantidade": 10,
        "motivo": "Estoque inicial",
    }, headers=headers)

    res_cli = client.post("/clientes/", json={
        "nome": "Camila Rocha",
        "email": "camila@rocha.com",
        "documento": "12345678909",
        "limite_credito": 500.0,
    }, headers=headers)
    assert res_cli.status_code == 201
    cli_id = res_cli.json()["id"]

    # 1. Duas vendas de R$ 100.00 no crediário (dívida total = R$ 200.00)
    res_v1 = client.post("/vendas", json={
        "loja_id": loja_id,
        "cliente_id": cli_id,
        "forma_pagamento": "CREDIARIO",
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 1}],
    }, headers=headers)
    assert res_v1.status_code == 201
    v1_id = res_v1.json()["id"]

    res_v2 = client.post("/vendas", json={
        "loja_id": loja_id,
        "cliente_id": cli_id,
        "forma_pagamento": "CREDIARIO",
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 1}],
    }, headers=headers)
    assert res_v2.status_code == 201

    # 2. Cliente paga R$ 100.00 -> remove pendente de v1, mantendo apenas v2 pendente (R$ 100.00)
    res_rec = client.post(f"/clientes/{cli_id}/receber-crediario", json={
        "loja_id": loja_id,
        "valor": 100.0,
    }, headers=headers)
    assert res_rec.status_code == 200
    assert res_rec.json()["saldo_devedor_crediario"] == 100.0

    # 3. Estorna v1 (R$ 100.00) -> saldo_devedor vai a 0.0 e pendente de v2 também é abatido a 0
    res_est = client.post(f"/vendas/{v1_id}/estornar", headers=headers)
    assert res_est.status_code == 200

    cli_pos = client.get(f"/clientes/{cli_id}", headers=headers).json()
    assert cli_pos["saldo_devedor_crediario"] == 0.0

    lancs = client.get(f"/financeiro/lancamentos?loja_id={loja_id}", headers=headers).json()
    pendentes = [x for x in lancs if x["tipo"] == "RECEITA" and x["status_pagamento"] == "PENDENTE"]
    estornos = [x for x in lancs if x["categoria"] == "Estorno de Venda PDV"]
    assert len(pendentes) == 0
    assert len(estornos) == 0


