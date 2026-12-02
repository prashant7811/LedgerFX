import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import { toast } from 'sonner';
import { Check, X, AlertTriangle, ArrowUpRight, CheckCircle2 } from 'lucide-react';
import { listPendingReviews, reviewInvoice } from '../services/api';
import AmountDisplay from '../components/AmountDisplay';
import StatusBadge from '../components/StatusBadge';

export default function ReviewQueue() {
  const [notesMap, setNotesMap] = useState({});
  const queryClient = useQueryClient();

  const { data: invoices = [], isLoading } = useQuery({
    queryKey: ['pendingReviews'],
    queryFn: listPendingReviews,
  });

  const mutation = useMutation({
    mutationFn: ({ id, action, notes }) => reviewInvoice(id, action, notes || null),
    onSuccess: (_, { action }) => {
      toast.success(`Invoice ${action}d`);
      queryClient.invalidateQueries({ queryKey: ['pendingReviews'] });
      queryClient.invalidateQueries({ queryKey: ['invoices'] });
      queryClient.invalidateQueries({ queryKey: ['purchaseOrders'] });
    },
    onError: (err) => {
      toast.error(err.response?.data?.detail || err.message);
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">Review Queue</h1>
          <p className="text-sm text-slate-500">
            Verify original and converted amounts before approving or rejecting.
          </p>
        </div>
        <span className="px-3 py-1 rounded-full bg-amber-100 text-amber-800 font-mono text-xs font-semibold">
          {invoices.length} pending
        </span>
      </div>

      {isLoading ? (
        <div className="space-y-4 animate-pulse">
          {[1, 2].map((n) => (
            <div key={n} className="h-44 bg-white rounded-xl border border-slate-200" />
          ))}
        </div>
      ) : invoices.length === 0 ? (
        <div className="bg-white rounded-xl border border-slate-200 p-12 text-center space-y-2">
          <CheckCircle2 className="w-8 h-8 text-teal-600 mx-auto" />
          <div className="text-sm font-semibold text-slate-900">Review queue is clear</div>
          <p className="text-xs text-slate-500">No invoices require manual sign-off right now.</p>
        </div>
      ) : (
        <AnimatePresence>
          <div className="space-y-4">
            {invoices.map((inv) => (
              <motion.div
                key={inv.id}
                layout
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, scale: 0.98 }}
                className="bg-white rounded-xl border border-slate-200/90 p-5 space-y-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2.5">
                      <h3 className="text-base font-bold text-slate-900">
                        {inv.invoice_number || inv.source_filename || 'Untitled Invoice'}
                      </h3>
                      <StatusBadge status={inv.status} />
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {inv.vendor_name || 'Unknown Vendor'} • PO:{' '}
                      <span className="font-mono">{inv.po_number || 'None'}</span>
                    </p>
                  </div>
                  <Link
                    to={`/invoices/${inv.id}`}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:text-teal-800"
                  >
                    Full Audit <ArrowUpRight className="w-3.5 h-3.5" />
                  </Link>
                </div>

                {inv.review_reason && (
                  <div className="flex items-start gap-2.5 p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
                    <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                    <span>{inv.review_reason}</span>
                  </div>
                )}

                <AmountDisplay invoice={inv} />

                <div className="pt-3 border-t border-slate-100 flex flex-col sm:flex-row gap-3 items-stretch sm:items-center">
                  <input
                    type="text"
                    value={notesMap[inv.id] || ''}
                    onChange={(e) =>
                      setNotesMap((prev) => ({ ...prev, [inv.id]: e.target.value }))
                    }
                    placeholder="Reviewer notes (optional)..."
                    className="flex-1 px-3 py-2 rounded-lg border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500/20 focus:border-teal-600"
                  />
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() =>
                        mutation.mutate({
                          id: inv.id,
                          action: 'approve',
                          notes: notesMap[inv.id],
                        })
                      }
                      disabled={mutation.isPending}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-teal-700 hover:bg-teal-800 text-white text-xs font-semibold transition-colors"
                    >
                      <Check className="w-3.5 h-3.5" /> Approve
                    </button>
                    <button
                      onClick={() =>
                        mutation.mutate({
                          id: inv.id,
                          action: 'reject',
                          notes: notesMap[inv.id],
                        })
                      }
                      disabled={mutation.isPending}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-rose-200 bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs font-semibold transition-colors"
                    >
                      <X className="w-3.5 h-3.5" /> Reject
                    </button>
                  </div>
                </div>
              </motion.div>
            ))}
          </div>
        </AnimatePresence>
      )}
    </div>
  );
}
