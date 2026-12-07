import React, { useEffect, useMemo, useState } from 'react';
import {
  FileText,
  Plus,
  Search,
  X,
  CheckCircle2,
  XCircle,
  Printer,
  MessageCircle,
  ShoppingBag,
  Pencil,
  Trash2,
  Clock,
  DollarSign,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { api, generateUuid } from '../services/api';
import { buildOrcamentoWhatsAppUrl, formatDateBR, printOrcamentoA4 } from '../services/orcamentoPrinter';
import { Cliente, FormaPagamento, Orcamento, Produto, StatusOrcamento } from '../types';
import { BentoCard } from '../components/common/BentoCard';
import { StatCard } from '../components/common/StatCard';
import { Badge } from '../components/common/Badge';
import { Modal } from '../components/common/Modal';
import { Select } from '../components/common/Select';

interface DraftItem {
  key: string;
  produto_id: string | null;
  descricao: string;
  quantidade: number;
  preco_unitario: number;
}

const STATUS_BADGE: Record<StatusOrcamento, { label: string; variant: 'amber' | 'blue' | 'emerald' | 'danger' }> = {
  ABERTO: { label: 'Aberto', variant: 'amber' },
  APROVADO: { label: 'Aprovado', variant: 'blue' },
  CONVERTIDO: { label: 'Convertido', variant: 'emerald' },
  CANCELADO: { label: 'Cancelado', variant: 'danger' },
};

function defaultValidadeDateInput(): string {
  const dt = new Date();
  dt.setDate(dt.getDate() + 7);
  const year = dt.getFullYear();
  const month = String(dt.getMonth() + 1).padStart(2, '0');
  const day = String(dt.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

export const Orcamentos: React.FC = () => {
  const { activeLoja } = useAuth();
  const { toast } = useToast();

  const [orcamentos, setOrcamentos] = useState<Orcamento[]>([]);
  const [produtos, setProdutos] = useState<Produto[]>([]);
  const [clientes, setClientes] = useState<Cliente[]>([]);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'TODOS' | StatusOrcamento>('TODOS');

  // Form Modal (Create / Edit)
  const [formModalOpen, setFormModalOpen] = useState(false);
  const [editingOrcamento, setEditingOrcamento] = useState<Orcamento | null>(null);
  const [clienteId, setClienteId] = useState<string>('');
  const [clienteNome, setClienteNome] = useState('');
  const [clienteTelefone, setClienteTelefone] = useState('');
  const [desconto, setDesconto] = useState(0);
  const [validadeDate, setValidadeDate] = useState(defaultValidadeDateInput);
  const [condicoesPagamento, setCondicoesPagamento] = useState('');
  const [observacoes, setObservacoes] = useState('');
  const [draftItens, setDraftItens] = useState<DraftItem[]>([]);
  const [selectedProdutoId, setSelectedProdutoId] = useState('');
  const [saving, setSaving] = useState(false);

  // Convert to Sale Modal
  const [convertModalTarget, setConvertModalTarget] = useState<Orcamento | null>(null);
  const [convertFormaPagamento, setConvertFormaPagamento] = useState<FormaPagamento>('PIX');
  const [convertClienteId, setConvertClienteId] = useState('');
  const [convertIdempotencyKey, setConvertIdempotencyKey] = useState('');
  const [converting, setConverting] = useState(false);

  const sellableProdutos = useMemo(() => {
    const parentIds = new Set(
      produtos.filter((p) => p.produto_pai_id).map((p) => p.produto_pai_id!)
    );
    return produtos.filter((p) => !parentIds.has(p.id));
  }, [produtos]);

  const loadData = async () => {
    setLoading(true);
    try {
      const [orcList, prodList, cliList] = await Promise.all([
        api.getOrcamentos({ loja_id: activeLoja?.id }),
        api.getProdutos(activeLoja?.id),
        api.getClientes(),
      ]);
      setOrcamentos(orcList);
      setProdutos(prodList.filter((p) => p.ativo));
      setClientes(cliList.filter((c) => c.ativo));
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Erro ao carregar orçamentos.';
      toast.error(msg);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [activeLoja]);

  const counts = useMemo(() => {
    let abertos = 0;
    let aprovados = 0;
    let convertidos = 0;
    let valorEmNegociacao = 0;

    for (const o of orcamentos) {
      if (o.status === 'ABERTO') {
        abertos++;
        valorEmNegociacao += o.valor_total;
      } else if (o.status === 'APROVADO') {
        aprovados++;
        valorEmNegociacao += o.valor_total;
      } else if (o.status === 'CONVERTIDO') {
        convertidos++;
      }
    }
    return {
      todos: orcamentos.length,
      abertos,
      aprovados,
      convertidos,
      valorEmNegociacao,
    };
  }, [orcamentos]);

  const filteredOrcamentos = useMemo(() => {
    const q = search.trim().toLowerCase();
    return orcamentos.filter((o) => {
      if (statusFilter !== 'TODOS' && o.status !== statusFilter) return false;
      if (!q) return true;
      const numStr = String(o.numero).padStart(4, '0');
      return (
        o.cliente_nome.toLowerCase().includes(q) ||
        (o.cliente_telefone || '').toLowerCase().includes(q) ||
        numStr.includes(q) ||
        (o.observacoes || '').toLowerCase().includes(q)
      );
    });
  }, [orcamentos, search, statusFilter]);

  const openCreateModal = () => {
    setEditingOrcamento(null);
    setClienteId('');
    setClienteNome('');
    setClienteTelefone('');
    setDesconto(0);
    setValidadeDate(defaultValidadeDateInput());
    setCondicoesPagamento('');
    setObservacoes('');
    setDraftItens([]);
    setSelectedProdutoId('');
    setFormModalOpen(true);
  };

  const openEditModal = (orc: Orcamento) => {
    setEditingOrcamento(orc);
    setClienteId(orc.cliente_id || '');
    setClienteNome(orc.cliente_nome);
    setClienteTelefone(orc.cliente_telefone || '');
    setDesconto(orc.desconto);
    setValidadeDate(orc.validade_em ? orc.validade_em.slice(0, 10) : '');
    setCondicoesPagamento(orc.condicoes_pagamento || '');
    setObservacoes(orc.observacoes || '');
    setDraftItens(
      orc.itens.map((it) => ({
        key: it.id,
        produto_id: it.produto_id || null,
        descricao: it.descricao,
        quantidade: it.quantidade,
        preco_unitario: it.preco_unitario,
      }))
    );
    setSelectedProdutoId('');
    setFormModalOpen(true);
  };

  const handleClienteSelect = (id: string) => {
    setClienteId(id);
    if (!id) {
      setClienteNome('');
      setClienteTelefone('');
      return;
    }
    const cli = clientes.find((c) => c.id === id);
    if (cli) {
      setClienteNome(cli.nome);
      setClienteTelefone(cli.telefone || '');
    }
  };

  const handleAddCatalogProduct = () => {
    if (!selectedProdutoId) return;
    const prod = sellableProdutos.find((p) => p.id === selectedProdutoId);
    if (!prod) return;

    setDraftItens((prev) => {
      const existingIdx = prev.findIndex((i) => i.produto_id === prod.id);
      if (existingIdx >= 0) {
        return prev.map((item, idx) =>
          idx === existingIdx ? { ...item, quantidade: item.quantidade + 1 } : item
        );
      }
      return [
        ...prev,
        {
          key: generateUuid(),
          produto_id: prod.id,
          descricao: prod.nome,
          quantidade: 1,
          preco_unitario: prod.preco_venda,
        },
      ];
    });
    setSelectedProdutoId('');
  };

  const handleAddCustomItem = () => {
    setDraftItens((prev) => [
      ...prev,
      {
        key: generateUuid(),
        produto_id: null,
        descricao: '',
        quantidade: 1,
        preco_unitario: 0,
      },
    ]);
  };

  const updateDraftItem = (key: string, patch: Partial<DraftItem>) => {
    setDraftItens((prev) => prev.map((item) => (item.key === key ? { ...item, ...patch } : item)));
  };

  const removeDraftItem = (key: string) => {
    setDraftItens((prev) => prev.filter((item) => item.key !== key));
  };

  const draftBruto = useMemo(
    () => draftItens.reduce((acc, it) => acc + it.quantidade * it.preco_unitario, 0),
    [draftItens]
  );
  const draftTotal = Math.max(0, draftBruto - desconto);

  const handleSaveOrcamento = async (e: React.FormEvent) => {
    e.preventDefault();
    if (draftItens.length === 0) {
      toast.error('Adicione ao menos um produto ou item avulso ao orçamento.');
      return;
    }

    setSaving(true);
    try {
      let lojaId = activeLoja?.id;
      if (!lojaId) {
        const lojas = await api.getLojas();
        if (lojas.length > 0) lojaId = lojas[0].id;
      }
      if (!lojaId) {
        toast.error('Nenhuma loja ativa encontrada.');
        return;
      }

      const itensPayload = draftItens.map((it) => ({
        produto_id: it.produto_id,
        descricao: it.descricao.trim(),
        quantidade: it.quantidade,
        preco_unitario: it.preco_unitario,
      }));

      const validadeIso = validadeDate ? `${validadeDate}T23:59:59Z` : null;

      if (editingOrcamento) {
        await api.atualizarOrcamento(editingOrcamento.id, {
          cliente_id: clienteId || null,
          cliente_nome: clienteNome.trim() || undefined,
          cliente_telefone: clienteTelefone.trim() || undefined,
          desconto,
          validade_em: validadeIso,
          condicoes_pagamento: condicoesPagamento.trim() || undefined,
          observacoes: observacoes.trim() || undefined,
          itens: itensPayload,
        });
        toast.success(`Orçamento #ORC-${String(editingOrcamento.numero).padStart(4, '0')} atualizado!`);
      } else {
        await api.criarOrcamento({
          loja_id: lojaId,
          cliente_id: clienteId || null,
          cliente_nome: clienteNome.trim() || undefined,
          cliente_telefone: clienteTelefone.trim() || undefined,
          desconto,
          validade_em: validadeIso,
          condicoes_pagamento: condicoesPagamento.trim() || undefined,
          observacoes: observacoes.trim() || undefined,
          itens: itensPayload,
        });
        toast.success('Orçamento criado com sucesso!');
      }

      setFormModalOpen(false);
      await loadData();
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Erro ao salvar orçamento.';
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  };

  const handleAlterarStatus = async (
    orc: Orcamento,
    novoStatus: Extract<StatusOrcamento, 'ABERTO' | 'APROVADO' | 'CANCELADO'>
  ) => {
    try {
      await api.alterarStatusOrcamento(orc.id, novoStatus);
      toast.success(`Orçamento #ORC-${String(orc.numero).padStart(4, '0')} marcado como ${STATUS_BADGE[novoStatus].label}.`);
      await loadData();
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Erro ao alterar status.';
      toast.error(msg);
    }
  };

  const openConvertModal = (orc: Orcamento) => {
    setConvertModalTarget(orc);
    setConvertFormaPagamento('PIX');
    setConvertClienteId(orc.cliente_id || '');
    setConvertIdempotencyKey(generateUuid());
  };

  const handleConfirmConvert = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!convertModalTarget) return;
    if ((convertFormaPagamento === 'CREDIARIO' || convertFormaPagamento === 'CREDITO_LOJA') && !convertClienteId) {
      toast.error('Selecione um cliente cadastrado para esta forma de pagamento.');
      return;
    }
    setConverting(true);
    try {
      const res = await api.converterOrcamentoEmVenda(
        convertModalTarget.id,
        {
          forma_pagamento: convertFormaPagamento,
          cliente_id: convertClienteId || null,
        },
        convertIdempotencyKey || undefined
      );
      toast.success(res.mensagem);
      setConvertModalTarget(null);
      await loadData();
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Erro ao converter orçamento em venda.';
      toast.error(msg);
    } finally {
      setConverting(false);
    }
  };

  const formatMoney = (val: number) =>
    val.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  const hasAvulsoInConvert = Boolean(
    convertModalTarget?.itens.some((it) => !it.produto_id)
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">
            Orçamentos & Propostas
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Crie propostas sem baixar estoque, envie em PDF A4 ou WhatsApp e converta em venda com 1 clique.
          </p>
        </div>

        <button
          onClick={openCreateModal}
          className="w-full sm:w-auto px-5 py-2.5 rounded-full bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs shadow-md shadow-emerald-600/25 transition-all flex items-center justify-center gap-2 active:scale-95"
        >
          <Plus className="w-4 h-4" />
          <span>Novo Orçamento</span>
        </button>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        <StatCard
          title="Em Aberto"
          value={counts.abertos}
          icon={Clock}
          color="amber"
          badge={{ text: 'Aguardando retorno', trend: 'neutral' }}
        />
        <StatCard
          title="Aprovados"
          value={counts.aprovados}
          icon={CheckCircle2}
          color="blue"
          badge={{ text: 'Prontos para fechar', trend: 'up' }}
        />
        <StatCard
          title="Em Negociação"
          value={`R$ ${formatMoney(counts.valorEmNegociacao)}`}
          icon={DollarSign}
          color="emerald"
          badge={{ text: `${counts.abertos + counts.aprovados} propostas`, trend: 'up' }}
        />
        <StatCard
          title="Convertidos"
          value={counts.convertidos}
          icon={ShoppingBag}
          color="purple"
          badge={{ text: 'Vendas fechadas', trend: 'up' }}
        />
      </div>

      {/* Search & Status Filters */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 p-3.5 rounded-2xl bg-[#000000] border border-white/[0.16] shadow-lg">
        <div className="relative flex-1 group">
          <Search className="w-5 h-5 text-slate-400 group-focus-within:text-emerald-400 absolute left-4 top-3 transition-colors duration-200 pointer-events-none" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Buscar por nº, cliente ou observação..."
            className="w-full pl-12 pr-10 py-2.5 rounded-xl bg-[#000000] border border-white/[0.16] text-sm font-medium text-white placeholder-slate-500 focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 focus:outline-none transition-all duration-200"
          />
          {search && (
            <button
              onClick={() => setSearch('')}
              className="absolute right-3.5 top-2.5 text-slate-400 hover:text-white p-0.5 rounded-full hover:bg-white/[0.1]"
              title="Limpar busca"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

        <div className="flex items-center gap-1.5 p-1 sm:p-1.5 rounded-xl bg-[#000000] border border-white/[0.16] overflow-x-auto table-scrollbar">
          {(['TODOS', 'ABERTO', 'APROVADO', 'CONVERTIDO', 'CANCELADO'] as const).map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all whitespace-nowrap flex-shrink-0 ${
                statusFilter === st
                  ? 'bg-emerald-600 text-white shadow-md shadow-emerald-600/25 font-bold'
                  : 'text-slate-400 hover:text-white hover:bg-white/[0.04]'
              }`}
            >
              {st === 'TODOS' ? 'Todos' : STATUS_BADGE[st].label}
            </button>
          ))}
        </div>
      </div>

      {/* Table */}
      <BentoCard title="Propostas Comerciais">
        {loading ? (
          <div className="py-10 text-center text-xs text-slate-400">Carregando orçamentos...</div>
        ) : (
          <>
            <div className="hidden md:block overflow-x-auto table-scrollbar pb-2">
              <table className="w-full text-left min-w-[920px]">
                <thead className="bg-[#000000] border-b border-white/[0.16]">
                  <tr className="text-xs font-bold uppercase tracking-wider text-slate-400 whitespace-nowrap">
                    <th className="py-3.5 px-4">Nº</th>
                    <th className="py-3.5 px-4">Cliente</th>
                    <th className="py-3.5 px-4 text-center">Itens</th>
                    <th className="py-3.5 px-4 text-center">Validade</th>
                    <th className="py-3.5 px-4 text-center">Status</th>
                    <th className="py-3.5 px-4 text-right">Total</th>
                    <th className="py-3.5 px-4 text-right">Ações</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.14]">
                  {filteredOrcamentos.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="py-10 text-center text-xs text-slate-500">
                        Nenhum orçamento encontrado. Clique em &quot;Novo Orçamento&quot; para criar uma proposta.
                      </td>
                    </tr>
                  ) : (
                    filteredOrcamentos.map((o) => {
                      const badge = STATUS_BADGE[o.status];
                      const numFmt = String(o.numero).padStart(4, '0');
                      const canModify = o.status === 'ABERTO' || o.status === 'APROVADO';

                      return (
                        <tr key={o.id} className="hover:bg-white/[0.04] transition-colors">
                          <td className="py-3.5 px-4 font-mono text-xs font-bold text-emerald-400 whitespace-nowrap">
                            #ORC-{numFmt}
                          </td>
                          <td className="py-3.5 px-4">
                            <div className="font-bold text-sm text-white">{o.cliente_nome}</div>
                            {o.cliente_telefone && (
                              <div className="text-xs text-slate-400">{o.cliente_telefone}</div>
                            )}
                          </td>
                          <td className="py-3.5 px-4 text-center text-xs text-slate-300">
                            {o.itens.length} {o.itens.length === 1 ? 'item' : 'itens'}
                          </td>
                          <td className="py-3.5 px-4 text-center text-xs text-slate-400 whitespace-nowrap">
                            {formatDateBR(o.validade_em)}
                          </td>
                          <td className="py-3.5 px-4 text-center whitespace-nowrap">
                            <Badge variant={badge.variant}>{badge.label}</Badge>
                          </td>
                          <td className="py-3.5 px-4 text-right font-bold text-sm text-emerald-400 whitespace-nowrap">
                            R$ {formatMoney(o.valor_total)}
                          </td>
                          <td className="py-3.5 px-4 text-right whitespace-nowrap">
                            <div className="inline-flex items-center gap-1.5">
                              <button
                                type="button"
                                onClick={() => printOrcamentoA4(o, activeLoja)}
                                className="p-2 rounded-lg bg-white/[0.05] hover:bg-white/[0.12] text-slate-300 hover:text-white transition-all"
                                title="Imprimir / Salvar PDF A4"
                              >
                                <Printer className="w-3.5 h-3.5" />
                              </button>
                              <a
                                href={buildOrcamentoWhatsAppUrl(o, activeLoja?.nome)}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="p-2 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-400 transition-all"
                                title="Enviar resumo no WhatsApp"
                              >
                                <MessageCircle className="w-3.5 h-3.5" />
                              </a>
                              {canModify && (
                                <>
                                  <button
                                    type="button"
                                    onClick={() => openEditModal(o)}
                                    className="p-2 rounded-lg bg-white/[0.05] hover:bg-white/[0.12] text-slate-300 hover:text-white transition-all"
                                    title="Editar orçamento"
                                  >
                                    <Pencil className="w-3.5 h-3.5" />
                                  </button>
                                  {o.status === 'ABERTO' && (
                                    <button
                                      type="button"
                                      onClick={() => handleAlterarStatus(o, 'APROVADO')}
                                      className="p-2 rounded-lg bg-blue-500/15 hover:bg-blue-500/25 text-blue-400 transition-all"
                                      title="Marcar como Aprovado"
                                    >
                                      <CheckCircle2 className="w-3.5 h-3.5" />
                                    </button>
                                  )}
                                  <button
                                    type="button"
                                    onClick={() => openConvertModal(o)}
                                    className="px-2.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold inline-flex items-center gap-1 shadow-sm"
                                    title="Converter em Venda no PDV"
                                  >
                                    <ShoppingBag className="w-3.5 h-3.5" />
                                    <span>Fechar Venda</span>
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => handleAlterarStatus(o, 'CANCELADO')}
                                    className="p-2 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 text-rose-400 transition-all"
                                    title="Cancelar orçamento"
                                  >
                                    <XCircle className="w-3.5 h-3.5" />
                                  </button>
                                </>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {/* Mobile View */}
            <div className="block md:hidden space-y-3">
              {filteredOrcamentos.length === 0 ? (
                <div className="py-8 text-center text-xs text-slate-500">
                  Nenhum orçamento encontrado.
                </div>
              ) : (
                filteredOrcamentos.map((o) => {
                  const badge = STATUS_BADGE[o.status];
                  const numFmt = String(o.numero).padStart(4, '0');
                  const canModify = o.status === 'ABERTO' || o.status === 'APROVADO';
                  return (
                    <div key={o.id} className="p-3.5 rounded-xl bg-[#000000] border border-white/[0.16] space-y-2.5">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-xs font-bold text-emerald-400">#ORC-{numFmt}</span>
                        <Badge variant={badge.variant}>{badge.label}</Badge>
                      </div>
                      <div>
                        <div className="font-bold text-sm text-white">{o.cliente_nome}</div>
                        <div className="text-xs text-slate-400">
                          {o.itens.length} {o.itens.length === 1 ? 'item' : 'itens'} • Validade:{' '}
                          {formatDateBR(o.validade_em)}
                        </div>
                      </div>
                      <div className="flex items-center justify-between gap-2 pt-2 border-t border-white/[0.14] flex-wrap">
                        <span className="text-base font-bold text-emerald-400">R$ {formatMoney(o.valor_total)}</span>
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <button
                            type="button"
                            onClick={() => printOrcamentoA4(o, activeLoja)}
                            className="p-2 rounded-lg bg-white/[0.06] text-slate-200"
                            title="PDF A4"
                          >
                            <Printer className="w-4 h-4" />
                          </button>
                          <a
                            href={buildOrcamentoWhatsAppUrl(o, activeLoja?.nome)}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="p-2 rounded-lg bg-emerald-500/15 text-emerald-400"
                            title="WhatsApp"
                          >
                            <MessageCircle className="w-4 h-4" />
                          </a>
                          {canModify && (
                            <>
                              <button
                                type="button"
                                onClick={() => openEditModal(o)}
                                className="p-2 rounded-lg bg-white/[0.06] text-slate-200"
                                title="Editar orçamento"
                              >
                                <Pencil className="w-4 h-4" />
                              </button>
                              {o.status === 'ABERTO' && (
                                <button
                                  type="button"
                                  onClick={() => handleAlterarStatus(o, 'APROVADO')}
                                  className="p-2 rounded-lg bg-blue-500/15 text-blue-400"
                                  title="Marcar como Aprovado"
                                >
                                  <CheckCircle2 className="w-4 h-4" />
                                </button>
                              )}
                              <button
                                type="button"
                                onClick={() => openConvertModal(o)}
                                className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-bold"
                              >
                                Vender
                              </button>
                              <button
                                type="button"
                                onClick={() => handleAlterarStatus(o, 'CANCELADO')}
                                className="p-2 rounded-lg bg-rose-500/15 text-rose-400"
                                title="Cancelar orçamento"
                              >
                                <XCircle className="w-4 h-4" />
                              </button>
                            </>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </>
        )}
      </BentoCard>

      {/* Create / Edit Modal */}
      <Modal
        isOpen={formModalOpen}
        onClose={() => setFormModalOpen(false)}
        maxWidth="2xl"
        title={
          editingOrcamento
            ? `Editar Orçamento #ORC-${String(editingOrcamento.numero).padStart(4, '0')}`
            : 'Novo Orçamento'
        }
        subtitle="Monte a proposta sem movimentar estoque. Depois envie em PDF A4 ou WhatsApp."
      >
        <form onSubmit={handleSaveOrcamento} className="space-y-5 min-w-0">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-end">
            <div className="min-w-0">
              <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5 whitespace-nowrap">
                Cliente Cadastrado{' '}
                <span className="text-slate-500 font-normal normal-case">(opcional)</span>
              </label>
              <Select
                value={clienteId}
                onChange={handleClienteSelect}
                options={[
                  { value: '', label: 'Lead / Cliente Avulso' },
                  ...clientes.map((c) => ({ value: c.id, label: c.nome })),
                ]}
              />
            </div>

            <div className="min-w-0">
              <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5 whitespace-nowrap">
                Nome na Proposta *
              </label>
              <input
                type="text"
                required
                value={clienteNome}
                onChange={(e) => setClienteNome(e.target.value)}
                placeholder="Nome do cliente ou empresa"
                className="w-full h-11 px-3.5 rounded-xl bg-[#000000] border border-white/[0.16] text-sm text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-end">
            <div className="min-w-0">
              <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5 whitespace-nowrap">
                WhatsApp / Telefone
              </label>
              <input
                type="text"
                value={clienteTelefone}
                onChange={(e) => setClienteTelefone(e.target.value)}
                placeholder="Ex: (71) 99999-9999"
                className="w-full h-11 px-3.5 rounded-xl bg-[#000000] border border-white/[0.16] text-sm text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
              />
            </div>

            <div className="min-w-0">
              <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5 whitespace-nowrap">
                Validade da Proposta
              </label>
              <input
                type="date"
                value={validadeDate}
                onChange={(e) => setValidadeDate(e.target.value)}
                className="w-full h-11 px-3.5 rounded-xl bg-[#000000] border border-white/[0.16] text-sm text-white focus:border-emerald-500 focus:outline-none"
              />
            </div>
          </div>

          {/* Add items */}
          <div className="p-3.5 sm:p-4 rounded-2xl bg-[#000000] border border-white/[0.16] space-y-3 min-w-0">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <span className="text-xs font-semibold text-slate-300 uppercase tracking-wider">
                  Itens da Proposta
                </span>
                {draftItens.length > 0 && (
                  <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-white/[0.08] text-slate-200 border border-white/[0.14]">
                    {draftItens.length}
                  </span>
                )}
              </div>
              <button
                type="button"
                onClick={handleAddCustomItem}
                className="px-3 py-1.5 rounded-lg bg-white/[0.06] hover:bg-white/[0.12] border border-white/[0.16] text-slate-200 text-xs font-semibold whitespace-nowrap flex-shrink-0 transition-colors"
              >
                + Serviço / Avulso
              </button>
            </div>

            <div className="flex flex-col sm:flex-row gap-2.5 min-w-0">
              <div className="flex-1 min-w-0">
                <Select
                  value={selectedProdutoId}
                  onChange={(val) => setSelectedProdutoId(val)}
                  options={[
                    { value: '', label: 'Selecionar produto do catálogo...' },
                    ...sellableProdutos.map((p) => {
                      const est = activeLoja?.id
                        ? p.estoque_por_loja?.[activeLoja.id] ?? p.estoque_total ?? 0
                        : p.estoque_total ?? 0;
                      return {
                        value: p.id,
                        label: `${p.nome} — R$ ${formatMoney(p.preco_venda)} (est: ${est})`,
                      };
                    }),
                  ]}
                />
              </div>
              <button
                type="button"
                onClick={handleAddCatalogProduct}
                disabled={!selectedProdutoId}
                className="px-4 h-11 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-white text-xs font-bold whitespace-nowrap flex-shrink-0 transition-all"
              >
                + Adicionar
              </button>
            </div>

            {draftItens.length === 0 ? (
              <div className="py-5 px-3 rounded-xl border border-dashed border-white/[0.14] text-center text-xs text-slate-400">
                Selecione um produto do catálogo acima ou clique em{' '}
                <strong className="text-slate-200">+ Serviço / Avulso</strong> para montar a proposta.
              </div>
            ) : (
              <div className="space-y-2 max-h-56 overflow-y-auto pr-1 table-scrollbar">
                <div className="hidden sm:grid sm:grid-cols-12 gap-2 px-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  <div className="col-span-5">Descrição</div>
                  <div className="col-span-2 text-center">Qtd</div>
                  <div className="col-span-2 text-right">Unitário (R$)</div>
                  <div className="col-span-2 text-right">Subtotal</div>
                  <div className="col-span-1" />
                </div>
                {draftItens.map((it) => (
                  <div
                    key={it.key}
                    className="grid grid-cols-12 gap-2 items-center p-2.5 rounded-xl border border-white/[0.12] bg-white/[0.02]"
                  >
                    <div className="col-span-12 sm:col-span-5 min-w-0">
                      <label className="block sm:hidden text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
                        Descrição
                      </label>
                      <input
                        type="text"
                        required
                        value={it.descricao}
                        onChange={(e) => updateDraftItem(it.key, { descricao: e.target.value })}
                        placeholder={it.produto_id ? 'Produto' : 'Descrição (ex: Frete / Instalação)'}
                        className="w-full h-9 px-2.5 rounded-lg bg-[#000000] border border-white/[0.14] text-xs text-white focus:border-emerald-500 focus:outline-none"
                      />
                    </div>
                    <div className="col-span-4 sm:col-span-2 min-w-0">
                      <label className="block sm:hidden text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
                        Qtd
                      </label>
                      <input
                        type="number"
                        min={1}
                        required
                        value={it.quantidade}
                        onChange={(e) =>
                          updateDraftItem(it.key, { quantidade: Math.max(1, parseInt(e.target.value, 10) || 1) })
                        }
                        className="w-full h-9 px-2 rounded-lg bg-[#000000] border border-white/[0.14] text-xs text-white text-center focus:border-emerald-500 focus:outline-none"
                      />
                    </div>
                    <div className="col-span-5 sm:col-span-2 min-w-0">
                      <label className="block sm:hidden text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
                        Unitário (R$)
                      </label>
                      <input
                        type="number"
                        step="0.01"
                        min={0.01}
                        required
                        value={it.preco_unitario}
                        onChange={(e) =>
                          updateDraftItem(it.key, { preco_unitario: parseFloat(e.target.value) || 0 })
                        }
                        className="w-full h-9 px-2 rounded-lg bg-[#000000] border border-white/[0.14] text-xs text-white text-right focus:border-emerald-500 focus:outline-none"
                      />
                    </div>
                    <div className="col-span-2 sm:col-span-2 text-right text-xs font-semibold text-emerald-400 tabular-nums truncate">
                      R$ {formatMoney(it.quantidade * it.preco_unitario)}
                    </div>
                    <div className="col-span-1 flex justify-end">
                      <button
                        type="button"
                        onClick={() => removeDraftItem(it.key)}
                        className="p-1.5 rounded-lg text-rose-400 hover:bg-rose-500/15"
                        title="Remover item"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-end">
            <div className="min-w-0">
              <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5 whitespace-nowrap">
                Desconto (R$)
              </label>
              <input
                type="number"
                step="0.01"
                min={0}
                value={desconto}
                onChange={(e) => setDesconto(Math.max(0, parseFloat(e.target.value) || 0))}
                className="w-full h-11 px-3.5 rounded-xl bg-[#000000] border border-white/[0.16] text-sm text-white focus:border-emerald-500 focus:outline-none"
              />
            </div>

            <div className="min-w-0">
              <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5 whitespace-nowrap">
                Condições de Pagamento
              </label>
              <input
                type="text"
                value={condicoesPagamento}
                onChange={(e) => setCondicoesPagamento(e.target.value)}
                placeholder="Ex: 50% entrada + 50% entrega"
                className="w-full h-11 px-3.5 rounded-xl bg-[#000000] border border-white/[0.16] text-sm text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
              />
            </div>
          </div>

          {desconto > draftBruto && (
            <div className="px-3.5 py-2 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
              O desconto não pode ser maior que o subtotal bruto dos itens (R$ {formatMoney(draftBruto)}).
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5">
              Observações / Garantia
            </label>
            <textarea
              rows={2}
              value={observacoes}
              onChange={(e) => setObservacoes(e.target.value)}
              placeholder="Prazo de entrega, detalhes técnicos, garantia..."
              className="w-full p-3 rounded-xl bg-[#000000] border border-white/[0.16] text-sm text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
            />
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 p-3.5 rounded-2xl bg-emerald-500/10 border border-emerald-500/25">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-300 tabular-nums">
              <span>
                Subtotal Bruto: <strong className="text-white">R$ {formatMoney(draftBruto)}</strong>
              </span>
              {desconto > 0 && (
                <span className="text-rose-400 font-medium">
                  Desconto: - R$ {formatMoney(desconto)}
                </span>
              )}
            </div>
            <div className="text-base font-bold text-emerald-400 tabular-nums">
              Total da Proposta: R$ {formatMoney(draftTotal)}
            </div>
          </div>

          <div className="flex flex-col-reverse sm:flex-row justify-end gap-2.5 pt-3 border-t border-white/[0.16]">
            <button
              type="button"
              onClick={() => setFormModalOpen(false)}
              className="h-11 px-5 rounded-xl bg-[#000000] hover:bg-white/[0.08] text-sm font-semibold text-slate-300 border border-white/[0.16]"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={saving || desconto > draftBruto}
              className="h-11 px-6 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-sm font-bold flex items-center justify-center gap-2"
            >
              <FileText className="w-4 h-4" />
              <span>{saving ? 'Salvando...' : editingOrcamento ? 'Salvar Alterações' : 'Criar Orçamento'}</span>
            </button>
          </div>
        </form>
      </Modal>

      {/* Convert to Sale Modal */}
      <Modal
        isOpen={Boolean(convertModalTarget)}
        onClose={() => setConvertModalTarget(null)}
        maxWidth="lg"
        title={
          convertModalTarget
            ? `Fechar Venda — #ORC-${String(convertModalTarget.numero).padStart(4, '0')}`
            : 'Fechar Venda'
        }
        subtitle="Confirme o pagamento para baixar estoque e lançar no financeiro."
      >
        {convertModalTarget && (
          <form onSubmit={handleConfirmConvert} className="space-y-4">
            <div className="p-3.5 rounded-xl bg-[#000000] border border-white/[0.16] flex items-center justify-between">
              <div>
                <div className="text-xs text-slate-400">Cliente</div>
                <div className="font-bold text-sm text-white">{convertModalTarget.cliente_nome}</div>
              </div>
              <div className="text-right">
                <div className="text-xs text-slate-400">Valor Líquido</div>
                <div className="text-lg font-bold text-emerald-400">
                  R$ {formatMoney(convertModalTarget.valor_total)}
                </div>
              </div>
            </div>

            {hasAvulsoInConvert && (
              <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-xs text-amber-300 leading-relaxed">
                Este orçamento possui item/serviço avulso sem produto vinculado. Edite o orçamento para vincular um item cadastrado antes de converter automaticamente.
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1">
                Forma de Pagamento
              </label>
              <Select
                value={convertFormaPagamento}
                onChange={(val) => {
                  setConvertFormaPagamento(val as FormaPagamento);
                  setConvertIdempotencyKey(generateUuid());
                }}
                options={[
                  { value: 'PIX', label: 'PIX' },
                  { value: 'DINHEIRO', label: 'Dinheiro' },
                  { value: 'CARTAO_CREDITO', label: 'Cartão de Crédito' },
                  { value: 'CARTAO_DEBITO', label: 'Cartão de Débito' },
                  { value: 'CREDIARIO', label: 'Crediário (Fiado)' },
                  { value: 'CREDITO_LOJA', label: 'Vale-Crédito (Crédito em Loja)' },
                ]}
              />
            </div>

            {(convertFormaPagamento === 'CREDIARIO' ||
              convertFormaPagamento === 'CREDITO_LOJA' ||
              !convertModalTarget.cliente_id) && (
              <div>
                <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1">
                  Vincular Cliente Cadastrado{' '}
                  {convertFormaPagamento === 'CREDIARIO' || convertFormaPagamento === 'CREDITO_LOJA'
                    ? '*'
                    : '(Opcional)'}
                </label>
                <Select
                  value={convertClienteId}
                  onChange={(val) => {
                    setConvertClienteId(val);
                    setConvertIdempotencyKey(generateUuid());
                  }}
                  options={[
                    { value: '', label: '-- Sem cliente vinculado --' },
                    ...clientes.map((c) => ({ value: c.id, label: c.nome })),
                  ]}
                />
              </div>
            )}

            <div className="flex flex-col-reverse sm:flex-row justify-end gap-2.5 pt-2 border-t border-white/[0.16]">
              <button
                type="button"
                onClick={() => setConvertModalTarget(null)}
                className="h-11 px-5 rounded-xl bg-[#000000] hover:bg-white/[0.08] text-sm font-semibold text-slate-300 border border-white/[0.16]"
              >
                Voltar
              </button>
              <button
                type="submit"
                disabled={converting || hasAvulsoInConvert}
                className="h-11 px-6 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-white text-sm font-bold flex items-center justify-center gap-2"
              >
                <ShoppingBag className="w-4 h-4" />
                <span>{converting ? 'Convertendo...' : 'Confirmar e Gerar Venda'}</span>
              </button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
};
