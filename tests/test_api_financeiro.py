import random
from datetime import datetime
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.infrastructure.database.models import UsuarioModel
from src.infrastructure.security.jwt_handler import criar_token_acesso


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


def registrar_e_autenticar(client: TestClient, prefix: str) -> tuple[str, str]:
    """Registra um tenant/dono e retorna o token de acesso e o ID do Tenant."""
    cnpj = gerar_cnpj_valido()
    res_reg = client.post("/auth/register", json={
        "nome_fantasia": f"{prefix} Rede",
        "razao_social": f"{prefix} Razao Social S/A",
        "cnpj": cnpj,
        "dono_nome": f"Dono {prefix}",
        "dono_email": f"{prefix.lower()}@email.com",
        "dono_senha": "senha_segura_123"
    })
    
    if res_reg.status_code != 201:
        print(f"\nREGISTRATION FAILED: {res_reg.status_code} - {res_reg.text}")
        raise ValueError(f"Registration failed: {res_reg.text}")

    tenant_id = res_reg.json()["tenant_id"]
    
    login = client.post("/auth/login", json={
        "email": f"{prefix.lower()}@email.com",
        "senha": "senha_segura_123"
    })
    return login.json()["access_token"], tenant_id


def test_registrar_despesa_sucesso(client: TestClient) -> None:
    token, _ = registrar_e_autenticar(client, "FinA")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Criar Loja
    res_loja = client.post("/lojas/", json={
        "nome": "Loja Matriz",
        "cnpj": gerar_cnpj_valido(),
        "endereco": "Av Paulista, 100"
    }, headers=headers)
    assert res_loja.status_code == 201
    loja_id = res_loja.json()["id"]

    # 2. Registrar Despesa
    res_despesa = client.post("/financeiro/despesas", json={
        "loja_id": loja_id,
        "valor": 450.00,
        "categoria": "Conta de Luz",
        "status_pagamento": "PAGO",
        "data_pagamento": datetime.utcnow().isoformat()
    }, headers=headers)

    assert res_despesa.status_code == 201
    despesa = res_despesa.json()
    assert despesa["tipo"] == "DESPESA"
    assert despesa["valor"] == 450.00
    assert despesa["categoria"] == "Conta de Luz"
    assert despesa["status_pagamento"] == "PAGO"


def test_listar_lancamentos_com_filtros(client: TestClient) -> None:
    token, _ = registrar_e_autenticar(client, "FinB")
    headers = {"Authorization": f"Bearer {token}"}

    res_loja = client.post("/lojas/", json={
        "nome": "Loja B1",
        "cnpj": gerar_cnpj_valido(),
        "endereco": "Rua das Flores, 50"
    }, headers=headers)
    loja_id = res_loja.json()["id"]

    # Registrar despesas
    client.post("/financeiro/despesas", json={
        "loja_id": loja_id,
        "valor": 120.00,
        "categoria": "Internet",
        "status_pagamento": "PAGO"
    }, headers=headers)

    client.post("/financeiro/despesas", json={
        "loja_id": loja_id,
        "valor": 2000.00,
        "categoria": "Aluguel",
        "status_pagamento": "PENDENTE"
    }, headers=headers)

    # Listar sem filtros
    res_list = client.get("/financeiro/lancamentos", headers=headers)
    assert res_list.status_code == 200
    assert len(res_list.json()) == 2

    # Filtrar por tipo
    res_tipo = client.get("/financeiro/lancamentos?tipo=DESPESA", headers=headers)
    assert len(res_tipo.json()) == 2

    # Filtrar por receita (deve estar vazia)
    res_receita = client.get("/financeiro/lancamentos?tipo=RECEITA", headers=headers)
    assert len(res_receita.json()) == 0


def test_integracao_caixa_vendas(client: TestClient) -> None:
    token, _ = registrar_e_autenticar(client, "FinC")
    headers = {"Authorization": f"Bearer {token}"}

    # Criar Loja
    res_loja = client.post("/lojas/", json={
        "nome": "Loja C1",
        "cnpj": gerar_cnpj_valido(),
        "endereco": "Av Brasil, 500"
    }, headers=headers)
    loja_id = res_loja.json()["id"]

    # Criar Produto
    res_prod = client.post("/produtos/", json={
        "nome": "Monitor Gamer",
        "sku": f"MON-{uuid4().hex[:4]}",
        "preco_custo": 800.0,
        "preco_venda": 1200.0,
        "markup": 0.5
    }, headers=headers)
    produto_id = res_prod.json()["id"]

    # Dar entrada no estoque
    client.post("/estoque/movimentar", json={
        "loja_id": loja_id,
        "produto_id": produto_id,
        "tipo": "ENTRADA",
        "quantidade": 10,
        "motivo": "Compra inicial"
    }, headers=headers)

    # Criar Cliente com CPF Válido ("12345678909")
    res_cli = client.post("/clientes/", json={
        "nome": "Carlos Silva",
        "email": "carlos@teste.com",
        "documento": "12345678909",
        "limite_credito": 5000.0
    }, headers=headers)
    assert res_cli.status_code == 201
    cliente_id = res_cli.json()["id"]

    # 1. Registrar Venda Administrativa à vista (PIX)
    res_venda_pix = client.post("/vendas", json={
        "loja_id": loja_id,
        "forma_pagamento": "PIX",
        "desconto": 200.0,
        "itens": [{"produto_id": produto_id, "quantidade": 1}]
    }, headers=headers)
    assert res_venda_pix.status_code == 201

    # Verificar se gerou RECEITA com status PAGO de R$ 1000.00
    res_caixa_1 = client.get(f"/financeiro/lancamentos?loja_id={loja_id}&tipo=RECEITA", headers=headers)
    assert len(res_caixa_1.json()) == 1
    receita_pix = res_caixa_1.json()[0]
    assert receita_pix["valor"] == 1000.00
    assert receita_pix["status_pagamento"] == "PAGO"
    assert receita_pix["categoria"] == "Venda de Produtos"

    # 2. Registrar Venda Administrativa em Crediário (Status PENDENTE)
    res_venda_cred = client.post("/vendas", json={
        "loja_id": loja_id,
        "cliente_id": cliente_id,
        "forma_pagamento": "CREDIARIO",
        "desconto": 0.0,
        "itens": [{"produto_id": produto_id, "quantidade": 2}]
    }, headers=headers)
    assert res_venda_cred.status_code == 201

    # Verificar se gerou uma nova RECEITA com status PENDENTE de R$ 2400.00
    res_caixa_2 = client.get(f"/financeiro/lancamentos?loja_id={loja_id}&tipo=RECEITA", headers=headers)
    assert len(res_caixa_2.json()) == 2
    # Filtrando para pegar a venda do crediário (valor 2400.00)
    receita_cred = [r for r in res_caixa_2.json() if r["valor"] == 2400.00][0]
    assert receita_cred["status_pagamento"] == "PENDENTE"


def test_financeiro_bola_gerente_lojas_diferentes(client: TestClient, db_session: Session) -> None:
    token_dono, tenant_id = registrar_e_autenticar(client, "BolaTenant")
    headers_dono = {"Authorization": f"Bearer {token_dono}"}

    # Criar Loja A e Loja B
    loja_a_id = client.post("/lojas/", json={
        "nome": "Loja A",
        "cnpj": gerar_cnpj_valido(),
        "endereco": "Rua A, 1"
    }, headers=headers_dono).json()["id"]

    loja_b_id = client.post("/lojas/", json={
        "nome": "Loja B",
        "cnpj": gerar_cnpj_valido(),
        "endereco": "Rua B, 2"
    }, headers=headers_dono).json()["id"]

    # Inserir Gerente da Loja A diretamente no DB com IDs convertidos para objetos UUID
    gerente_a = UsuarioModel(
        nome="Gerente Loja A",
        email="gerentea@bolatest.com",
        senha_hash="hash",
        role="GERENTE",
        tenant_id=UUID(tenant_id),
        loja_atribuida_id=UUID(loja_a_id)
    )
    db_session.add(gerente_a)
    db_session.commit()

    # Gerar token para o Gerente A
    token_gerente = criar_token_acesso(
        sub=str(gerente_a.id),
        tenant_id=str(tenant_id),
        role="GERENTE"
    )
    headers_gerente = {"Authorization": f"Bearer {token_gerente}"}

    # 1. Gerente A tenta registrar despesa para Loja B -> deve falhar (403)
    res_err = client.post("/financeiro/despesas", json={
        "loja_id": loja_b_id,
        "valor": 100.00,
        "categoria": "Suprimentos",
        "status_pagamento": "PAGO"
    }, headers=headers_gerente)
    assert res_err.status_code == 403

    # 2. Gerente A tenta listar lançamentos especificando Loja B -> deve falhar (403)
    res_err_list = client.get(f"/financeiro/lancamentos?loja_id={loja_b_id}", headers=headers_gerente)
    assert res_err_list.status_code == 403

    # 3. Gerente A lista lançamentos sem especificar loja -> deve retornar apenas lançamentos da Loja A
    # Registrar uma despesa na Loja A usando dono
    client.post("/financeiro/despesas", json={
        "loja_id": loja_a_id,
        "valor": 150.00,
        "categoria": "Papelaria Loja A",
        "status_pagamento": "PAGO"
    }, headers=headers_dono)

    # Registrar uma despesa na Loja B usando dono
    client.post("/financeiro/despesas", json={
        "loja_id": loja_b_id,
        "valor": 200.00,
        "categoria": "Manutenção Loja B",
        "status_pagamento": "PAGO"
    }, headers=headers_dono)

    # Gerente A busca todos os lançamentos
    res_list_gerente = client.get("/financeiro/lancamentos", headers=headers_gerente)
    assert res_list_gerente.status_code == 200
    lancamentos_vistos = res_list_gerente.json()
    
    # Gerente A deve ver apenas 1 lançamento (da Loja A)
    assert len(lancamentos_vistos) == 1
    assert lancamentos_vistos[0]["categoria"] == "Papelaria Loja A"
    assert lancamentos_vistos[0]["loja_id"] == loja_a_id


def test_quitar_lancamento_e_receber_crediario(client: TestClient) -> None:
    token, _ = registrar_e_autenticar(client, "FinQuitar")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Criar Loja
    res_loja = client.post("/lojas/", json={
        "nome": "Loja Quitar",
        "cnpj": gerar_cnpj_valido(),
        "endereco": "Rua Central, 10"
    }, headers=headers)
    assert res_loja.status_code == 201
    loja_id = res_loja.json()["id"]

    # 2. Registrar despesa PENDENTE e dar baixa (quitar)
    res_desp = client.post("/financeiro/despesas", json={
        "loja_id": loja_id,
        "valor": 850.0,
        "categoria": "Energia Elétrica",
        "status_pagamento": "PENDENTE"
    }, headers=headers)
    assert res_desp.status_code == 201
    lancamento_id = res_desp.json()["id"]
    assert res_desp.json()["status_pagamento"] == "PENDENTE"

    res_quitar = client.patch(f"/financeiro/lancamentos/{lancamento_id}/pagar", headers=headers)
    assert res_quitar.status_code == 200
    assert res_quitar.json()["status_pagamento"] == "PAGO"
    assert res_quitar.json()["data_pagamento"] is not None

    # Lançamento inexistente retorna 404
    res_404 = client.patch(f"/financeiro/lancamentos/{uuid4()}/pagar", headers=headers)
    assert res_404.status_code == 404

    # 3. Criar Cliente, Produto, Estoque e Venda no Crediário
    res_prod = client.post("/produtos/", json={
        "nome": "Cadeira Escritório",
        "sku": f"CAD-{uuid4().hex[:4]}",
        "preco_custo": 300.0,
        "preco_venda": 500.0,
        "markup": 0.66
    }, headers=headers)
    produto_id = res_prod.json()["id"]

    client.post("/estoque/movimentar", json={
        "loja_id": loja_id,
        "produto_id": produto_id,
        "tipo": "ENTRADA",
        "quantidade": 5,
        "motivo": "Estoque inicial"
    }, headers=headers)

    res_cli = client.post("/clientes/", json={
        "nome": "Fernanda Crediário",
        "email": "fernanda@crediario.com",
        "documento": "12345678909",
        "limite_credito": 2000.0
    }, headers=headers)
    assert res_cli.status_code == 201
    cliente_id = res_cli.json()["id"]

    res_venda = client.post("/vendas", json={
        "loja_id": loja_id,
        "cliente_id": cliente_id,
        "forma_pagamento": "CREDIARIO",
        "desconto": 0.0,
        "itens": [{"produto_id": produto_id, "quantidade": 2}]
    }, headers=headers)
    assert res_venda.status_code == 201

    # Verificar saldo devedor = 1000.0
    cli_apos_venda = client.get(f"/clientes/{cliente_id}", headers=headers).json()
    assert cli_apos_venda["saldo_devedor_crediario"] == 1000.0

    # 4. Receber pagamento parcial (R$ 400.00)
    res_rec_parcial = client.post(f"/clientes/{cliente_id}/receber-crediario", json={
        "loja_id": loja_id,
        "valor": 400.0
    }, headers=headers)
    assert res_rec_parcial.status_code == 200
    assert res_rec_parcial.json()["saldo_devedor_crediario"] == 600.0

    # Tentar receber valor maior que o saldo devedor restante (R$ 700 > R$ 600) -> 400
    res_rec_excesso = client.post(f"/clientes/{cliente_id}/receber-crediario", json={
        "loja_id": loja_id,
        "valor": 700.0
    }, headers=headers)
    assert res_rec_excesso.status_code == 400

    # 5. Receber restante (R$ 600.00)
    res_rec_total = client.post(f"/clientes/{cliente_id}/receber-crediario", json={
        "loja_id": loja_id,
        "valor": 600.0
    }, headers=headers)
    assert res_rec_total.status_code == 200
    assert res_rec_total.json()["saldo_devedor_crediario"] == 0.0

    # Verificar que os recebimentos geraram lançamentos RECEITA PAGO no financeiro
    res_lanc = client.get(f"/financeiro/lancamentos?loja_id={loja_id}&tipo=RECEITA", headers=headers)
    assert res_lanc.status_code == 200
    recebimentos = [
        x for x in res_lanc.json()
        if x["categoria"] == "Recebimento de Crediário" and x["status_pagamento"] == "PAGO"
    ]
    assert len(recebimentos) == 2


def test_receber_crediario_abate_pendente_sem_duplicar_e_preserva_credito_loja(client: TestClient) -> None:
    token, _ = registrar_e_autenticar(client, "FinCredSemDup")
    headers = {"Authorization": f"Bearer {token}"}

    res_loja = client.post("/lojas/", json={
        "nome": "Loja Sem Duplicacao",
        "cnpj": gerar_cnpj_valido(),
        "endereco": "Rua Direita, 42",
    }, headers=headers)
    assert res_loja.status_code == 201
    loja_id = res_loja.json()["id"]

    res_prod = client.post("/produtos/", json={
        "nome": "Mesa Escritório",
        "sku": f"MESA-{uuid4().hex[:4]}",
        "preco_custo": 250.0,
        "preco_venda": 500.0,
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
        "nome": "Lucas Crédito",
        "email": "lucas@credito.com",
        "documento": "12345678909",
        "limite_credito": 2000.0,
    }, headers=headers)
    assert res_cli.status_code == 201
    cliente_id = res_cli.json()["id"]

    # 1. Venda paga em PIX e devolvida como CREDITO_LOJA para gerar R$ 500 de vale-crédito
    res_venda_pix = client.post("/vendas", json={
        "loja_id": loja_id,
        "cliente_id": cliente_id,
        "forma_pagamento": "PIX",
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 1}],
    }, headers=headers)
    assert res_venda_pix.status_code == 201
    venda_pix = res_venda_pix.json()
    item_pix_id = venda_pix["itens"][0]["id"]

    res_dev = client.post(f"/vendas/{venda_pix['id']}/devolver", json={
        "tipo": "DEVOLUCAO",
        "tipo_resolucao": "CREDITO_LOJA",
        "motivo": "Troca por vale-crédito",
        "itens": [{"item_venda_id": item_pix_id, "quantidade": 1, "retornar_ao_estoque": True}],
    }, headers=headers)
    assert res_dev.status_code == 201
    assert client.get(f"/clientes/{cliente_id}", headers=headers).json()["credito_loja"] == 500.0

    # 2. Nova venda no crediário de R$ 1000.00
    res_venda_cred = client.post("/vendas", json={
        "loja_id": loja_id,
        "cliente_id": cliente_id,
        "forma_pagamento": "CREDIARIO",
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 2}],
    }, headers=headers)
    assert res_venda_cred.status_code == 201

    # 3. Recebimento parcial (R$ 400.00): abate pendente para 600.00 e preserva credito_loja
    res_rec_1 = client.post(f"/clientes/{cliente_id}/receber-crediario", json={
        "loja_id": loja_id,
        "valor": 400.0,
    }, headers=headers)
    assert res_rec_1.status_code == 200
    assert res_rec_1.json()["saldo_devedor_crediario"] == 600.0
    assert res_rec_1.json()["credito_loja"] == 500.0

    lancs_1 = client.get(f"/financeiro/lancamentos?loja_id={loja_id}&tipo=RECEITA", headers=headers).json()
    pendentes_1 = [x for x in lancs_1 if x["status_pagamento"] == "PENDENTE"]
    pagos_cred_1 = [x for x in lancs_1 if x["categoria"] == "Recebimento de Crediário" and x["status_pagamento"] == "PAGO"]
    assert len(pendentes_1) == 1
    assert pendentes_1[0]["valor"] == 600.0
    assert sum(x["valor"] for x in pagos_cred_1) == 400.0

    # 4. Recebimento restante (R$ 600.00): remove pendente zerado e mantém soma exata de R$ 1000.00
    res_rec_2 = client.post(f"/clientes/{cliente_id}/receber-crediario", json={
        "loja_id": loja_id,
        "valor": 600.0,
    }, headers=headers)
    assert res_rec_2.status_code == 200
    assert res_rec_2.json()["saldo_devedor_crediario"] == 0.0
    assert res_rec_2.json()["credito_loja"] == 500.0

    lancs_2 = client.get(f"/financeiro/lancamentos?loja_id={loja_id}&tipo=RECEITA", headers=headers).json()
    pendentes_2 = [x for x in lancs_2 if x["status_pagamento"] == "PENDENTE"]
    pagos_cred_2 = [x for x in lancs_2 if x["categoria"] == "Recebimento de Crediário" and x["status_pagamento"] == "PAGO"]
    assert len(pendentes_2) == 0
    assert sum(x["valor"] for x in pagos_cred_2) == 1000.0


def test_receber_crediario_isola_por_cliente_suporta_multiloja_e_bloqueia_baixa_manual(client: TestClient) -> None:
    token, _ = registrar_e_autenticar(client, "FinCredIsola")
    headers = {"Authorization": f"Bearer {token}"}

    res_l1 = client.post("/lojas/", json={
        "nome": "Loja Matriz Cred",
        "cnpj": gerar_cnpj_valido(),
        "endereco": "Rua Um, 10",
    }, headers=headers)
    assert res_l1.status_code == 201
    loja1_id = res_l1.json()["id"]

    res_l2 = client.post("/lojas/", json={
        "nome": "Loja Filial Cred",
        "cnpj": gerar_cnpj_valido(),
        "endereco": "Rua Dois, 20",
    }, headers=headers)
    assert res_l2.status_code == 201
    loja2_id = res_l2.json()["id"]

    res_prod = client.post("/produtos/", json={
        "nome": "Monitor 27",
        "sku": f"MON-{uuid4().hex[:4]}",
        "preco_custo": 400.0,
        "preco_venda": 800.0,
        "markup": 1.0,
    }, headers=headers)
    assert res_prod.status_code == 201
    prod_id = res_prod.json()["id"]

    client.post("/estoque/movimentar", json={
        "loja_id": loja1_id,
        "produto_id": prod_id,
        "tipo": "ENTRADA",
        "quantidade": 10,
        "motivo": "Estoque inicial",
    }, headers=headers)

    res_cli_a = client.post("/clientes/", json={
        "nome": "Cliente A",
        "email": "clientea@cred.com",
        "documento": "12345678909",
        "limite_credito": 2000.0,
    }, headers=headers)
    assert res_cli_a.status_code == 201
    cli_a_id = res_cli_a.json()["id"]

    res_cli_b = client.post("/clientes/", json={
        "nome": "Cliente B",
        "email": "clienteb@cred.com",
        "documento": "52998224725",
        "limite_credito": 2000.0,
    }, headers=headers)
    assert res_cli_b.status_code == 201
    cli_b_id = res_cli_b.json()["id"]

    # Ambos compram R$ 800 no crediário na Loja 1
    assert client.post("/vendas", json={
        "loja_id": loja1_id,
        "cliente_id": cli_a_id,
        "forma_pagamento": "CREDIARIO",
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 1}],
    }, headers=headers).status_code == 201

    assert client.post("/vendas", json={
        "loja_id": loja1_id,
        "cliente_id": cli_b_id,
        "forma_pagamento": "CREDIARIO",
        "desconto": 0.0,
        "itens": [{"produto_id": prod_id, "quantidade": 1}],
    }, headers=headers).status_code == 201

    # Cliente B quita seu crediário na Loja 2 -> deve remover apenas o pendente do Cliente B na Loja 1
    res_rec_b = client.post(f"/clientes/{cli_b_id}/receber-crediario", json={
        "loja_id": loja2_id,
        "valor": 800.0,
    }, headers=headers)
    assert res_rec_b.status_code == 200
    assert res_rec_b.json()["saldo_devedor_crediario"] == 0.0

    lancs_pos = client.get(f"/financeiro/lancamentos?loja_id={loja1_id}&tipo=RECEITA", headers=headers).json()
    pendentes_l1 = [x for x in lancs_pos if x["status_pagamento"] == "PENDENTE"]
    assert len(pendentes_l1) == 1
    assert pendentes_l1[0]["cliente_id"] == cli_a_id
    assert pendentes_l1[0]["valor"] == 800.0

    # Baixa manual do pendente de crediário via /financeiro/lancamentos/{id}/pagar deve ser bloqueada (400)
    res_quitar = client.patch(f"/financeiro/lancamentos/{pendentes_l1[0]['id']}/pagar", headers=headers)
    assert res_quitar.status_code == 400
    assert "recebimento do cliente" in res_quitar.json()["detail"]


