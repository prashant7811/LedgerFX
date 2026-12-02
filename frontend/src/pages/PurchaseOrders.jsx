import React, { useState, useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import { toast } from 'sonner';
import { Plus, FileJson, X, UploadCloud } from 'lucide-react';
import {
  listPurchaseOrders,
  createPurchaseOrder,
  bulkCreatePurchaseOrders,
  uploadPurchaseOrdersJson,
} from '../services/api';
import { formatMoney } from '../utils/format';

export default function PurchaseOrders() {
  const [currencyFilter, setCurrencyFilter] = useState('');
  const [modalMode, setModalMode] = useState(null); // 'single' | 'bulk' | null
  const [jsonInput, setJsonInput] = useState('');
  const [jsonFile, setJsonFile] = useState(null);
  const [form, setForm] = useState({
    po_number: '',
    vendor_name: '',
    currency: 'USD',
    subtotal_amount: '',
    tax_amount: '0',
    total_amount: '',
    po_date: new Date().toISOString().slice(0, 10),
    description: '',
  });

  const queryClient = useQueryClient();

  const { data: pos = [], isLoading } = useQuery({
    queryKey: ['purchaseOrders'],
    queryFn: () => listPurchaseOrders(),
  });

  const currencies = useMemo(
    () => [...new Set(pos.map((p) => p.currency))],
    [pos]
  );

  const filteredPOs = useMemo(
    () => (currencyFilter ? pos.filter((p) => p.currency === currencyFilter) : pos),
    [pos, currencyFilter]
  );

  const singleMutation = useMutation({
    mutationFn: (payload) => createPurchaseOrder(payload),
    onSuccess: () => {
      toast.success('Purchase Order created');
      queryClient.invalidateQueries({ queryKey: ['purchaseOrders'] });
      setModalMode(null);
    },
    onError: (err) => {
      toast.error(err.response?.data?.detail || err.message);
    },
  });

  const bulkMutation = useMutation({
    mutationFn: async () => {
      if (jsonFile) {
        return uploadPurchaseOrdersJson(jsonFile);
      }
      const parsed = JSON.parse(jsonInput);
      return bulkCreatePurchaseOrders(parsed);
    },
    onSuccess: (res) => {
      toast.success(`Imported ${res.created_count} POs (${res.skipped_count} skipped)`);
      queryClient.invalidateQueries({ queryKey: ['purchaseOrders'] });
      setModalMode(null);
      setJsonInput('');
      setJsonFile(null);
    },
    onError: (err) => {
      const detail = err.response?.data?.detail;
      toast.error(typeof detail === 'string' ? detail : err.message || 'Invalid JSON');
    },
  });

  const handleSingleSubmit = (e) => {
    e.preventDefault();
    singleMutation.mutate({
      ...form,
      currency: form.currency.toUpperCase(),
      subtotal_amount: parseFloat(form.subtotal_amount),
      tax_amount: parseFloat(form.tax_amount || '0'),
      total_amount: parseFloat(form.total_amount),
    });
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">Purchase Orders</h1>
          <p className="text-sm text-slate-500">
            PO currency defines the target currency for all invoice matching.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setModalMode('bulk')}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700 transition-colors"
          >
            <FileJson className="w-3.5 h-3.5 text-teal-700" />
            Import JSON Array
          </button>
          <button
            onClick={() => setModalMode('single')}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-xs font-semibold text-white transition-colors"
          >
            <Plus className="w-3.5 h-3.5 text-teal-400" />
            New PO
          </button>
        </div>
      </div>

      {/* Currency Filter Pills */}
      {currencies.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            onClick={() => setCurrencyFilter('')}
            className={`px-3 py-1 rounded-full text-xs font-semibold transition-colors ${
              !currencyFilter
                ? 'bg-slate-900 text-white'
                : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50'
            }`}
          >
            All ({pos.length})
          </button>
          {currencies.map((code) => (
            <button
              key={code}
              onClick={() => setCurrencyFilter(code)}
              className={`px-3 py-1 rounded-full text-xs font-mono font-semibold transition-colors ${
                currencyFilter === code
                  ? 'bg-teal-700 text-white'
                  : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50'
              }`}
            >
              {code}
            </button>
          ))}
        </div>
      )}

      {/* PO Table */}
      <div className="bg-white rounded-xl border border-slate-200/90 overflow-hidden">
        {isLoading ? (
          <div className="p-8 space-y-3 animate-pulse">
            {[1, 2, 3].map((n) => (
              <div key={n} className="h-10 bg-slate-100 rounded" />
            ))}
          </div>
        ) : filteredPOs.length === 0 ? (
          <div className="p-12 text-center text-sm text-slate-400">
            No purchase orders found. Create one or import a JSON array.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200/80 bg-slate-50/70 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <th className="py-3 px-4">PO Number</th>
                  <th className="py-3 px-4">Vendor</th>
                  <th className="py-3 px-4">Currency</th>
                  <th className="py-3 px-4 text-right">Total</th>
                  <th className="py-3 px-4 text-right">Remaining</th>
                  <th className="py-3 px-4 w-36">Utilization</th>
                  <th className="py-3 px-4 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-sm">
                {filteredPOs.map((po) => {
                  const total = Number(po.total_amount) || 0;
                  const invoiced = Number(po.total_invoiced_amount) || 0;
                  const pct = total > 0 ? Math.min(100, Math.round((invoiced / total) * 100)) : 0;

                  return (
                    <tr key={po.id} className="hover:bg-slate-50/70 transition-colors">
                      <td className="py-3.5 px-4 font-mono text-xs font-bold text-slate-900">
                        {po.po_number}
                      </td>
                      <td className="py-3.5 px-4 text-xs text-slate-700">{po.vendor_name}</td>
                      <td className="py-3.5 px-4">
                        <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-800 font-mono text-[11px] font-semibold">
                          {po.currency}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-right font-mono tabular-nums text-xs font-medium text-slate-900">
                        {formatMoney(po.total_amount, po.currency)}
                      </td>
                      <td className="py-3.5 px-4 text-right font-mono tabular-nums text-xs text-slate-600">
                        {formatMoney(po.remaining_balance, po.currency)}
                      </td>
                      <td className="py-3.5 px-4">
                        <div className="flex items-center gap-2">
                          <div className="flex-1 h-1.5 bg-slate-100 rounded-full overflow-hidden">
                            <div
                              className="h-full bg-teal-600 rounded-full"
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                          <span className="text-[10px] font-mono text-slate-500 w-8 text-right">
                            {pct}%
                          </span>
                        </div>
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        <span
                          className={`inline-flex px-2 py-0.5 rounded-full text-[11px] font-medium ${
                            po.status === 'OPEN'
                              ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200'
                              : 'bg-slate-100 text-slate-600'
                          }`}
                        >
                          {po.status}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Modal */}
      <AnimatePresence>
        {modalMode && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setModalMode(null)}
              className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs"
            />
            <motion.div
              initial={{ opacity: 0, scale: 0.96, y: 8 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.96, y: 8 }}
              className="relative bg-white rounded-xl border border-slate-200 shadow-2xl w-full max-w-lg p-6 z-10 space-y-4"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-bold text-slate-900">
                  {modalMode === 'single' ? 'Create Purchase Order' : 'Import POs (JSON Array)'}
                </h2>
                <button
                  onClick={() => setModalMode(null)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {modalMode === 'single' ? (
                <form onSubmit={handleSingleSubmit} className="space-y-3">
                  <div className="grid grid-cols-2 gap-3">
                    <Field
                      label="PO Number *"
                      value={form.po_number}
                      onChange={(v) => setForm({ ...form, po_number: v })}
                      placeholder="PO-2026-001"
                      required
                    />
                    <Field
                      label="Vendor Name *"
                      value={form.vendor_name}
                      onChange={(v) => setForm({ ...form, vendor_name: v })}
                      required
                    />
                    <Field
                      label="Currency (ISO 4217) *"
                      value={form.currency}
                      onChange={(v) => setForm({ ...form, currency: v.toUpperCase() })}
                      maxLength={3}
                      required
                    />
                    <Field
                      label="PO Date *"
                      type="date"
                      value={form.po_date}
                      onChange={(v) => setForm({ ...form, po_date: v })}
                      required
                    />
                    <Field
                      label="Subtotal *"
                      type="number"
                      step="0.01"
                      value={form.subtotal_amount}
                      onChange={(v) => setForm({ ...form, subtotal_amount: v })}
                      required
                    />
                    <Field
                      label="Tax Amount"
                      type="number"
                      step="0.01"
                      value={form.tax_amount}
                      onChange={(v) => setForm({ ...form, tax_amount: v })}
                    />
                    <Field
                      label="Total Amount *"
                      type="number"
                      step="0.01"
                      value={form.total_amount}
                      onChange={(v) => setForm({ ...form, total_amount: v })}
                      required
                    />
                    <Field
                      label="Description"
                      value={form.description}
                      onChange={(v) => setForm({ ...form, description: v })}
                    />
                  </div>
                  <div className="pt-2 flex justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => setModalMode(null)}
                      className="px-4 py-2 rounded-lg border border-slate-200 text-xs font-semibold text-slate-600"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      disabled={singleMutation.isPending}
                      className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold"
                    >
                      {singleMutation.isPending ? 'Creating...' : 'Create PO'}
                    </button>
                  </div>
                </form>
              ) : (
                <div className="space-y-4">
                  <label className="flex items-center justify-center gap-2 p-4 rounded-lg border-2 border-dashed border-slate-200 hover:border-teal-500 cursor-pointer text-xs text-slate-600">
                    <UploadCloud className="w-4 h-4 text-teal-600" />
                    <span>{jsonFile ? jsonFile.name : 'Choose a .json file (or paste array below)'}</span>
                    <input
                      type="file"
                      accept=".json,application/json"
                      className="hidden"
                      onChange={(e) => setJsonFile(e.target.files[0] || null)}
                    />
                  </label>

                  {!jsonFile && (
                    <textarea
                      rows={7}
                      value={jsonInput}
                      onChange={(e) => setJsonInput(e.target.value)}
                      placeholder='[{"po_number": "PO-101", "vendor_name": "Acme", "currency": "USD", ...}]'
                      className="w-full p-3 rounded-lg border border-slate-200 font-mono text-xs focus:outline-none focus:ring-2 focus:ring-teal-500/20 focus:border-teal-600"
                    />
                  )}

                  <div className="flex justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => setModalMode(null)}
                      className="px-4 py-2 rounded-lg border border-slate-200 text-xs font-semibold text-slate-600"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={() => bulkMutation.mutate()}
                      disabled={bulkMutation.isPending || (!jsonFile && !jsonInput.trim())}
                      className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 disabled:opacity-50 text-white text-xs font-semibold"
                    >
                      {bulkMutation.isPending ? 'Importing...' : 'Import POs'}
                    </button>
                  </div>
                </div>
              )}
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  );
}

function Field({ label, value, onChange, ...rest }) {
  return (
    <div>
      <label className="block text-[11px] font-semibold text-slate-600 mb-1">{label}</label>
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500/20 focus:border-teal-600"
        {...rest}
      />
    </div>
  );
}
