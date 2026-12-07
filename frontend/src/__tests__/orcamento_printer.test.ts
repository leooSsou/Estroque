import assert from 'node:assert/strict';
import {
  buildOrcamentoWhatsAppUrl,
  formatDateBR,
  generateOrcamentoA4HTML,
} from '../services/orcamentoPrinter';
import { Loja, Orcamento } from '../types';

function runTestSuite() {
  console.log('===============================================================');
  console.log('  TESTES UNITÁRIOS DE ORÇAMENTOS (PDF A4, DATAS E WHATSAPP)');
  console.log('===============================================================');

  let passed = 0;
  let failed = 0;

  function testCase(name: string, fn: () => void) {
    try {
      fn();
      console.log(`  [PASS] ${name}`);
      passed++;
    } catch (err: any) {
      console.error(`  [FAIL] ${name}`);
      console.error(`         ${err?.message || err}`);
      failed++;
    }
  }

  const lojaSample: Loja = {
    id: 'loja-1',
    nome: 'Estroque <Matriz> & Cia',
    cnpj: '00.000.000/0001-91',
    endereco: 'Av. Paulista, 1000',
    tenant_id: 'tenant-1',
    ativo: true,
  };

  const orcSample: Orcamento = {
    id: 'orc-1',
    loja_id: 'loja-1',
    usuario_id: 'user-1',
    cliente_id: null,
    numero: 7,
    cliente_nome: 'João <script>alert(1)</script>',
    cliente_telefone: '(71) 99999-1234',
    status: 'ABERTO',
    valor_bruto: 250,
    desconto: 20,
    valor_total: 230,
    validade_em: '2026-12-15T23:59:59Z',
    condicoes_pagamento: 'PIX à vista',
    observacoes: 'Instalação inclusa & garantia "1 ano"',
    venda_id: null,
    criado_em: '2026-12-07T01:00:00Z',
    tenant_id: 'tenant-1',
    itens: [
      {
        id: 'it-1',
        orcamento_id: 'orc-1',
        produto_id: null,
        descricao: 'Serviço <Especial>',
        quantidade: 2,
        preco_unitario: 125,
        subtotal: 250,
        tenant_id: 'tenant-1',
      },
    ],
  };

  testCase('O.1: formatDateBR preserva data calendario sem deslocamento UTC', () => {
    assert.equal(formatDateBR('2026-12-15T23:59:59Z'), '15/12/2026');
    assert.equal(formatDateBR('2026-12-07T01:00:00Z'), '07/12/2026');
    assert.equal(formatDateBR(null, 'A combinar'), 'A combinar');
  });

  testCase('O.2: generateOrcamentoA4HTML faz escape de HTML/XSS e exibe campos formatados', () => {
    const html = generateOrcamentoA4HTML(orcSample, lojaSample);
    assert.ok(!html.includes('<script>alert(1)</script>'));
    assert.ok(html.includes('João &lt;script&gt;alert(1)&lt;/script&gt;'));
    assert.ok(html.includes('Estroque &lt;Matriz&gt; &amp; Cia'));
    assert.ok(html.includes('Serviço &lt;Especial&gt;'));
    assert.ok(html.includes('#ORC-0007'));
    assert.ok(html.includes('15/12/2026'));
    assert.ok(html.includes('07/12/2026'));
    assert.ok(html.includes('Serviço / Item Avulso'));
  });

  testCase('O.3: buildOrcamentoWhatsAppUrl normaliza DDI 55 e codifica texto', () => {
    const url = buildOrcamentoWhatsAppUrl(orcSample, 'Loja Teste');
    assert.ok(url.startsWith('https://wa.me/5571999991234?text='));
    const decoded = decodeURIComponent(url.split('?text=')[1]);
    assert.ok(decoded.includes('#ORC-0007'));
    assert.ok(decoded.includes('Validade: 15/12/2026'));
    assert.ok(decoded.includes('Loja Teste'));
  });

  console.log('\n===============================================================');
  console.log(`  RESULTADO: ${passed} PASSADOS / ${failed} FALHOS`);
  console.log('===============================================================');

  if (failed > 0) {
    process.exit(1);
  }
}

runTestSuite();
