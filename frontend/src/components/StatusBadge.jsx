import React from 'react';

const STATUS_MAP = {
  PENDING_EXTRACTION: {
    label: 'Extracting',
    dot: 'bg-slate-400',
    pill: 'bg-slate-100 text-slate-700 ring-slate-200',
  },
  EXTRACTED: {
    label: 'Extracted',
    dot: 'bg-sky-500',
    pill: 'bg-sky-50 text-sky-700 ring-sky-200',
  },
  PENDING_CONVERSION: {
    label: 'Converting FX',
    dot: 'bg-indigo-500',
    pill: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  },
  CONVERTED: {
    label: 'Converted',
    dot: 'bg-indigo-500',
    pill: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  },
  PENDING_MATCHING: {
    label: 'Matching PO',
    dot: 'bg-violet-500',
    pill: 'bg-violet-50 text-violet-700 ring-violet-200',
  },
  MATCHED: {
    label: 'Matched',
    dot: 'bg-emerald-500',
    pill: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  },
  APPROVED: {
    label: 'Approved',
    dot: 'bg-teal-600',
    pill: 'bg-teal-50 text-teal-800 ring-teal-200',
  },
  NEEDS_REVIEW: {
    label: 'Needs Review',
    dot: 'bg-amber-500',
    pill: 'bg-amber-50 text-amber-800 ring-amber-200',
  },
  REJECTED: {
    label: 'Rejected',
    dot: 'bg-rose-500',
    pill: 'bg-rose-50 text-rose-700 ring-rose-200',
  },
  ERROR: {
    label: 'Error',
    dot: 'bg-red-500',
    pill: 'bg-red-50 text-red-700 ring-red-200',
  },
};

export default function StatusBadge({ status }) {
  const cfg = STATUS_MAP[status] || {
    label: status || 'Unknown',
    dot: 'bg-slate-400',
    pill: 'bg-slate-100 text-slate-700 ring-slate-200',
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium ring-1 ring-inset ${cfg.pill}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${cfg.dot}`} />
      {cfg.label}
    </span>
  );
}
