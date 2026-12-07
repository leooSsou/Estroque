import React, { useState, useEffect, useMemo } from 'react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { api } from '../services/api';
import { FinanceiroLancamento } from '../types';
import { BentoCard } from '../components/common/BentoCard';
import { StatCard } from '../components/common/StatCard';
import { Badge } from '../components/common/Badge';
import { Modal } from '../components/common/Modal';
import { Select } from '../components/common/Select';
import {
  ArrowDownRight,
  ArrowUpRight,
  Plus,
  Mail,
  Clock,
  CheckCircle2,
  DollarSign,
  Search,
  X,
} from 'lucide-react';

export const Financeiro: React.FC = () => {
  const { activeLoja } = useAuth();
  const { toast } = useToast();
  const [lancamentos, setLancamentos] = useState<FinanceiroLancamento[]>([]);
  const [loading, setLoading] = useState(true);

  // New expense modal
  const [newExpenseModal, setNewExpenseModal] = useState(false);
  const [despesaValor, setDespesaValor] = useState(250.0);
  const [despesaCategoria, setDespesaCategoria] = useState('Manutenção Predial');
  const [despesaDescricao, setDespesaDescricao] = useState('');
  const [despesaStatus, setDespesaStatus] = useState<'PENDENTE' | 'PAGO'>('PENDENTE');

  const loadData = async () => {
    setLoading(true);
    try {
      const data = await api.getFinanceiro(activeLoja?.id);
      setLancamentos(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [activeLoja]);

  const handleCreateExpense = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      let lojaId = activeLoja?.id;
      if (!lojaId) {
        const lojas = await api.getLojas();
        if (lojas.length > 0) lojaId = lojas[0].id;
      }

      await api.registrarDespesa({
        loja_id: lojaId || '11111111-1111-1111-1111-111111111111',
        valor: despesaValor,
        categoria: despesaCategoria,
        status_pagamento: despesaStatus,
        descricao: despesaDescricao || despesaCategoria,
      });

      toast.success('Despesa operacional registrada com sucesso!');
      setNewExpenseModal(false);
      loadData();
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Erro ao registrar despesa.';
      toast.error(msg);
    }
  };

  const handleQuitarLancamento = async (lancamento: FinanceiroLancamento) => {
    try {
      await api.quitarLancamento(lancamento.id);
      toast.success(
        `Baixa realizada! Lançamento "${lancamento.descricao || lancamento.categoria}" marcado como PAGO.`
      );
      await loadData();
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Erro ao dar baixa no lançamento.';
      toast.error(msg);
    }
  };

  const [search, setSearch] = useState('');
  const [tipoFilter, setTipoFilter] = useState<'TODOS' | 'RECEITA' | 'DESPESA' | 'PENDENTE'>('TODOS');

  // Compute counts
  const counts = useMemo(() => {
    let receitas = 0;
    let despesas = 0;
    let pendentes = 0;
    for (const l of lancamentos) {
      if (l.tipo === 'RECEITA') receitas++;
      else if (l.tipo === 'DESPESA') despesas++;
      if (l.status_pagamento === 'PENDENTE') pendentes++;
    }
    return {
      todos: lancamentos.length,
      receitas,
      despesas,
      pendentes,
    };
  }, [lancamentos]);

  const filteredLancamentos = useMemo(() => {
    return lancamentos.filter((l) => {
      const q = search.toLowerCase();
      const match =
        (l.descricao || '').toLowerCase().includes(q) ||
        (l.categoria || '').toLowerCase().includes(q);
      if (tipoFilter === 'PENDENTE' && l.status_pagamento !== 'PENDENTE') return false;
      if (tipoFilter !== 'TODOS' && tipoFilter !== 'PENDENTE' && l.tipo !== tipoFilter) return false;
      return match;
    });
  }, [lancamentos, search, tipoFilter]);

  const {
    totalReceitasPagas,
    totalDespesasPagas,
    totalAReceber,
    totalAPagar,
    saldoLiquido,
  } = useMemo(() => {
    let receitasPagas = 0;
    let despesasPagas = 0;
    let aReceber = 0;
    let aPagar = 0;

    for (const l of lancamentos) {
      if (l.tipo === 'RECEITA') {
        if (l.status_pagamento === 'PAGO') receitasPagas += l.valor;
        else aReceber += l.valor;
      } else if (l.tipo === 'DESPESA') {
        if (l.status_pagamento === 'PAGO') despesasPagas += l.valor;
        else aPagar += l.valor;
      }
    }

    return {
      totalReceitasPagas: receitasPagas,
      totalDespesasPagas: despesasPagas,
      totalAReceber: aReceber,
      totalAPagar: aPagar,
      saldoLiquido: receitasPagas - despesasPagas,
    };
  }, [lancamentos]);

  const formatMoney = (val: number) =>
    val.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">
            Gestão Financeira
          </h1>
        </div>

        <button
          onClick={() => setNewExpenseModal(true)}
          className="w-full sm:w-auto px-5 py-2.5 rounded-full bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs shadow-md shadow-emerald-600/25 transition-all flex items-center justify-center gap-2 active:scale-95"
        >
          <Plus className="w-4 h-4" />
          <span>Nova Despesa</span>
        </button>
      </div>

      {/* Financial KPIs */}
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 sm:gap-4">
        <StatCard
          title="Receitas (Recebidas)"
          value={`R$ ${formatMoney(totalReceitasPagas)}`}
          icon={ArrowDownRight}
          color="emerald"
          badge={{
            text: totalAReceber > 0 ? `+ R$ ${formatMoney(totalAReceber)} a receber` : 'Realizado',
            trend: totalAReceber > 0 ? 'warning' : 'up',
          }}
        />

        <StatCard
          title="Despesas (Pagas)"
          value={`R$ ${formatMoney(totalDespesasPagas)}`}
          icon={ArrowUpRight}
          color="rose"
          badge={{
            text: totalAPagar > 0 ? `R$ ${formatMoney(totalAPagar)} a pagar` : 'Em dia',
            trend: totalAPagar > 0 ? 'warning' : 'neutral',
          }}
        />

        <div className="col-span-2 sm:col-span-1">
          <StatCard
            title="Saldo em Caixa"
            value={`R$ ${formatMoney(saldoLiquido)}`}
            icon={DollarSign}
            color={saldoLiquido >= 0 ? 'emerald' : 'rose'}
            badge={{ text: saldoLiquido >= 0 ? '+ Superávit' : 'Déficit', trend: saldoLiquido >= 0 ? 'up' : 'warning' }}
          />
        </div>
      </div>

      {/* Main Grid: Entries Table & Celery Routine Widget */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Entries Table (7 cols) */}
        <div className="lg:col-span-8 space-y-4">
          {/* High-Resolution Filter and Search Bar */}
          <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 p-3.5 rounded-2xl bg-[#000000] border border-white/[0.16] shadow-lg">
            <div className="relative flex-1 group">
              <Search className="w-5 h-5 text-slate-400 group-focus-within:text-emerald-400 absolute left-4 top-3 transition-colors duration-200 pointer-events-none" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Buscar por descrição ou categoria..."
                className="w-full pl-12 pr-10 py-2.5 rounded-xl bg-[#000000] border border-white/[0.16] text-sm font-medium text-white placeholder-slate-500 focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 focus:outline-none transition-all duration-200"
              />
              {search && (
                <button
                  onClick={() => setSearch('')}
                  className="absolute right-3.5 top-2.5 text-slate-400 hover:text-white p-0.5 rounded-full hover:bg-white/[0.1] transition-all active:scale-90"
                  title="Limpar busca"
                >
                  <X className="w-4 h-4" />
                </button>
              )}
            </div>

            <div className="flex items-center gap-1.5 p-1 sm:p-1.5 rounded-xl bg-[#000000] border border-white/[0.16] overflow-x-auto table-scrollbar max-w-full">
              <button
                onClick={() => setTipoFilter('TODOS')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 flex items-center gap-1.5 whitespace-nowrap flex-shrink-0 active:scale-95 ${
                  tipoFilter === 'TODOS'
                    ? 'bg-emerald-600 text-white shadow-md shadow-emerald-600/25 font-bold scale-[1.02]'
                    : 'text-slate-400 hover:text-white hover:bg-white/[0.04]'
                }`}
              >
                <span>Todos</span>
                <span className={`px-1.5 py-0.5 rounded-full text-[11px] font-bold ${tipoFilter === 'TODOS' ? 'bg-black/30 text-white' : 'bg-[#000000] text-slate-300 border border-white/[0.16]'}`}>
                  {counts.todos}
                </span>
              </button>

              <button
                onClick={() => setTipoFilter('RECEITA')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 flex items-center gap-1.5 whitespace-nowrap flex-shrink-0 active:scale-95 ${
                  tipoFilter === 'RECEITA'
                    ? 'bg-emerald-600 text-white shadow-md shadow-emerald-600/25 font-bold scale-[1.02]'
                    : 'text-slate-400 hover:text-white hover:bg-white/[0.04]'
                }`}
              >
                <span>Receitas</span>
                <span className={`px-1.5 py-0.5 rounded-full text-[11px] font-bold ${tipoFilter === 'RECEITA' ? 'bg-black/30 text-white' : 'bg-[#000000] text-slate-300 border border-white/[0.16]'}`}>
                  {counts.receitas}
                </span>
              </button>

              <button
                onClick={() => setTipoFilter('DESPESA')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 flex items-center gap-1.5 whitespace-nowrap flex-shrink-0 active:scale-95 ${
                  tipoFilter === 'DESPESA'
                    ? 'bg-rose-600 text-white shadow-md shadow-rose-600/25 font-bold scale-[1.02]'
                    : 'text-slate-400 hover:text-white hover:bg-white/[0.04]'
                }`}
              >
                <span>Despesas</span>
                <span className={`px-1.5 py-0.5 rounded-full text-[11px] font-bold ${tipoFilter === 'DESPESA' ? 'bg-black/30 text-white' : 'bg-[#000000] text-slate-300 border border-white/[0.16]'}`}>
                  {counts.despesas}
                </span>
              </button>

              <button
                onClick={() => setTipoFilter('PENDENTE')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 flex items-center gap-1.5 whitespace-nowrap flex-shrink-0 active:scale-95 ${
                  tipoFilter === 'PENDENTE'
                    ? 'bg-amber-600 text-white shadow-md shadow-amber-600/25 font-bold scale-[1.02]'
                    : 'text-slate-400 hover:text-white hover:bg-white/[0.04]'
                }`}
              >
                <span>Pendentes</span>
                <span className={`px-1.5 py-0.5 rounded-full text-[11px] font-bold ${tipoFilter === 'PENDENTE' ? 'bg-black/30 text-white' : 'bg-[#000000] text-slate-300 border border-white/[0.16]'}`}>
                  {counts.pendentes}
                </span>
              </button>
            </div>
          </div>

          <BentoCard
            title="Lançamentos & Extrato Contábil"
          >
            {/* Desktop Table View */}
            <div className="hidden sm:block overflow-x-auto table-scrollbar pb-2">
              <table className="w-full text-left min-w-[950px]">
                <thead className="bg-[#000000] border-b border-white/[0.16]">
                  <tr className="text-xs font-bold uppercase tracking-wider text-slate-400 whitespace-nowrap">
                    <th className="py-3.5 px-4">Data</th>
                    <th className="py-3.5 px-4 text-center">Tipo</th>
                    <th className="py-3.5 px-4">Descrição</th>
                    <th className="py-3.5 px-4">Categoria</th>
                    <th className="py-3.5 px-4 text-center">Status</th>
                    <th className="py-3.5 px-4 text-right">Valor</th>
                    <th className="py-3.5 px-4 text-center">Ações</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.14]">
                  {filteredLancamentos.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-xs text-slate-500">
                        Nenhum lançamento financeiro encontrado para os filtros selecionados.
                      </td>
                    </tr>
                  ) : (
                    filteredLancamentos.map((l) => (
                      <tr key={l.id} className="hover:bg-white/[0.04] transition-colors group whitespace-nowrap">
                        <td className="py-3.5 px-4 text-xs font-semibold text-slate-400 whitespace-nowrap">
                          {new Date(l.data_lancamento).toLocaleDateString('pt-BR')}
                        </td>
                        <td className="py-3.5 px-4 text-center whitespace-nowrap">
                          <Badge variant={l.tipo === 'RECEITA' ? 'emerald' : 'danger'}>
                            {l.tipo}
                          </Badge>
                        </td>
                        <td className="py-3.5 px-4 font-bold text-sm text-white group-hover:text-emerald-400 transition-colors whitespace-nowrap">
                          {l.descricao || l.categoria}
                        </td>
                        <td className="py-3.5 px-4 text-xs text-slate-400 whitespace-nowrap">
                          {l.categoria}
                        </td>
                        <td className="py-3.5 px-4 text-center whitespace-nowrap">
                          <Badge variant={l.status_pagamento === 'PAGO' ? 'emerald' : 'amber'}>
                            {l.status_pagamento === 'PAGO'
                              ? 'Liquidado'
                              : l.tipo === 'RECEITA'
                              ? 'A Receber'
                              : 'A Pagar'}
                          </Badge>
                        </td>
                        <td
                          className={`py-3.5 px-4 text-sm font-bold text-right whitespace-nowrap ${
                            l.tipo === 'RECEITA' ? 'text-emerald-400' : 'text-rose-400'
                          }`}
                        >
                          {l.tipo === 'RECEITA' ? '+' : '-'} {l.valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })}
                        </td>
                        <td className="py-3.5 px-4 text-center whitespace-nowrap">
                          {l.status_pagamento === 'PENDENTE' ? (
                            l.tipo === 'RECEITA' && l.categoria === 'Venda de Produtos' ? (
                              <span
                                className="text-xs font-semibold text-amber-300/90 inline-flex items-center gap-1"
                                title="Recebimento de crediário deve ser registrado na tela de Contatos para atualizar o saldo devedor"
                              >
                                <Clock className="w-3.5 h-3.5 text-amber-400" />
                                Receber em Contatos
                              </span>
                            ) : (
                              <button
                                type="button"
                                onClick={() => handleQuitarLancamento(l)}
                                className="px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs inline-flex items-center gap-1.5 shadow-md shadow-emerald-600/20 active:scale-95 transition-all cursor-pointer"
                                title="Quitar lançamento e marcar como PAGO"
                              >
                                <CheckCircle2 className="w-3.5 h-3.5" />
                                <span>{l.tipo === 'RECEITA' ? 'Dar Baixa (Receber)' : 'Dar Baixa (Pagar)'}</span>
                              </button>
                            )
                          ) : (
                            <span className="text-xs font-semibold text-emerald-400/80 inline-flex items-center gap-1">
                              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                              Pago
                            </span>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {/* Mobile Card List View */}
            <div className="block sm:hidden space-y-3">
              {filteredLancamentos.length === 0 ? (
                <div className="py-8 text-center text-xs text-slate-500">
                  Nenhum lançamento financeiro encontrado para os filtros selecionados.
                </div>
              ) : (
                filteredLancamentos.map((l) => (
                  <div
                    key={l.id}
                    className="p-3.5 rounded-xl bg-[#000000] border border-white/[0.16] space-y-2.5 hover:border-white/[0.24] transition-all"
                  >
                    {/* Header: Date + Badges */}
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <div className="flex items-center gap-2">
                        <Badge variant={l.tipo === 'RECEITA' ? 'emerald' : 'danger'}>
                          {l.tipo}
                        </Badge>
                        <span className="text-slate-400 font-medium text-[11px]">
                          {new Date(l.data_lancamento).toLocaleDateString('pt-BR')}
                        </span>
                      </div>

                      <Badge variant={l.status_pagamento === 'PAGO' ? 'emerald' : 'amber'}>
                        {l.status_pagamento === 'PAGO'
                          ? 'Liquidado'
                          : l.tipo === 'RECEITA'
                          ? 'A Receber'
                          : 'A Pagar'}
                      </Badge>
                    </div>

                    {/* Content: Description & Category */}
                    <div className="min-w-0">
                      <div className="font-bold text-sm text-white truncate">
                        {l.descricao || l.categoria}
                      </div>
                      <div className="text-xs text-slate-400 truncate mt-0.5">
                        {l.categoria}
                      </div>
                    </div>

                    {/* Footer: Amount & Action */}
                    <div className="flex items-center justify-between gap-2 pt-2 border-t border-white/[0.14]">
                      <div>
                        <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 block">
                          Valor
                        </span>
                        <span
                          className={`text-base font-bold ${
                            l.tipo === 'RECEITA' ? 'text-emerald-400' : 'text-rose-400'
                          }`}
                        >
                          {l.tipo === 'RECEITA' ? '+' : '-'} {l.valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })}
                        </span>
                      </div>

                      <div>
                        {l.status_pagamento === 'PENDENTE' ? (
                          l.tipo === 'RECEITA' && l.categoria === 'Venda de Produtos' ? (
                            <span
                              className="text-xs font-semibold text-amber-300/90 inline-flex items-center gap-1"
                              title="Recebimento de crediário deve ser registrado na tela de Contatos para atualizar o saldo devedor"
                            >
                              <Clock className="w-3.5 h-3.5 text-amber-400" />
                              Receber em Contatos
                            </span>
                          ) : (
                            <button
                              type="button"
                              onClick={() => handleQuitarLancamento(l)}
                              className="px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs inline-flex items-center gap-1.5 shadow-md shadow-emerald-600/20 active:scale-95 transition-all cursor-pointer"
                              title="Quitar lançamento e marcar como PAGO"
                            >
                              <CheckCircle2 className="w-3.5 h-3.5" />
                              <span>{l.tipo === 'RECEITA' ? 'Dar Baixa (Receber)' : 'Dar Baixa (Pagar)'}</span>
                            </button>
                          )
                        ) : (
                          <span className="text-xs font-semibold text-emerald-400/80 inline-flex items-center gap-1">
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                            Pago
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </BentoCard>
        </div>

        {/* Celery Automated Daily Close Widget (4 cols) */}
        <div className="lg:col-span-4 space-y-4">
          <BentoCard
            title="Fechamento Diário"
          >
            <div className="space-y-4 pt-1">
              <div className="p-3.5 sm:p-4 rounded-xl bg-[#000000] border border-white/[0.16] space-y-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="flex items-center gap-1.5 text-emerald-400 font-semibold">
                    <Clock className="w-3.5 h-3.5 flex-shrink-0" /> Próxima Execução
                  </span>
                  <span className="text-slate-400">Hoje às 23:59:00</span>
                </div>

                <div className="border-t border-white/[0.16] pt-2.5 text-xs text-slate-300 space-y-2">
                  <div className="flex items-start gap-2">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0 mt-0.5" />
                    <span>Totalização de vendas por forma de pagamento</span>
                  </div>
                  <div className="flex items-start gap-2">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0 mt-0.5" />
                    <span>Cálculo de CMV e Lucro Bruto do dia</span>
                  </div>
                  <div className="flex items-start gap-2">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0 mt-0.5" />
                    <span>Alerta de itens em ruptura e estoque crítico</span>
                  </div>
                  <div className="flex items-start gap-2">
                    <Mail className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0 mt-0.5" />
                    <span>Disparo de e-mail executivo ao proprietário</span>
                  </div>
                </div>
              </div>

              <div className="p-3 rounded-xl bg-[#000000] border border-white/[0.16] text-xs text-slate-400 leading-relaxed">
                O envio automático por e-mail ao proprietário é executado pela rotina agendada no servidor quando o serviço SMTP estiver configurado.
              </div>
            </div>
          </BentoCard>
        </div>
      </div>

      {/* New Expense Modal */}
      <Modal
        isOpen={newExpenseModal}
        onClose={() => setNewExpenseModal(false)}
        title="Registrar Despesa Operacional"
      >
        <form onSubmit={handleCreateExpense} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5">
              Categoria
            </label>
            <Select
              value={despesaCategoria}
              onChange={(val) => setDespesaCategoria(val)}
              options={[
                { value: 'Aluguel & Condomínio', label: 'Aluguel & Condomínio' },
                { value: 'Energia Elétrica & Internet', label: 'Energia Elétrica & Internet' },
                { value: 'Folha de Pagamento', label: 'Folha de Pagamento' },
                { value: 'Manutenção Predial', label: 'Manutenção Predial' },
                { value: 'Logística & Frete', label: 'Logística & Frete' },
                { value: 'Marketing & Anúncios', label: 'Marketing & Anúncios' },
              ]}
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5">
              Descrição / Detalhes
            </label>
            <input
              type="text"
              required
              value={despesaDescricao}
              onChange={(e) => setDespesaDescricao(e.target.value)}
              placeholder="Ex: Pagamento da fatura de energia CPFL"
              className="w-full h-11 px-3.5 rounded-xl bg-[#000000] border border-white/[0.16] text-sm text-white placeholder-slate-500 focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 focus:outline-none transition-all"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5">
                Valor (R$)
              </label>
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                value={despesaValor}
                onChange={(e) => setDespesaValor(parseFloat(e.target.value) || 0)}
                className="w-full h-11 px-3.5 rounded-xl bg-[#000000] border border-white/[0.16] text-sm text-white focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 focus:outline-none transition-all"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5">
                Status Pagamento
              </label>
              <Select
                value={despesaStatus}
                onChange={(val) => setDespesaStatus(val as 'PENDENTE' | 'PAGO')}
                options={[
                  { value: 'PENDENTE', label: 'A Pagar (Pendente)' },
                  { value: 'PAGO', label: 'Liquidado (Pago Imediatamente)' },
                ]}
              />
            </div>
          </div>

          <div className="flex flex-col-reverse sm:flex-row items-stretch sm:items-center justify-end gap-2.5 sm:gap-3 pt-4 border-t border-white/[0.16]">
            <button
              type="button"
              onClick={() => setNewExpenseModal(false)}
              className="h-11 px-5 rounded-xl bg-[#000000] hover:bg-white/[0.08] text-sm font-semibold text-slate-300 hover:text-white border border-white/[0.16] active:scale-95 transition-all text-center"
            >
              Cancelar
            </button>
            <button
              type="submit"
              className="h-11 px-6 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-bold shadow-md shadow-emerald-600/25 active:scale-95 transition-all text-center"
            >
              Lançar Despesa
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
