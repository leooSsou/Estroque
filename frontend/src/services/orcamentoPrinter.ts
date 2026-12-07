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

export function generateOrcamentoA4HTML(orcamento: Orcamento, loja?: Loja | null): string {
  const numeroFmt = String(orcamento.numero).padStart(4, '0');
  const dataCriacao = formatDateBR(orcamento.criado_em, '');
  const validadeFmt = formatDateBR(orcamento.validade_em, 'A combinar');

  const itensRows = orcamento.itens
    .map(
      (item, idx) => `
      <tr>
        <td class="center">${idx + 1}</td>
        <td>
          <strong>${escapeHtml(item.descricao)}</strong>
          ${!item.produto_id ? '<span class="tag-avulso">Serviço / Item Avulso</span>' : ''}
        </td>
        <td class="center">${item.quantidade}</td>
        <td class="right">${formatMoney(item.preco_unitario)}</td>
        <td class="right"><strong>${formatMoney(item.subtotal)}</strong></td>
      </tr>
    `
    )
    .join('');

  return `<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <title>Orçamento #ORC-${numeroFmt}</title>
  <style>
    @page { size: A4; margin: 16mm; }
    * { box-sizing: border-box; }
    body { font-family: Arial, Helvetica, sans-serif; color: #111827; font-size: 12px; line-height: 1.45; margin: 0; }
    .header { display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 2px solid #059669; padding-bottom: 14px; margin-bottom: 18px; }
    .brand h1 { margin: 0; font-size: 20px; color: #064e3b; }
    .brand p { margin: 2px 0 0; color: #4b5563; font-size: 11px; }
    .doc-meta { text-align: right; }
    .doc-meta .badge { display: inline-block; padding: 4px 10px; background: #ecfdf5; color: #065f46; border: 1px solid #a7f3d0; border-radius: 6px; font-weight: bold; font-size: 13px; }
    .doc-meta p { margin: 4px 0 0; font-size: 11px; color: #4b5563; }
    .box { border: 1px solid #e5e7eb; border-radius: 8px; padding: 12px 14px; margin-bottom: 16px; background: #f9fafb; }
    .box-title { font-size: 10px; font-weight: bold; text-transform: uppercase; letter-spacing: 0.06em; color: #6b7280; margin-bottom: 6px; }
    .grid-2 { display: flex; justify-content: space-between; gap: 16px; }
    table { width: 100%; border-collapse: collapse; margin-bottom: 16px; }
    th { background: #111827; color: #ffffff; padding: 8px 10px; font-size: 11px; text-transform: uppercase; text-align: left; }
    td { padding: 8px 10px; border-bottom: 1px solid #e5e7eb; vertical-align: top; }
    th.center, td.center { text-align: center; }
    th.right, td.right { text-align: right; white-space: nowrap; }
    .tag-avulso { display: inline-block; margin-left: 6px; font-size: 9px; padding: 1px 6px; border-radius: 999px; background: #fef3c7; color: #92400e; }
    .totals { width: 280px; margin-left: auto; border: 1px solid #e5e7eb; border-radius: 8px; overflow: hidden; margin-bottom: 18px; }
    .totals-row { display: flex; justify-content: space-between; padding: 7px 12px; border-bottom: 1px solid #e5e7eb; }
    .totals-row.final { background: #ecfdf5; color: #065f46; font-weight: bold; font-size: 14px; border-bottom: 0; }
    .assinaturas { display: flex; justify-content: space-between; gap: 40px; margin-top: 42px; }
    .assinatura-col { flex: 1; text-align: center; border-top: 1px solid #9ca3af; padding-top: 6px; font-size: 11px; color: #4b5563; }
    .footer { margin-top: 28px; text-align: center; font-size: 10px; color: #9ca3af; border-top: 1px solid #e5e7eb; padding-top: 8px; }
  </style>
</head>
<body>
  <div class="header">
    <div class="brand">
      <h1>${escapeHtml(loja?.nome || 'Proposta Comercial')}</h1>
      ${loja?.cnpj ? `<p>CNPJ: ${escapeHtml(loja.cnpj)}</p>` : ''}
      ${loja?.endereco ? `<p>${escapeHtml(loja.endereco)}</p>` : ''}
    </div>
    <div class="doc-meta">
      <div class="badge">ORÇAMENTO #ORC-${numeroFmt}</div>
      <p>Emissão: ${escapeHtml(dataCriacao)}</p>
      <p>Validade: <strong>${escapeHtml(validadeFmt)}</strong></p>
    </div>
  </div>

  <div class="box">
    <div class="box-title">Dados do Cliente</div>
    <div class="grid-2">
      <div><strong>Cliente:</strong> ${escapeHtml(orcamento.cliente_nome)}</div>
      <div><strong>Telefone / WhatsApp:</strong> ${escapeHtml(orcamento.cliente_telefone || 'Não informado')}</div>
    </div>
  </div>

  <table>
    <thead>
      <tr>
        <th class="center" style="width: 40px;">#</th>
        <th>Descrição do Produto / Serviço</th>
        <th class="center" style="width: 65px;">Qtd.</th>
        <th class="right" style="width: 110px;">Unitário</th>
        <th class="right" style="width: 115px;">Subtotal</th>
      </tr>
    </thead>
    <tbody>
      ${itensRows}
    </tbody>
  </table>

  <div class="totals">
    <div class="totals-row">
      <span>Subtotal Bruto</span>
      <span>${formatMoney(orcamento.valor_bruto)}</span>
    </div>
    ${
      orcamento.desconto > 0
        ? `<div class="totals-row" style="color: #b91c1c;">
      <span>Desconto</span>
      <span>- ${formatMoney(orcamento.desconto)}</span>
    </div>`
        : ''
    }
    <div class="totals-row final">
      <span>Valor Total</span>
      <span>${formatMoney(orcamento.valor_total)}</span>
    </div>
  </div>

  ${
    orcamento.condicoes_pagamento || orcamento.observacoes
      ? `<div class="box">
          <div class="box-title">Condições Comerciais & Observações</div>
          ${orcamento.condicoes_pagamento ? `<p style="margin: 0 0 6px;"><strong>Condições de Pagamento:</strong> ${escapeHtml(orcamento.condicoes_pagamento)}</p>` : ''}
          ${orcamento.observacoes ? `<p style="margin: 0; white-space: pre-wrap;"><strong>Observações:</strong> ${escapeHtml(orcamento.observacoes)}</p>` : ''}
        </div>`
      : ''
  }

  <div class="assinaturas">
    <div class="assinatura-col">${escapeHtml(loja?.nome || 'Loja Emitente')}</div>
    <div class="assinatura-col">De acordo: ${escapeHtml(orcamento.cliente_nome)}</div>
  </div>

  <div class="footer">
    Proposta sem valor fiscal • Estroque SaaS ERP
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
