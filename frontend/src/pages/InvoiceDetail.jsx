import React, { useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import {
  ArrowLeft,
  AlertTriangle,
  Check,
  X,
  FileText,
  Globe,
  ShieldCheck,
} from 'lucide-react';
import {
  getInvoice,
  getValidationHistory,
  getConversionHistory,
  reviewInvoice,
} from '../services/api';
import AmountDisplay from '../components/AmountDisplay';
import StatusBadge from '../components/StatusBadge';
import { formatMoney } from '../utils/format';

export default function InvoiceDetail() {
  const { id } = useParams();
  const [activeTab, setActiveTab] = useState('overview');
  const [notes, setNotes] = useState('');
  const queryClient = useQueryClient();

  const { data: invoice, isLoading } = useQuery({
    queryKey: ['invoice', id],
    queryFn: () => getInvoice(id),
  });

  const { data: validations = [] } = useQuery({
    queryKey: ['validations', id],
    queryFn: () => getValidationHistory(id),
  });

  const { data: conversions = [] } = useQuery({
    queryKey: ['conversions', id],
    queryFn: () => getConversionHistory(id),
  });

  const reviewMutation = useMutation({
    mutationFn: ({ action }) => reviewInvoice(id, action, notes || null),
    onSuccess: (_, { action }) => {
      toast.success(`Invoice ${action}d`);
      queryClient.invalidateQueries({ queryKey: ['invoice', id] });
      queryClient.invalidateQueries({ queryKey: ['invoices'] });
      queryClient.invalidateQueries({ queryKey: ['pendingReviews'] });
      queryClient.invalidateQueries({ queryKey: ['purchaseOrders'] });
    },
    onError: (err) => {
      toast.error(err.response?.data?.detail || err.message);
    },
  });

  if (isLoading) {
    return (
      <div className="space-y-4 animate-pulse">
        <div className="h-6 w-32 bg-slate-200 rounded" />
        <div className="h-48 bg-white rounded-xl border border-slate-200" />
      </div>
    );
  }

  if (!invoice) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-sm text-slate-500">
        Invoice not found.
      </div>
    );
  }

  const tabs = [
    { id: 'overview', label: 'Overview & Line Items', icon: FileText, count: invoice.line_items?.length || 0 },
    { id: 'conversions', label: 'FX Audit Trail', icon: Globe, count: conversions.length },
    { id: 'validations', label: 'Validation Runs', icon: ShieldCheck, count: validations.length },
  ];

  return (
    <div className="space-y-6">
      <Link
        to="/invoices"
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-900"
      >
        <ArrowLeft className="w-3.5 h-3.5" /> Back to Invoices
      </Link>

      {/* Header Card */}
      <div className="bg-white rounded-xl border border-slate-200/90 p-6 space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-xl font-bold text-slate-900">
                {invoice.invoice_number || invoice.source_filename || 'Untitled Invoice'}
              </h1>
              <StatusBadge status={invoice.status} />
            </div>
            <p className="text-sm text-slate-500 mt-1">
              {invoice.vendor_name || 'Unknown Vendor'}
              {invoice.vendor_id ? ` • ID: ${invoice.vendor_id}` : ''}
              {invoice.source_filename ? ` • ${invoice.source_filename}` : ''}
            </p>
          </div>
          <div className="text-right text-xs text-slate-500 font-mono">
            <div>PO: {invoice.po_number || '—'}</div>
            <div>Date: {invoice.invoice_date || '—'}</div>
          </div>
        </div>

        {invoice.review_reason && (
          <div className="flex items-start gap-2.5 p-3.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold">Review Reason: </span>
              {invoice.review_reason}
            </div>
          </div>
        )}

        <AmountDisplay invoice={invoice} />

        {/* Inline Review Controls */}
        {invoice.status === 'NEEDS_REVIEW' && (
          <div className="pt-4 border-t border-slate-100 flex flex-col sm:flex-row gap-3 items-stretch sm:items-center">
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Add optional reviewer notes..."
              className="flex-1 px-3 py-2 rounded-lg border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500/20 focus:border-teal-600"
            />
            <div className="flex items-center gap-2">
              <button
                onClick={() => reviewMutation.mutate({ action: 'approve' })}
                disabled={reviewMutation.isPending}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-teal-700 hover:bg-teal-800 text-white text-xs font-semibold transition-colors"
              >
                <Check className="w-3.5 h-3.5" /> Approve
              </button>
              <button
                onClick={() => reviewMutation.mutate({ action: 'reject' })}
                disabled={reviewMutation.isPending}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-rose-200 bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs font-semibold transition-colors"
              >
                <X className="w-3.5 h-3.5" /> Reject
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Tabs */}
      <div className="border-b border-slate-200 flex gap-6">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`pb-3 inline-flex items-center gap-2 text-xs font-semibold border-b-2 transition-colors ${
                active
                  ? 'border-slate-900 text-slate-900'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {tab.label}
              <span className="px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 font-mono text-[10px]">
                {tab.count}
              </span>
            </button>
          );
        })}
      </div>

      {/* Tab Panels */}
      {activeTab === 'overview' && (
        <div className="space-y-4">
          <div className="bg-white rounded-xl border border-slate-200/90 p-5 grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
            <MetaItem label="Invoice Date" value={invoice.invoice_date || '—'} mono />
            <MetaItem label="Due Date" value={invoice.due_date || '—'} mono />
            <MetaItem label="PO Number" value={invoice.po_number || '—'} mono />
            <MetaItem
              label="OCR Confidence"
              value={
                invoice.extraction_confidence
                  ? `${(Number(invoice.extraction_confidence) * 100).toFixed(1)}%`
                  : '—'
              }
              mono
            />
          </div>

          <div className="bg-white rounded-xl border border-slate-200/90 overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-100">
              <h3 className="text-sm font-semibold text-slate-900">Extracted Line Items</h3>
            </div>
            {invoice.line_items?.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-100 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                      <th className="py-2.5 px-4">#</th>
                      <th className="py-2.5 px-4">Description</th>
                      <th className="py-2.5 px-4 text-right">Qty</th>
                      <th className="py-2.5 px-4 text-right">Unit Price</th>
                      <th className="py-2.5 px-4 text-right">Total</th>
                      <th className="py-2.5 px-4">HSN/SAC</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-xs">
                    {invoice.line_items.map((li) => (
                      <tr key={li.id}>
                        <td className="py-3 px-4 font-mono text-slate-400">{li.line_number}</td>
                        <td className="py-3 px-4 font-medium text-slate-900">{li.description || '—'}</td>
                        <td className="py-3 px-4 text-right font-mono tabular-nums">{li.quantity ?? '—'}</td>
                        <td className="py-3 px-4 text-right font-mono tabular-nums">
                          {formatMoney(li.original_unit_price, li.original_currency)}
                        </td>
                        <td className="py-3 px-4 text-right font-mono tabular-nums font-semibold">
                          {formatMoney(li.original_total_price, li.original_currency)}
                        </td>
                        <td className="py-3 px-4 font-mono text-slate-500">{li.hsn_sac_code || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="p-8 text-center text-xs text-slate-400">No line items extracted.</div>
            )}
          </div>
        </div>
      )}

      {activeTab === 'conversions' && (
        <div className="space-y-3">
          {conversions.length === 0 ? (
            <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-xs text-slate-400">
              No FX conversion was required for this invoice.
            </div>
          ) : (
            conversions.map((c) => (
              <div key={c.id} className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-bold font-mono text-slate-900">
                    {c.source_currency} → {c.target_currency}
                  </span>
                  <span className="text-xs font-mono text-slate-500">
                    Rate: {c.exchange_rate} ({c.exchange_rate_date})
                  </span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs pt-2 border-t border-slate-100">
                  <MetaItem label="Source Total" value={formatMoney(c.source_total_amount, c.source_currency)} mono />
                  <MetaItem label="Converted Total" value={formatMoney(c.converted_total_amount, c.target_currency)} mono />
                  <MetaItem label="Provider" value={c.exchange_rate_provider} />
                  <MetaItem label="Policy & Rounding" value={`${c.exchange_rate_date_policy} / ${c.rounding_mode}`} />
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {activeTab === 'validations' && (
        <div className="space-y-3">
          {validations.length === 0 ? (
            <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-xs text-slate-400">
              No validation runs recorded.
            </div>
          ) : (
            validations.map((v) => (
              <div key={v.id} className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <StatusBadge status={v.result === 'PASS' ? 'MATCHED' : v.result} />
                  <span className="text-xs font-mono text-slate-400">
                    {new Date(v.created_at).toLocaleString()}
                  </span>
                </div>
                {v.result_details && <p className="text-xs text-slate-700">{v.result_details}</p>}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs pt-2 border-t border-slate-100">
                  <MetaItem label="Currency" value={v.comparison_currency} mono />
                  <MetaItem
                    label="Invoice Effective"
                    value={formatMoney(v.invoice_effective_total, v.comparison_currency)}
                    mono
                  />
                  <MetaItem
                    label="PO Total"
                    value={v.po_total_amount ? formatMoney(v.po_total_amount, v.comparison_currency) : '—'}
                    mono
                  />
                  <MetaItem
                    label="Discrepancy"
                    value={
                      v.amount_discrepancy != null
                        ? `${formatMoney(v.amount_discrepancy, v.comparison_currency)} (${v.discrepancy_percent ?? 0}%)`
                        : '—'
                    }
                    mono
                  />
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

function MetaItem({ label, value, mono }) {
  return (
    <div>
      <div className="text-[11px] text-slate-400 font-medium">{label}</div>
      <div className={`mt-0.5 font-semibold text-slate-800 ${mono ? 'font-mono tabular-nums' : ''}`}>
        {value}
      </div>
    </div>
  );
}
