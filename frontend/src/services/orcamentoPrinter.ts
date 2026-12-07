import { Loja, Orcamento } from '../types';

function escapeHtml(str: string): string {
  return (str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function formatMoney(val: number): string {
  return val.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

export function formatDateBR(iso?: string | null, fallback: string = '-'): string {
  if (!iso) return fallback;
  const match = iso.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (match) {
    return `${match[3]}/${match[2]}/${match[1]}`;
  }
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return fallback;
  return dt.toLocaleDateString('pt-BR');
}

function formatCnpj(cnpj?: string | null): string {
  const digits = (cnpj || '').replace(/\D/g, '');
  if (digits.length === 14) {
    return `${digits.slice(0, 2)}.${digits.slice(2, 5)}.${digits.slice(5, 8)}/${digits.slice(8, 12)}-${digits.slice(12)}`;
  }
  return cnpj || '';
}

const STATUS_LABEL_PDF: Record<Orcamento['status'], string> = {
  ABERTO: 'Em Aberto',
  APROVADO: 'Aprovado',
  CONVERTIDO: 'Convertido em Venda',
  CANCELADO: 'Cancelado',
};

export function generateOrcamentoA4HTML(orcamento: Orcamento, loja?: Loja | null): string {
  const numeroFmt = String(orcamento.numero).padStart(4, '0');
  const dataCriacao = formatDateBR(orcamento.criado_em, '');
  const validadeFmt = formatDateBR(orcamento.validade_em, 'A combinar');
  const storeName = loja?.nome || 'Proposta Comercial';
  const cnpjFmt = formatCnpj(loja?.cnpj);
  const statusLabel = STATUS_LABEL_PDF[orcamento.status] || orcamento.status;
  const totalUnidades = orcamento.itens.reduce((acc, it) => acc + it.quantidade, 0);

  const itensRows = orcamento.itens
    .map(
      (item, idx) => `
      <tr>
        <td class="col-num muted num">${String(idx + 1).padStart(2, '0')}</td>
        <td class="col-desc">
          <div class="item-desc-wrap">
            <span class="item-desc">${escapeHtml(item.descricao)}</span>
            ${!item.produto_id ? '<span class="tag-avulso">Serviço / Item Avulso</span>' : ''}
          </div>
        </td>
        <td class="center num">${item.quantidade}</td>
        <td class="right num">${formatMoney(item.preco_unitario)}</td>
        <td class="right num strong">${formatMoney(item.subtotal)}</td>
      </tr>
    `
    )
    .join('');

  return `<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <title>Proposta Comercial #ORC-${numeroFmt}</title>
  <style>
    @page { size: A4; margin: 14mm; }
    * { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 0;
      background: #ffffff;
      color: #111827;
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
      font-size: 11px;
      line-height: 1.5;
    }
    .page {
      min-height: 266mm;
      display: flex;
      flex-direction: column;
    }
    .header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 24px;
      padding-bottom: 18px;
      border-bottom: 1.5px solid #111827;
    }
    .brand {
      min-width: 0;
      flex: 1;
    }
    .brand h1 {
      margin: 0;
      font-size: 20px;
      font-weight: 700;
      color: #111827;
      letter-spacing: -0.025em;
      line-height: 1.2;
    }
    .brand-meta {
      margin-top: 6px;
      color: #4b5563;
      font-size: 10.5px;
      line-height: 1.45;
    }
    .doc-meta {
      text-align: right;
      flex-shrink: 0;
    }
    .eyebrow {
      font-size: 9px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.14em;
      color: #6b7280;
    }
    .doc-number {
      margin-top: 2px;
      font-size: 18px;
      font-weight: 700;
      color: #111827;
      letter-spacing: -0.01em;
      font-variant-numeric: tabular-nums;
    }
    .doc-dates {
      margin-top: 6px;
      font-size: 10px;
      color: #4b5563;
      line-height: 1.45;
    }
    .meta-strip {
      display: grid;
      grid-template-columns: 1.4fr 1.1fr 0.75fr 0.75fr;
      gap: 16px;
      padding: 14px 0;
      border-bottom: 1px solid #e5e7eb;
      margin-bottom: 22px;
    }
    .meta-label {
      font-size: 8.5px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.1em;
      color: #6b7280;
      margin-bottom: 3px;
    }
    .meta-value {
      font-size: 11px;
      font-weight: 600;
      color: #111827;
    }
    .meta-value.regular {
      font-weight: 400;
      color: #374151;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      margin-bottom: 24px;
    }
    thead th {
      padding: 9px 8px;
      font-size: 9px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: #6b7280;
      text-align: left;
      border-bottom: 1.5px solid #111827;
      white-space: nowrap;
    }
    thead th:first-child { padding-left: 0; }
    thead th:last-child { padding-right: 0; }
    tbody td {
      padding: 11px 8px;
      border-bottom: 1px solid #e5e7eb;
      vertical-align: middle;
      color: #1f2937;
    }
    tbody td:first-child { padding-left: 0; }
    tbody td:last-child { padding-right: 0; }
    .col-num { width: 32px; }
    .center { text-align: center; }
    .right { text-align: right; white-space: nowrap; }
    .muted { color: #6b7280; font-size: 10px; }
    .num { font-variant-numeric: tabular-nums; }
    .strong { font-weight: 600; color: #111827; }
    .item-desc-wrap {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 6px;
    }
    .item-desc {
      font-weight: 500;
      color: #111827;
    }
    .tag-avulso {
      display: inline-block;
      font-size: 8.5px;
      font-weight: 500;
      padding: 1px 6px;
      border-radius: 4px;
      border: 1px solid #d1d5db;
      color: #4b5563;
      white-space: nowrap;
    }
    .lower-grid {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 32px;
      margin-bottom: 28px;
    }
    .notes-col {
      flex: 1;
      min-width: 0;
    }
    .section-title {
      font-size: 8.5px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.1em;
      color: #6b7280;
      margin-bottom: 6px;
    }
    .notes-line {
      font-size: 10.5px;
      color: #374151;
      margin: 0 0 4px;
      white-space: pre-wrap;
    }
    .totals {
      width: 240px;
      flex-shrink: 0;
    }
    .totals-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 6px 0;
      font-size: 11px;
      color: #4b5563;
      border-bottom: 1px solid #e5e7eb;
      font-variant-numeric: tabular-nums;
    }
    .totals-row.final {
      border-top: 1.5px solid #111827;
      border-bottom: 0;
      margin-top: 2px;
      padding: 10px 0 0;
      font-size: 15px;
      font-weight: 700;
      color: #111827;
    }
    .bottom-anchor {
      margin-top: auto;
      padding-top: 28px;
    }
    .assinaturas {
      display: flex;
      justify-content: space-between;
      gap: 48px;
    }
    .assinatura-col {
      flex: 1;
      border-top: 1px solid #9ca3af;
      padding-top: 7px;
      font-size: 10.5px;
      font-weight: 600;
      color: #111827;
    }
    .assinatura-sub {
      font-size: 9.5px;
      font-weight: 400;
      color: #6b7280;
      margin-top: 2px;
    }
    .footer {
      margin-top: 20px;
      padding-top: 10px;
      border-top: 1px solid #e5e7eb;
      display: flex;
      justify-content: space-between;
      font-size: 9px;
      color: #6b7280;
    }
  </style>
</head>
<body>
  <div class="page">
    <div class="header">
      <div class="brand">
        <h1>${escapeHtml(storeName)}</h1>
        <div class="brand-meta">
          ${cnpjFmt ? `<div>CNPJ ${escapeHtml(cnpjFmt)}</div>` : ''}
          ${loja?.endereco ? `<div>${escapeHtml(loja.endereco)}</div>` : ''}
        </div>
      </div>

      <div class="doc-meta">
        <div class="eyebrow">Proposta Comercial</div>
        <div class="doc-number">#ORC-${numeroFmt}</div>
        <div class="doc-dates">
          <div>Emissão: ${escapeHtml(dataCriacao)}</div>
          <div>Validade: ${escapeHtml(validadeFmt)}</div>
        </div>
      </div>
    </div>

    <div class="meta-strip">
      <div>
        <div class="meta-label">Cliente</div>
        <div class="meta-value">${escapeHtml(orcamento.cliente_nome)}</div>
      </div>
      <div>
        <div class="meta-label">Contato</div>
        <div class="meta-value regular">${escapeHtml(orcamento.cliente_telefone || 'Não informado')}</div>
      </div>
      <div>
        <div class="meta-label">Status</div>
        <div class="meta-value regular">${escapeHtml(statusLabel)}</div>
      </div>
      <div>
        <div class="meta-label">Itens</div>
        <div class="meta-value regular">${orcamento.itens.length} (${totalUnidades} un.)</div>
      </div>
    </div>

    <table>
      <thead>
        <tr>
          <th class="col-num">#</th>
          <th>Descrição</th>
          <th class="center" style="width: 56px;">Qtd.</th>
          <th class="right" style="width: 105px;">Unitário</th>
          <th class="right" style="width: 110px;">Subtotal</th>
        </tr>
      </thead>
      <tbody>
        ${itensRows}
      </tbody>
    </table>

    <div class="lower-grid">
      <div class="notes-col">
        <div class="section-title">Condições & Observações</div>
        ${
          orcamento.condicoes_pagamento || orcamento.observacoes
            ? `${
                orcamento.condicoes_pagamento
                  ? `<p class="notes-line"><strong>Pagamento:</strong> ${escapeHtml(orcamento.condicoes_pagamento)}</p>`
                  : ''
              }${
                orcamento.observacoes
                  ? `<p class="notes-line">${escapeHtml(orcamento.observacoes)}</p>`
                  : ''
              }`
            : `<p class="notes-line">Proposta válida até ${escapeHtml(validadeFmt)}. Valores e disponibilidade sujeitos à confirmação no fechamento do pedido.</p>`
        }
      </div>

      <div class="totals">
        <div class="totals-row">
          <span>Subtotal</span>
          <span>${formatMoney(orcamento.valor_bruto)}</span>
        </div>
        ${
          orcamento.desconto > 0
            ? `<div class="totals-row">
          <span>Desconto</span>
          <span>- ${formatMoney(orcamento.desconto)}</span>
        </div>`
            : ''
        }
        <div class="totals-row final">
          <span>Total</span>
          <span>${formatMoney(orcamento.valor_total)}</span>
        </div>
      </div>
    </div>

    <div class="bottom-anchor">
      <div class="assinaturas">
        <div class="assinatura-col">
          ${escapeHtml(storeName)}
          <div class="assinatura-sub">Responsável pela proposta</div>
        </div>
        <div class="assinatura-col">
          ${escapeHtml(orcamento.cliente_nome)}
          <div class="assinatura-sub">De acordo • Data: ____ / ____ / ________</div>
        </div>
      </div>

      <div class="footer">
        <span>Documento sem valor fiscal</span>
        <span>Estroque SaaS ERP</span>
      </div>
    </div>
  </div>
</body>
</html>`;
}

export function printOrcamentoA4(orcamento: Orcamento, loja?: Loja | null): void {
  const existingFrame = document.getElementById('orcamento-a4-iframe');
  if (existingFrame) existingFrame.remove();

  const iframe = document.createElement('iframe');
  iframe.id = 'orcamento-a4-iframe';
  iframe.style.position = 'fixed';
  iframe.style.right = '0';
  iframe.style.bottom = '0';
  iframe.style.width = '0';
  iframe.style.height = '0';
  iframe.style.border = '0';
  iframe.style.visibility = 'hidden';
  document.body.appendChild(iframe);

  const doc = iframe.contentWindow?.document;
  if (!doc) return;

  doc.open();
  doc.write(generateOrcamentoA4HTML(orcamento, loja));
  doc.close();

  setTimeout(() => {
    try {
      iframe.contentWindow?.focus();
      iframe.contentWindow?.print();
    } catch (err) {
      console.error('Erro ao acionar impressão do orçamento:', err);
    }
  }, 200);
}

export function buildOrcamentoWhatsAppUrl(orcamento: Orcamento, lojaNome?: string): string {
  const digits = (orcamento.cliente_telefone || '').replace(/\D/g, '');
  const phone = digits ? (digits.startsWith('55') ? digits : `55${digits}`) : '';
  const numeroFmt = String(orcamento.numero).padStart(4, '0');
  const validade = formatDateBR(orcamento.validade_em, 'A combinar');

  const itensText = orcamento.itens
    .map((item) => `• ${item.quantidade}x ${item.descricao}: ${formatMoney(item.subtotal)}`)
    .join('\n');

  const lines = [
    `Olá, ${orcamento.cliente_nome}! Segue seu orçamento *#ORC-${numeroFmt}*${lojaNome ? ` da *${lojaNome}*` : ''}:`,
    '',
    itensText,
    '',
    orcamento.desconto > 0 ? `Desconto: - ${formatMoney(orcamento.desconto)}` : '',
    `*Total: ${formatMoney(orcamento.valor_total)}*`,
    orcamento.condicoes_pagamento ? `Condições: ${orcamento.condicoes_pagamento}` : '',
    `Validade: ${validade}`,
  ].filter((l) => l !== '');

  const encoded = encodeURIComponent(lines.join('\n'));
  return phone ? `https://wa.me/${phone}?text=${encoded}` : `https://wa.me/?text=${encoded}`;
}
