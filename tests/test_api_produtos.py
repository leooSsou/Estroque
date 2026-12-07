from fastapi.testclient import TestClient


def setup_tenant_autenticado(client: TestClient):
    """
    Registra um tenant e retorna o token de acesso.
    """
    client.post("/auth/register", json={
        "nome_fantasia": "Tech Import",
        "razao_social": "Tech Import Ltda",
        "cnpj": "45.997.418/0001-53",
        "dono_nome": "Proprietario Tech",
        "dono_email": "tech@email.com",
        "dono_senha": "senha_segura_123"
    })
    
    login = client.post("/auth/login", json={"email": "tech@email.com", "senha": "senha_segura_123"})
    return login.json()["access_token"]


def test_crud_produto_fluxo_completo(client: TestClient):
    token = setup_tenant_autenticado(client)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Criar Produto
    res_criar = client.post("/produtos/", json={
        "nome": "Mouse Gamer Pro",
        "sku": "MOUSE-GAMER-123",
        "preco_custo": 50.0,
        "preco_venda": 99.9,
        "markup": 1.0
    }, headers=headers)
    assert res_criar.status_code == 201
    produto = res_criar.json()
    assert produto["nome"] == "Mouse Gamer Pro"
    assert produto["sku"] == "MOUSE-GAMER-123"
    assert produto["preco_custo"] == 50.0
    assert produto["preco_venda"] == 99.9
    assert produto["markup"] == 1.0
    assert produto["ativo"] is True
    produto_id = produto["id"]

    # 2. Obter Produto
    res_obter = client.get(f"/produtos/{produto_id}", headers=headers)
    assert res_obter.status_code == 200
    assert res_obter.json()["nome"] == "Mouse Gamer Pro"

    # 3. Listar Produtos
    res_listar = client.get("/produtos/", headers=headers)
    assert res_listar.status_code == 200
    lista = res_listar.json()
    assert len(lista) >= 1
    assert any(p["id"] == produto_id for p in lista)

    # 4. Atualizar Produto
    res_atualizar = client.put(f"/produtos/{produto_id}", json={
        "nome": "Mouse Gamer Pro Max",
        "preco_custo": 55.0,
        "preco_venda": 110.0,
        "markup": 1.0,
        "ativo": False
    }, headers=headers)
    assert res_atualizar.status_code == 200
    produto_att = res_atualizar.json()
    assert produto_att["nome"] == "Mouse Gamer Pro Max"
    assert produto_att["preco_custo"] == 55.0
    assert produto_att["ativo"] is False


def test_criar_produto_sku_duplicado(client: TestClient):
    token = setup_tenant_autenticado(client)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Cria produto pela primeira vez
    res_criar1 = client.post("/produtos/", json={
        "nome": "Teclado Mecanico",
        "sku": "KB-MEC-456",
        "preco_custo": 120.0,
        "preco_venda": 240.0,
        "markup": 1.0
    }, headers=headers)
    assert res_criar1.status_code == 201

    # 2. Tenta criar outro com o mesmo SKU
    res_criar2 = client.post("/produtos/", json={
        "nome": "Teclado RGB",
        "sku": "KB-MEC-456",
        "preco_custo": 130.0,
        "preco_venda": 260.0,
        "markup": 1.0
    }, headers=headers)
    assert res_criar2.status_code == 400
    assert "sku" in res_criar2.json()["detail"].lower()


def test_criar_e_atualizar_produto_com_foto_opcional(client: TestClient):
    """
    Garante que produtos possam ser criados com ou sem foto (imagem_url)
    e que a foto possa ser atualizada via PUT.
    """
    token = setup_tenant_autenticado(client)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Cria produto COM foto (URL ou base64)
    res_com_foto = client.post("/produtos/", json={
        "nome": "Monitor Gamer 144Hz",
        "sku": "MON-144-FOTO",
        "preco_custo": 800.0,
        "preco_venda": 1300.0,
        "markup": 0.625,
        "imagem_url": "https://cdn.loja.com/produtos/monitor144.png"
    }, headers=headers)
    assert res_com_foto.status_code == 201
    prod_com_foto = res_com_foto.json()
    assert prod_com_foto["imagem_url"] == "https://cdn.loja.com/produtos/monitor144.png"
    prod_id = prod_com_foto["id"]

    # 2. Cria produto SEM foto (campo opcional)
    res_sem_foto = client.post("/produtos/", json={
        "nome": "Cabo HDMI 2.1",
        "sku": "CABO-HDMI-21",
        "preco_custo": 20.0,
        "preco_venda": 45.0,
        "markup": 1.25
    }, headers=headers)
    assert res_sem_foto.status_code == 201
    assert res_sem_foto.json()["imagem_url"] is None

    # 3. Atualiza a foto do produto
    res_att = client.put(f"/produtos/{prod_id}", json={
        "nome": "Monitor Gamer 144Hz IPS",
        "preco_custo": 800.0,
        "preco_venda": 1300.0,
        "markup": 0.625,
        "imagem_url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
        "ativo": True
    }, headers=headers)
    assert res_att.status_code == 200
    assert "data:image/png;base64," in res_att.json()["imagem_url"]


def test_auto_heal_schema_adiciona_colunas_faltantes_sqlite(tmp_path, monkeypatch):
    """
    Garante que auto_heal_schema() adicione colunas ausentes em bancos SQLite
    com schema defasado (ex: produtos.imagem_url e financeiro_lancamentos.cliente_id/venda_id).
    """
    from sqlalchemy import create_engine, text

    from src.infrastructure.database import session as db_session
    from src.infrastructure.web.main import auto_heal_schema

    db_file = tmp_path / "stale_schema.db"
    test_engine = create_engine(f"sqlite:///{db_file}")

    with test_engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE produtos ("
            "id CHAR(32) PRIMARY KEY, nome VARCHAR(150) NOT NULL, sku VARCHAR(50) NOT NULL, "
            "preco_custo FLOAT NOT NULL, preco_venda FLOAT NOT NULL, markup FLOAT NOT NULL, "
            "ativo BOOLEAN NOT NULL, tenant_id CHAR(32) NOT NULL)"
        ))
        conn.execute(text(
            "CREATE TABLE financeiro_lancamentos ("
            "id CHAR(32) PRIMARY KEY, loja_id CHAR(32) NOT NULL, tipo VARCHAR(10) NOT NULL, "
            "valor FLOAT NOT NULL, categoria VARCHAR(50) NOT NULL, status_pagamento VARCHAR(20) NOT NULL, "
            "data_lancamento DATETIME NOT NULL, data_pagamento DATETIME, tenant_id CHAR(32) NOT NULL)"
        ))

    monkeypatch.setattr(db_session, "engine", test_engine)
    auto_heal_schema()

    with test_engine.connect() as conn:
        prod_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(produtos)")).fetchall()}
        fin_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(financeiro_lancamentos)")).fetchall()}

    test_engine.dispose()

    assert {"codigo_barras", "imagem_url", "fornecedor_id", "produto_pai_id", "variacoes"}.issubset(prod_cols)
    assert {"cliente_id", "venda_id"}.issubset(fin_cols)


