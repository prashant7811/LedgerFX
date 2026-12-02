import React, { useMemo } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Cell,
} from 'recharts';
import {
  FileText,
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  ArrowUpRight,
  UploadCloud,
} from 'lucide-react';
import { listInvoices, listPendingReviews, listPurchaseOrders } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import { formatMoney } from '../utils/format';

const BAR_COLORS = ['#0D9488', '#0F172A', '#6366F1', '#D97706', '#0284C7', '#E11D48'];

export default function Dashboard() {
  const { data: invoices = [], isLoading: invLoading } = useQuery({
    queryKey: ['invoices'],
    queryFn: () => listInvoices(),
  });

  const { data: reviews = [] } = useQuery({
    queryKey: ['pendingReviews'],
    queryFn: listPendingReviews,
  });

  const { data: pos = [] } = useQuery({
    queryKey: ['purchaseOrders'],
    queryFn: () => listPurchaseOrders(),
  });

  const metrics = useMemo(() => {
    const matchedOrApproved = invoices.filter(
      (i) => i.status === 'MATCHED' || i.status === 'APPROVED'
    ).length;
    const fxConverted = invoices.filter((i) => i.conversion_info?.conversion_needed).length;

    // Group by original currency
    const currencyMap = {};
    invoices.forEach((inv) => {
      const code = inv.original_amounts?.currency || 'UNK';
      currencyMap[code] = (currencyMap[code] || 0) + 1;
    });
    const currencyChart = Object.entries(currencyMap).map(([currency, count]) => ({
      currency,
      count,
    }));

    return {
      total: invoices.length,
      needsReview: reviews.length,
      matchedOrApproved,
      fxConverted,
      openPOs: pos.filter((p) => p.status === 'OPEN').length,
      currencyChart,
    };
  }, [invoices, reviews, pos]);

  if (invLoading) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="h-8 w-48 bg-slate-200 rounded" />
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="h-28 bg-white rounded-xl border border-slate-200" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">
            Reconciliation Overview
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Multi-currency invoice extraction, FX conversion, and PO matching.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Link
            to="/purchase-orders"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700 transition-colors"
          >
            <ClipboardList className="w-3.5 h-3.5" />
            Manage POs
          </Link>
          <Link
            to="/upload"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-xs font-semibold text-white transition-colors"
          >
            <UploadCloud className="w-3.5 h-3.5 text-teal-400" />
            Process Invoice
          </Link>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          label="Total Invoices"
          value={metrics.total}
          sub={`${metrics.fxConverted} with FX conversion`}
          icon={FileText}
          to="/invoices"
        />
        <KpiCard
          label="Needs Review"
          value={metrics.needsReview}
          sub={metrics.needsReview > 0 ? 'Requires manual sign-off' : 'All caught up'}
          icon={AlertTriangle}
          highlight={metrics.needsReview > 0 ? 'amber' : undefined}
          to="/review"
        />
        <KpiCard
          label="Matched / Approved"
          value={metrics.matchedOrApproved}
          sub="Reconciled against PO"
          icon={CheckCircle2}
          highlight="teal"
          to="/invoices"
        />
        <KpiCard
          label="Open Purchase Orders"
          value={metrics.openPOs}
          sub={`${pos.length} total POs`}
          icon={ClipboardList}
          to="/purchase-orders"
        />
      </div>

      {/* Charts + Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Currency Breakdown Chart */}
        <div className="bg-white rounded-xl border border-slate-200/90 p-5 flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Invoices by Currency</h2>
              <p className="text-xs text-slate-500">ISO 4217 extracted currencies</p>
            </div>
          </div>

          {metrics.currencyChart.length === 0 ? (
            <div className="flex-1 flex items-center justify-center py-12 text-xs text-slate-400">
              Upload invoices to see currency distribution
            </div>
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={metrics.currencyChart} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
                  <XAxis
                    dataKey="currency"
                    tick={{ fontSize: 11, fill: '#64748B', fontFamily: 'JetBrains Mono' }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    allowDecimals={false}
                    tick={{ fontSize: 11, fill: '#64748B' }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    cursor={{ fill: '#F1F5F9' }}
                    contentStyle={{
                      borderRadius: '8px',
                      border: '1px solid #E2E8F0',
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="count" radius={[6, 6, 0, 0]} maxBarSize={44}>
                    {metrics.currencyChart.map((_, idx) => (
                      <Cell key={idx} fill={BAR_COLORS[idx % BAR_COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Recent Invoices */}
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200/90 overflow-hidden flex flex-col">
          <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Recent Invoices</h2>
              <p className="text-xs text-slate-500">Latest documents processed by the pipeline</p>
            </div>
            <Link
              to="/invoices"
              className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:text-teal-800"
            >
              View all <ArrowUpRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {invoices.length === 0 ? (
            <div className="p-10 text-center text-sm text-slate-400">
              No invoices processed yet.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-100 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    <th className="py-2.5 px-5">Invoice</th>
                    <th className="py-2.5 px-3">Original</th>
                    <th className="py-2.5 px-3">Converted</th>
                    <th className="py-2.5 px-3">PO</th>
                    <th className="py-2.5 px-5 text-right">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-sm">
                  {invoices.slice(0, 6).map((inv) => (
                    <tr key={inv.id} className="hover:bg-slate-50/80 transition-colors">
                      <td className="py-3 px-5">
                        <Link
                          to={`/invoices/${inv.id}`}
                          className="font-semibold text-slate-900 hover:text-teal-700"
                        >
                          {inv.invoice_number || inv.source_filename || 'Untitled'}
                        </Link>
                        <div className="text-xs text-slate-500 truncate max-w-[180px]">
                          {inv.vendor_name || 'Unknown vendor'}
                        </div>
                      </td>
                      <td className="py-3 px-3 font-mono tabular-nums text-xs font-medium text-slate-800">
                        {formatMoney(inv.original_amounts?.total_amount, inv.original_amounts?.currency)}
                      </td>
                      <td className="py-3 px-3 font-mono tabular-nums text-xs text-slate-600">
                        {inv.converted_amounts
                          ? formatMoney(inv.converted_amounts.total_amount, inv.converted_amounts.currency)
                          : '—'}
                      </td>
                      <td className="py-3 px-3 font-mono text-xs text-slate-600">
                        {inv.po_number || '—'}
                      </td>
                      <td className="py-3 px-5 text-right">
                        <StatusBadge status={inv.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function KpiCard({ label, value, sub, icon: Icon, highlight, to }) {
  const accentRing =
    highlight === 'amber'
      ? 'border-amber-200 bg-amber-50/30'
      : highlight === 'teal'
      ? 'border-teal-200 bg-teal-50/20'
      : 'border-slate-200/90 bg-white';

  return (
    <Link
      to={to}
      className={`group rounded-xl border p-4 transition-all hover:shadow-sm hover:border-slate-300 ${accentRing}`}
    >
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-slate-500">{label}</span>
        <Icon className="w-4 h-4 text-slate-400 group-hover:text-slate-700 transition-colors" />
      </div>
      <div className="mt-2 text-2xl font-bold font-mono tabular-nums text-slate-900">{value}</div>
      <div className="mt-1 text-xs text-slate-500">{sub}</div>
    </Link>
  );
}
