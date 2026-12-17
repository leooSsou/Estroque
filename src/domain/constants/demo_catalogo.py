"""
Catálogos e templates para a Conta Demonstrativa compartilhada do Estroque.
Todos os segmentos incluem produtos simples, produtos com grade/variações
e itens de Prestação de Serviços pré-cadastrados.
"""
from typing import Any

DEFAULT_DEMO_EMAIL = "demo@estroque.com.br"
DEFAULT_DEMO_GERENTE_EMAIL = "gerente.demo@estroque.com.br"
DEFAULT_DEMO_SENHA = "Demo@1234"
DEMO_RAZAO_SOCIAL = "Estroque Ambiente Demonstrativo Ltda"


def _calc_markup(preco_custo: float, preco_venda: float) -> float:
    if preco_custo <= 0:
        return 100.0
    return round(((preco_venda / preco_custo) - 1.0) * 100.0, 2)


def _item_simples(
    nome: str,
    sku: str,
    preco_custo: float,
    preco_venda: float,
    codigo_barras: str,
    fornecedor_idx: int = 0,
) -> dict[str, Any]:
    return {
        "nome": nome,
        "sku": sku,
        "preco_custo": preco_custo,
        "preco_venda": preco_venda,
        "markup": _calc_markup(preco_custo, preco_venda),
        "codigo_barras": codigo_barras,
        "fornecedor_idx": fornecedor_idx,
    }


def _item_servico(
    nome: str,
    sku: str,
    preco_custo: float,
    preco_venda: float,
) -> dict[str, Any]:
    return {
        "nome": nome,
        "sku": sku,
        "preco_custo": preco_custo,
        "preco_venda": preco_venda,
        "markup": _calc_markup(preco_custo, preco_venda),
    }


CATALOGO_SEGMENTOS_DEMO: dict[str, dict[str, Any]] = {
    "MODA_VAREJO": {
        "chave": "MODA_VAREJO",
        "nome": "Moda, Calçados & Serviços",
        "nome_fantasia": "Atelier & Moda Demo",
        "descricao": "Boutique multiloja com grade de tamanhos/cores, estoque crítico e serviços de costura e personalização.",
        "destaques": [
            "Grade de Tamanho & Cor",
            "Prestação de Serviços (Bainha, Consultoria e Presente)",
            "Orçamentos e Crediário",
        ],
        "lojas": [
            {
                "nome": "Matriz Centro - Moda & Estilo",
                "endereco": "Av. Paulista, 1450 - Bela Vista, São Paulo/SP",
            },
            {
                "nome": "Filial Shopping Sul",
                "endereco": "Av. das Nações, 3200 - Loja 42, São Paulo/SP",
            },
        ],
        "fornecedores": [
            {
                "nome_fantasia": "Confecções Atlântico",
                "razao_social": "Confecções Atlântico Têxtil Ltda",
                "cnpj": "11223340000106",
            },
            {
                "nome_fantasia": "Calçados Brisa Sul",
                "razao_social": "Brisa Sul Indústria de Calçados S.A.",
                "cnpj": "11223341000142",
            },
        ],
        "clientes": [
            {
                "nome": "Mariana Costa",
                "email": "mariana.costa@cliente-demo.com.br",
                "documento": "12345678062",
                "limite_credito": 1500.0,
                "credito_loja": 85.0,
            },
            {
                "nome": "Rafael Oliveira",
                "email": "rafael.oliveira@cliente-demo.com.br",
                "documento": "12345678143",
                "limite_credito": 1200.0,
                "credito_loja": 0.0,
            },
            {
                "nome": "Camila Ferreira",
                "email": "camila.ferreira@cliente-demo.com.br",
                "documento": "12345678224",
                "limite_credito": 800.0,
                "credito_loja": 0.0,
            },
            {
                "nome": "Lucas Mendes",
                "email": "lucas.mendes@cliente-demo.com.br",
                "documento": "12345678305",
                "limite_credito": 2000.0,
                "credito_loja": 0.0,
            },
            {
                "nome": "Juliana Almeida",
                "email": "juliana.almeida@cliente-demo.com.br",
                "documento": "12345678496",
                "limite_credito": 600.0,
                "credito_loja": 0.0,
            },
        ],
        "produtos_simples": [
            _item_simples("Jaqueta Jeans Vintage Premium", "MOD-JAQ-001", 110.0, 249.9, "7891001001011", 0),
            _item_simples("Bolsa Tiracolo Couro Sintético", "MOD-BOL-002", 65.0, 159.9, "7891001001028", 0),
            _item_simples("Cinto Masculino Dupla Face", "MOD-CIN-003", 28.0, 79.9, "7891001001035", 0),
            _item_simples("Óculos de Sol Polarizado Classic", "MOD-OCU-004", 45.0, 139.0, "7891001001042", 1),
            # Índice 4 -> estoque crítico (< 10) na Matriz
            _item_simples("Boné Aba Curva Sarja Bordado", "MOD-BON-005", 22.0, 69.9, "7891001001059", 0),
            # Índice 5 -> ruptura (0) na Matriz e saldo baixo na Filial
            _item_simples("Carteira Slim Couro Legítimo", "MOD-CAR-006", 35.0, 99.9, "7891001001066", 1),
        ],
        "produtos_grade": [
            {
                "nome": "Camiseta Básica Algodão Pima",
                "sku_base": "MOD-CAM",
                "preco_custo": 32.0,
                "preco_venda": 89.9,
                "codigo_barras_base": "789100200",
                "fornecedor_idx": 0,
                "variacoes": [
                    {"sku_sufixo": "P-PRT", "atributos": {"Tamanho": "P", "Cor": "Preta"}, "ean_sufixo": "01"},
                    {"sku_sufixo": "M-PRT", "atributos": {"Tamanho": "M", "Cor": "Preta"}, "ean_sufixo": "02"},
                    {"sku_sufixo": "G-BRN", "atributos": {"Tamanho": "G", "Cor": "Branca"}, "ean_sufixo": "03"},
                    {"sku_sufixo": "GG-AZL", "atributos": {"Tamanho": "GG", "Cor": "Azul Marinho"}, "ean_sufixo": "04"},
                ],
            },
            {
                "nome": "Tênis Urbano Runner",
                "sku_base": "MOD-TEN",
                "preco_custo": 125.0,
                "preco_venda": 299.9,
                "codigo_barras_base": "789100300",
                "fornecedor_idx": 1,
                "variacoes": [
                    {"sku_sufixo": "39-BRN", "atributos": {"Numeração": "39", "Cor": "Branco"}, "ean_sufixo": "01"},
                    {"sku_sufixo": "40-BRN", "atributos": {"Numeração": "40", "Cor": "Branco"}, "ean_sufixo": "02"},
                    {"sku_sufixo": "41-PRT", "atributos": {"Numeração": "41", "Cor": "Preto"}, "ean_sufixo": "03"},
                    {"sku_sufixo": "42-PRT", "atributos": {"Numeração": "42", "Cor": "Preto"}, "ean_sufixo": "04"},
                ],
            },
        ],
        "servicos": [
            _item_servico("Serviço: Ajuste e Bainha Expressa", "SRV-BAINHA-01", 8.0, 35.0),
            _item_servico("Serviço: Consultoria de Estilo / Personal Shopper", "SRV-ESTILO-02", 25.0, 120.0),
            _item_servico("Serviço: Embalagem Presente Premium + Cartão", "SRV-EMBAL-03", 4.5, 19.9),
        ],
        "despesas_exemplo": [
            {"categoria": "Aluguel e Condomínio", "valor": 380.0, "status_pagamento": "PAGO", "dias_atras": 4},
            {"categoria": "Energia e Internet", "valor": 145.0, "status_pagamento": "PAGO", "dias_atras": 2},
            {"categoria": "Marketing Digital", "valor": 120.0, "status_pagamento": "PENDENTE", "dias_atras": 0},
        ],
    },
    "ELETRONICOS": {
        "chave": "ELETRONICOS",
        "nome": "Eletrônicos & Assistência Técnica",
        "nome_fantasia": "TechPulse Eletrônicos Demo",
        "descricao": "Loja de tecnologia e periféricos combinada com ordens/orçamentos de manutenção e assistência técnica.",
        "destaques": [
            "Periféricos e Acessórios com Grade",
            "Prestação de Serviços (Formatação, Troca de Tela, Limpeza)",
            "Orçamentos de Assistência para PDV",
        ],
        "lojas": [
            {
                "nome": "Matriz Tech Center",
                "endereco": "Rua Santa Ifigênia, 420 - Centro, São Paulo/SP",
            },
            {
                "nome": "Filial Express Norte",
                "endereco": "Av. Tucuruvi, 890 - Loja 12, São Paulo/SP",
            },
        ],
        "fornecedores": [
            {
                "nome_fantasia": "Distribuidora Quantum Tech",
                "razao_social": "Quantum Tech Importação e Comércio Ltda",
                "cnpj": "11223342000197",
            },
            {
                "nome_fantasia": "MobileParts Brasil",
                "razao_social": "MobileParts Peças e Acessórios Ltda",
                "cnpj": "11223343000131",
            },
        ],
        "clientes": [
            {
                "nome": "Bruno Henrique Silva",
                "email": "bruno.silva@cliente-demo.com.br",
                "documento": "34567890094",
                "limite_credito": 2500.0,
                "credito_loja": 85.0,
            },
            {
                "nome": "Fernanda Souza",
                "email": "fernanda.souza@cliente-demo.com.br",
                "documento": "34567890175",
                "limite_credito": 1800.0,
                "credito_loja": 0.0,
            },
            {
                "nome": "Thiago Carvalho",
                "email": "thiago.carvalho@cliente-demo.com.br",
                "documento": "34567890256",
                "limite_credito": 1200.0,
                "credito_loja": 0.0,
            },
            {
                "nome": "Patrícia Lima",
                "email": "patricia.lima@cliente-demo.com.br",
                "documento": "34567890337",
                "limite_credito": 3000.0,
                "credito_loja": 0.0,
            },
            {
                "nome": "Eduardo Nogueira",
                "email": "eduardo.nogueira@cliente-demo.com.br",
                "documento": "34567890418",
                "limite_credito": 900.0,
                "credito_loja": 0.0,
            },
        ],
        "produtos_simples": [
            _item_simples("SSD NVMe 1TB PCIe 4.0", "EL-SSD-001", 210.0, 389.9, "7892001001011", 0),
            _item_simples("Mouse Sem Fio Ergonômico Pro", "EL-MOU-002", 68.0, 149.9, "7892001001028", 0),
            _item_simples("Carregador Turbo GaN 65W USB-C", "EL-CAR-003", 55.0, 139.0, "7892001001035", 1),
            _item_simples("Hub USB-C 7 em 1 HDMI 4K", "EL-HUB-004", 72.0, 169.9, "7892001001042", 0),
            # Índice 4 -> estoque crítico (< 10) na Matriz
            _item_simples("Teclado Mecânico Switch Brown RGB", "EL-TEC-005", 140.0, 289.9, "7892001001059", 0),
            # Índice 5 -> ruptura (0) na Matriz
            _item_simples("Película Vidro 3D Privacidade", "EL-PEL-006", 9.0, 49.9, "7892001001066", 1),
        ],
        "produtos_grade": [
            {
                "nome": "Fone Bluetooth ANC Pro",
                "sku_base": "EL-FON",
                "preco_custo": 95.0,
                "preco_venda": 229.9,
                "codigo_barras_base": "789200200",
                "fornecedor_idx": 0,
                "variacoes": [
                    {"sku_sufixo": "PRT", "atributos": {"Cor": "Preto Fosco", "Conexão": "USB-C"}, "ean_sufixo": "01"},
                    {"sku_sufixo": "BRN", "atributos": {"Cor": "Branco Pérola", "Conexão": "USB-C"}, "ean_sufixo": "02"},
                    {"sku_sufixo": "AZL", "atributos": {"Cor": "Azul Titanium", "Conexão": "USB-C"}, "ean_sufixo": "03"},
                    {"sku_sufixo": "VRD", "atributos": {"Cor": "Verde Oliva", "Conexão": "USB-C"}, "ean_sufixo": "04"},
                ],
            },
            {
                "nome": "Capa Silicone MagSafe",
                "sku_base": "EL-CAP",
                "preco_custo": 18.0,
                "preco_venda": 79.9,
                "codigo_barras_base": "789200300",
                "fornecedor_idx": 1,
                "variacoes": [
                    {"sku_sufixo": "IP14-PRT", "atributos": {"Modelo": "iPhone 14", "Cor": "Preto"}, "ean_sufixo": "01"},
                    {"sku_sufixo": "IP14-TRN", "atributos": {"Modelo": "iPhone 14", "Cor": "Transparente"}, "ean_sufixo": "02"},
                    {"sku_sufixo": "IP15-PRT", "atributos": {"Modelo": "iPhone 15", "Cor": "Preto"}, "ean_sufixo": "03"},
                    {"sku_sufixo": "IP15-AZL", "atributos": {"Modelo": "iPhone 15", "Cor": "Azul"}, "ean_sufixo": "04"},
                ],
            },
        ],
        "servicos": [
            _item_servico("Serviço: Formatação e Otimização de Notebook/PC", "SRV-FORMAT-01", 20.0, 140.0),
            _item_servico("Serviço: Troca de Tela / Bateria Smartphone", "SRV-REPARO-02", 45.0, 180.0),
            _item_servico("Serviço: Manutenção Preventiva e Limpeza Interna", "SRV-LIMPEZA-03", 15.0, 110.0),
            _item_servico("Serviço: Instalação de Película e Configuração Inicial", "SRV-CONFIG-04", 5.0, 45.0),
        ],
        "despesas_exemplo": [
            {"categoria": "Aluguel Ponto Comercial", "valor": 420.0, "status_pagamento": "PAGO", "dias_atras": 5},
            {"categoria": "Ferramentas e Insumos Bancada", "valor": 165.0, "status_pagamento": "PAGO", "dias_atras": 2},
            {"categoria": "Internet Fibra e Telefonia", "valor": 135.0, "status_pagamento": "PENDENTE", "dias_atras": 0},
        ],
    },
    "MERCADINHO": {
        "chave": "MERCADINHO",
        "nome": "Mercadinho, Bebidas & Serviços",
        "nome_fantasia": "Empório & Conveniência Demo",
        "descricao": "Varejo alimentar e bebidas de alto giro com variações de volume, estoque crítico e serviços de entrega e cestas.",
        "destaques": [
            "Giro Rápido e Grade de Embalagens",
            "Prestação de Serviços (Cestas, Delivery, Locação de Cooler)",
            "Controle de Ruptura e Frente de Caixa",
        ],
        "lojas": [
            {
                "nome": "Matriz Empório Central",
                "endereco": "Rua Vergueiro, 2100 - Vila Mariana, São Paulo/SP",
            },
            {
                "nome": "Filial Bairro Novo",
                "endereco": "Av. Dom Pedro I, 640 - Ipiranga, São Paulo/SP",
            },
        ],
        "fornecedores": [
            {
                "nome_fantasia": "Distribuidora Serra Verde",
                "razao_social": "Serra Verde Alimentos e Bebidas Ltda",
                "cnpj": "11223344000186",
            },
            {
                "nome_fantasia": "Bebidas Brasil Express",
                "razao_social": "Bebidas Brasil Atacadista S.A.",
                "cnpj": "11223345000120",
            },
        ],
        "clientes": [
            {
                "nome": "Ana Paula Ribeiro",
                "email": "ana.ribeiro@cliente-demo.com.br",
                "documento": "56789012060",
                "limite_credito": 900.0,
                "credito_loja": 85.0,
            },
            {
                "nome": "Marcos Vinícius Dias",
                "email": "marcos.dias@cliente-demo.com.br",
                "documento": "56789012141",
                "limite_credito": 700.0,
                "credito_loja": 0.0,
            },
            {
                "nome": "Beatriz Santos",
                "email": "beatriz.santos@cliente-demo.com.br",
                "documento": "56789012222",
                "limite_credito": 600.0,
                "credito_loja": 0.0,
            },
            {
                "nome": "Rodrigo Martins",
                "email": "rodrigo.martins@cliente-demo.com.br",
                "documento": "56789012303",
                "limite_credito": 1100.0,
                "credito_loja": 0.0,
            },
            {
                "nome": "Cláudia Gomes",
                "email": "claudia.gomes@cliente-demo.com.br",
                "documento": "56789012494",
                "limite_credito": 500.0,
                "credito_loja": 0.0,
            },
        ],
        "produtos_simples": [
            _item_simples("Café Gourmet Torra Média 500g", "MER-CAF-001", 18.0, 34.9, "7893001001011", 0),
            _item_simples("Azeite Extra Virgem Português 500ml", "MER-AZE-002", 29.0, 52.9, "7893001001028", 0),
            _item_simples("Vinho Tinto Reservado 750ml", "MER-VIN-003", 38.0, 74.9, "7893001001035", 1),
            _item_simples("Queijo Parmesão Maturado 250g", "MER-QUE-004", 16.5, 32.0, "7893001001042", 0),
            # Índice 4 -> estoque crítico (< 10) na Matriz
            _item_simples("Chocolate Belga 70% Cacau 100g", "MER-CHO-005", 11.0, 24.9, "7893001001059", 0),
            # Índice 5 -> ruptura (0) na Matriz
            _item_simples("Energético Tropical 473ml", "MER-ENE-006", 6.2, 13.5, "7893001001066", 1),
        ],
        "produtos_grade": [
            {
                "nome": "Refrigerante Cola",
                "sku_base": "MER-REF",
                "preco_custo": 3.2,
                "preco_venda": 7.5,
                "codigo_barras_base": "789300200",
                "fornecedor_idx": 1,
                "variacoes": [
                    {"sku_sufixo": "350-ORIG", "atributos": {"Volume": "350ml", "Tipo": "Original"}, "ean_sufixo": "01"},
                    {"sku_sufixo": "350-ZERO", "atributos": {"Volume": "350ml", "Tipo": "Zero Açúcar"}, "ean_sufixo": "02"},
                    {"sku_sufixo": "2L-ORIG", "atributos": {"Volume": "2L", "Tipo": "Original"}, "ean_sufixo": "03", "preco_custo": 5.5, "preco_venda": 11.9},
                    {"sku_sufixo": "2L-ZERO", "atributos": {"Volume": "2L", "Tipo": "Zero Açúcar"}, "ean_sufixo": "04", "preco_custo": 5.5, "preco_venda": 11.9},
                ],
            },
            {
                "nome": "Água Mineral Natural",
                "sku_base": "MER-AGU",
                "preco_custo": 1.1,
                "preco_venda": 3.5,
                "codigo_barras_base": "789300300",
                "fornecedor_idx": 1,
                "variacoes": [
                    {"sku_sufixo": "500-SEM", "atributos": {"Volume": "500ml", "Gás": "Sem Gás"}, "ean_sufixo": "01"},
                    {"sku_sufixo": "500-COM", "atributos": {"Volume": "500ml", "Gás": "Com Gás"}, "ean_sufixo": "02"},
                    {"sku_sufixo": "15L-SEM", "atributos": {"Volume": "1.5L", "Gás": "Sem Gás"}, "ean_sufixo": "03", "preco_custo": 2.1, "preco_venda": 5.9},
                ],
            },
        ],
        "servicos": [
            _item_servico("Serviço: Montagem de Cesta Gourmet / Presente", "SRV-CESTA-01", 12.0, 45.0),
            _item_servico("Serviço: Entrega Expressa Programada (Delivery)", "SRV-ENTREGA-02", 4.0, 15.0),
            _item_servico("Serviço: Locação de Cooler / Chopeira p/ Evento", "SRV-EVENTO-03", 25.0, 95.0),
        ],
        "despesas_exemplo": [
            {"categoria": "Energia e Refrigeração", "valor": 290.0, "status_pagamento": "PAGO", "dias_atras": 4},
            {"categoria": "Limpeza e Embalagens", "valor": 95.0, "status_pagamento": "PAGO", "dias_atras": 1},
            {"categoria": "Manutenção Balcão Refrigerado", "valor": 110.0, "status_pagamento": "PENDENTE", "dias_atras": 0},
        ],
    },
}


def listar_segmentos_demo_info() -> list[dict[str, Any]]:
    """
    Retorna metadados resumidos dos segmentos disponíveis para exibição no Super-Admin.
    """
    return [
        {
            "chave": seg["chave"],
            "nome": seg["nome"],
            "nome_fantasia": seg["nome_fantasia"],
            "descricao": seg["descricao"],
            "destaques": list(seg["destaques"]),
            "qtd_produtos_base": len(seg["produtos_simples"]) + sum(len(g["variacoes"]) for g in seg["produtos_grade"]),
            "qtd_servicos": len(seg["servicos"]),
        }
        for seg in CATALOGO_SEGMENTOS_DEMO.values()
    ]
