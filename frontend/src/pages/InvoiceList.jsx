import React, { useState, useMemo } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import { Search, X, ArrowUpRight, UploadCloud } from 'lucide-react';
import { listInvoices } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import AmountDisplay from '../components/AmountDisplay';
import { formatMoney } from '../utils/format';

const STATUS_FILTERS = ['', 'NEEDS_REVIEW', 'MATCHED', 'APPROVED', 'REJECTED', 'ERROR'];

export default function InvoiceList() {
  const [search, setSearch] = useState('');
  const [filterCurrency, setFilterCurrency] = useState('');
  const [filterStatus, setFilterStatus] = useState('');
  const [selectedInvoice, setSelectedInvoice] = useState(null);

  const { data: invoices = [], isLoading } = useQuery({
    queryKey: ['invoices', filterCurrency, filterStatus],
    queryFn: () =>
      listInvoices({
        ...(filterCurrency ? { currency: filterCurrency } : {}),
        ...(filterStatus ? { status: filterStatus } : {}),
      }),
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return invoices;
    return invoices.filter(
      (inv) =>
        (inv.invoice_number || '').toLowerCase().includes(q) ||
        (inv.vendor_name || '').toLowerCase().includes(q) ||
        (inv.po_number || '').toLowerCase().includes(q) ||
        (inv.source_filename || '').toLowerCase().includes(q)
    );
  }, [invoices, search]);

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">Invoices</h1>
          <p className="text-sm text-slate-500">
            Click any row to quick-inspect original and converted amounts.
          </p>
        </div>
        <Link
          to="/upload"
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-xs font-semibold text-white transition-colors self-start"
        >
          <UploadCloud className="w-3.5 h-3.5 text-teal-400" />
          Upload Invoice
        </Link>
      </div>

      {/* Search & Filters */}
      <div className="bg-white rounded-xl border border-slate-200/90 p-3.5 flex flex-col md:flex-row gap-3 items-stretch md:items-center justify-between">
        <div className="relative flex-1 max-w-sm">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search invoice #, vendor, PO #..."
            className="w-full pl-9 pr-3 py-1.5 rounded-lg border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500/20 focus:border-teal-600"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={filterCurrency}
            onChange={(e) => setFilterCurrency(e.target.value.toUpperCase())}
            placeholder="Currency (USD)"
            maxLength={3}
            className="w-28 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-mono uppercase focus:outline-none focus:border-teal-600"
          />

          <div className="flex flex-wrap gap-1">
            {STATUS_FILTERS.map((st) => (
              <button
                key={st || 'ALL'}
                onClick={() => setFilterStatus(st)}
                className={`px-2.5 py-1 rounded-md text-xs font-medium transition-colors ${
                  filterStatus === st
                    ? 'bg-slate-900 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {st ? st.replace('_', ' ') : 'All'}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Table */}
      <div className="bg-white rounded-xl border border-slate-200/90 overflow-hidden">
        {isLoading ? (
          <div className="p-8 space-y-3 animate-pulse">
            {[1, 2, 3, 4].map((n) => (
              <div key={n} className="h-10 bg-slate-100 rounded" />
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <div className="p-12 text-center text-sm text-slate-400">
            No invoices match your filters.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200/80 bg-slate-50/70 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <th className="py-3 px-4">Invoice / Vendor</th>
                  <th className="py-3 px-4">Original</th>
                  <th className="py-3 px-4">Converted</th>
                  <th className="py-3 px-4">PO #</th>
                  <th className="py-3 px-4">Date</th>
                  <th className="py-3 px-4 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-sm">
                {filtered.map((inv) => (
                  <tr
                    key={inv.id}
                    onClick={() => setSelectedInvoice(inv)}
                    className="hover:bg-slate-50 cursor-pointer transition-colors"
                  >
                    <td className="py-3.5 px-4">
                      <div className="font-semibold text-slate-900">
                        {inv.invoice_number || inv.source_filename || 'Untitled'}
                      </div>
                      <div className="text-xs text-slate-500">{inv.vendor_name || '—'}</div>
                    </td>
                    <td className="py-3.5 px-4 font-mono tabular-nums text-xs font-medium text-slate-900">
                      {formatMoney(inv.original_amounts?.total_amount, inv.original_amounts?.currency)}
                    </td>
                    <td className="py-3.5 px-4 font-mono tabular-nums text-xs text-slate-600">
                      {inv.converted_amounts
                        ? formatMoney(inv.converted_amounts.total_amount, inv.converted_amounts.currency)
                        : '—'}
                    </td>
                    <td className="py-3.5 px-4 font-mono text-xs text-slate-600">
                      {inv.po_number || '—'}
                    </td>
                    <td className="py-3.5 px-4 font-mono text-xs text-slate-500">
                      {inv.invoice_date || '—'}
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <StatusBadge status={inv.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Quick-Inspect Slide-Over Drawer */}
      <AnimatePresence>
        {selectedInvoice && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setSelectedInvoice(null)}
              className="fixed inset-0 bg-slate-900/30 backdrop-blur-[1px] z-40"
            />
            <motion.div
              initial={{ x: '100%' }}
              animate={{ x: 0 }}
              exit={{ x: '100%' }}
              transition={{ type: 'spring', damping: 30, stiffness: 320 }}
              className="fixed inset-y-0 right-0 w-full max-w-lg bg-white border-l border-slate-200 shadow-2xl z-50 flex flex-col"
            >
              <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
                <div>
                  <h3 className="text-base font-bold text-slate-900">
                    {selectedInvoice.invoice_number || selectedInvoice.source_filename || 'Invoice'}
                  </h3>
                  <p className="text-xs text-slate-500">{selectedInvoice.vendor_name || 'Unknown vendor'}</p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={selectedInvoice.status} />
                  <button
                    onClick={() => setSelectedInvoice(null)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              </div>

              <div className="flex-1 overflow-y-auto p-6 space-y-5">
                {selectedInvoice.review_reason && (
                  <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
                    <strong>Note:</strong> {selectedInvoice.review_reason}
                  </div>
                )}

                <AmountDisplay invoice={selectedInvoice} />

                <div className="rounded-xl border border-slate-200 divide-y divide-slate-100 text-xs">
                  <DrawerRow label="PO Number" value={selectedInvoice.po_number || '—'} mono />
                  <DrawerRow label="Invoice Date" value={selectedInvoice.invoice_date || '—'} mono />
                  <DrawerRow label="Due Date" value={selectedInvoice.due_date || '—'} mono />
                  <DrawerRow label="Source File" value={selectedInvoice.source_filename || '—'} />
                  <DrawerRow
                    label="Extraction Confidence"
                    value={
                      selectedInvoice.extraction_confidence
                        ? `${(Number(selectedInvoice.extraction_confidence) * 100).toFixed(0)}%`
                        : '—'
                    }
                    mono
                  />
                </div>
              </div>

              <div className="px-6 py-4 border-t border-slate-200 bg-slate-50 flex justify-end">
                <Link
                  to={`/invoices/${selectedInvoice.id}`}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-xs font-semibold text-white"
                >
                  Open Full Detail & Audit Trail <ArrowUpRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}

function DrawerRow({ label, value, mono }) {
  return (
    <div className="flex items-center justify-between px-4 py-2.5">
      <span className="text-slate-500">{label}</span>
      <span className={`font-medium text-slate-900 ${mono ? 'font-mono' : ''}`}>{value}</span>
    </div>
  );
}
