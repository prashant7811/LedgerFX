import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  SlidersHorizontal,
  CheckCircle2,
  AlertTriangle,
  ShieldCheck,
  Save,
  RotateCcw,
  Trash2,
} from 'lucide-react';
import { getMatchingSettings, updateMatchingSettings, resetDemoData } from '../services/api';

const PRESET_PERCENTS = [0, 1, 2, 5];

function ToggleRow({ title, description, checked, onChange }) {
  return (
    <div className="flex items-start justify-between gap-4 py-4 border-t border-slate-100 first:border-t-0">
      <div>
        <div className="text-sm font-semibold text-slate-900">{title}</div>
        <p className="text-xs text-slate-500 mt-0.5 leading-relaxed max-w-xl">{description}</p>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 focus:outline-none ${
          checked ? 'bg-teal-600' : 'bg-slate-200'
        }`}
      >
        <span
          className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow-sm transition duration-200 ${
            checked ? 'translate-x-5' : 'translate-x-0'
          }`}
        />
      </button>
    </div>
  );
}

export default function MatchingSettings() {
  const queryClient = useQueryClient();
  const [tolerancePercent, setTolerancePercent] = useState('2');
  const [toleranceAbsolute, setToleranceAbsolute] = useState('');
  const [autoApprove, setAutoApprove] = useState(false);
  const [allowOverBalance, setAllowOverBalance] = useState(true);
  const [savedBanner, setSavedBanner] = useState(false);
  const [confirmReset, setConfirmReset] = useState(false);
  const [resetBanner, setResetBanner] = useState(null);

  const { data: settings, isLoading } = useQuery({
    queryKey: ['matchingSettings'],
    queryFn: getMatchingSettings,
  });

  useEffect(() => {
    if (settings) {
      setTolerancePercent(String(Number(settings.po_amount_tolerance_percent)));
      setToleranceAbsolute(
        settings.po_amount_tolerance_absolute != null
          ? String(Number(settings.po_amount_tolerance_absolute))
          : ''
      );
      setAutoApprove(Boolean(settings.auto_approve_on_match));
      setAllowOverBalance(Boolean(settings.allow_over_balance_within_tolerance));
    }
  }, [settings]);

  const mutation = useMutation({
    mutationFn: updateMatchingSettings,
    onSuccess: (updated) => {
      queryClient.setQueryData(['matchingSettings'], updated);
      setSavedBanner(true);
      setTimeout(() => setSavedBanner(false), 3000);
    },
  });

  const resetMutation = useMutation({
    mutationFn: resetDemoData,
    onSuccess: (res) => {
      setConfirmReset(false);
      setResetBanner(
        `Cleared ${res.deleted_invoices} invoices and ${res.deleted_purchase_orders} purchase orders.`
      );
      queryClient.invalidateQueries();
      setTimeout(() => setResetBanner(null), 5000);
    },
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    const pct = Math.max(0, Math.min(100, Number(tolerancePercent) || 0));
    const absVal = toleranceAbsolute.trim() === '' ? null : Math.max(0, Number(toleranceAbsolute) || 0);
    mutation.mutate({
      po_amount_tolerance_percent: pct,
      po_amount_tolerance_absolute: absVal,
      auto_approve_on_match: autoApprove,
      allow_over_balance_within_tolerance: allowOverBalance,
    });
  };

  const handleReset = () => {
    setTolerancePercent('2');
    setToleranceAbsolute('');
    setAutoApprove(false);
    setAllowOverBalance(true);
  };

  // Live simulation against a $1,000 PO
  const pctNum = Number(tolerancePercent) || 0;
  const absNum = toleranceAbsolute.trim() === '' ? null : Number(toleranceAbsolute) || 0;

  const simulateCase = (diffPct) => {
    const absDiff = Math.abs(1000 * (diffPct / 100));
    const withinPct = Math.abs(diffPct) <= pctNum;
    const withinAbs = absNum !== null && absDiff <= absNum;
    const withinTol = withinPct || withinAbs;
    const isOver = diffPct > 0;

    if (diffPct === 0) {
      return { badge: 'MATCHED', tone: 'emerald', note: 'Exact PO match — auto-matched & balance updated.' };
    }
    if (isOver && (!allowOverBalance || !withinTol)) {
      return {
        badge: 'FAIL_EXCEEDS_PO_BALANCE',
        tone: 'rose',
        note: 'Exceeds PO remaining balance — routed to Review Queue.',
      };
    }
    if (withinTol) {
      return autoApprove
        ? {
            badge: 'MATCHED (Auto)',
            tone: 'emerald',
            note: 'Within tolerance & Auto-Approve is ON — matched & balance updated.',
          }
        : {
            badge: 'NEEDS_REVIEW',
            tone: 'amber',
            note: 'Within tolerance, but Auto-Approve is OFF — held for manual review.',
          };
    }
    return {
      badge: 'FAIL_AMOUNT_MISMATCH',
      tone: 'rose',
      note: `Outside ±${pctNum}% tolerance — routed to Review Queue.`,
    };
  };

  const simCases = [
    { label: '−1% ($990 vs $1,000)', ...simulateCase(-1) },
    { label: '+1% ($1,010 vs $1,000)', ...simulateCase(1) },
    { label: '+5% ($1,050 vs $1,000)', ...simulateCase(5) },
  ];

  const badgeStyles = {
    emerald: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    amber: 'bg-amber-50 text-amber-800 border-amber-200',
    rose: 'bg-rose-50 text-rose-700 border-rose-200',
  };

  if (isLoading) {
    return (
      <div className="py-16 text-center text-sm text-slate-500">
        Loading matching policy settings...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
            <SlidersHorizontal className="w-5 h-5 text-teal-600" />
            Tolerance & Matching Rules
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Configure how LedgerFX handles amount discrepancies, PO balance overages, and auto-approval.
          </p>
        </div>
        {savedBanner && (
          <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs font-semibold">
            <CheckCircle2 className="w-4 h-4" />
            Policy saved
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Form */}
        <form
          onSubmit={handleSubmit}
          className="lg:col-span-2 bg-white rounded-xl border border-slate-200/80 shadow-xs p-6 space-y-6"
        >
          {/* Percentage Tolerance */}
          <div>
            <div className="flex items-center justify-between">
              <label className="text-sm font-semibold text-slate-900">
                Percentage Tolerance (%)
              </label>
              <div className="flex items-center gap-1.5">
                {PRESET_PERCENTS.map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => setTolerancePercent(String(preset))}
                    className={`px-2.5 py-1 rounded-md text-xs font-mono font-semibold border transition-colors ${
                      Number(tolerancePercent) === preset
                        ? 'bg-slate-900 text-white border-slate-900'
                        : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                    }`}
                  >
                    {preset === 0 ? '0% (Exact)' : `±${preset}%`}
                  </button>
                ))}
              </div>
            </div>
            <div className="mt-2.5 flex items-center gap-3">
              <input
                type="number"
                step="0.1"
                min="0"
                max="100"
                value={tolerancePercent}
                onChange={(e) => setTolerancePercent(e.target.value)}
                className="w-32 px-3 py-2 rounded-lg border border-slate-200 text-sm font-mono text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500/30 focus:border-teal-600"
              />
              <span className="text-xs text-slate-500">
                Maximum allowed percentage variance from PO total (in PO currency).
              </span>
            </div>
          </div>

          {/* Optional Absolute Tolerance */}
          <div className="pt-4 border-t border-slate-100">
            <label className="text-sm font-semibold text-slate-900">
              Absolute Amount Tolerance (Optional, in PO currency)
            </label>
            <div className="mt-2 flex items-center gap-3">
              <input
                type="number"
                step="0.01"
                min="0"
                placeholder="None"
                value={toleranceAbsolute}
                onChange={(e) => setToleranceAbsolute(e.target.value)}
                className="w-36 px-3 py-2 rounded-lg border border-slate-200 text-sm font-mono text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500/30 focus:border-teal-600"
              />
              <span className="text-xs text-slate-500">
                If set, small discrepancies up to this flat amount also pass tolerance (e.g. 5.00 for FX rounding).
              </span>
            </div>
          </div>

          {/* Toggles */}
          <div className="pt-2">
            <ToggleRow
              title="Auto-approve invoices within tolerance"
              description="When enabled, invoices within tolerance are automatically marked MATCHED and deduct from the PO balance. When disabled, they are sent to the Review Queue for human sign-off."
              checked={autoApprove}
              onChange={setAutoApprove}
            />
            <ToggleRow
              title="Allow positive overages (+%) within tolerance"
              description="When enabled, an invoice slightly above the PO remaining balance (e.g. +1% when tolerance is 2%) is evaluated under tolerance rules instead of immediately failing with FAIL_EXCEEDS_PO_BALANCE."
              checked={allowOverBalance}
              onChange={setAllowOverBalance}
            />
          </div>

          {mutation.isError && (
            <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-700 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              Failed to save settings. Please check your inputs and try again.
            </div>
          )}

          <div className="pt-4 border-t border-slate-100 flex items-center justify-between">
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold text-slate-600 hover:bg-slate-100 transition-colors"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Reset to Defaults
            </button>
            <button
              type="submit"
              disabled={mutation.isPending}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold shadow-xs transition-all disabled:opacity-50"
            >
              <Save className="w-3.5 h-3.5 text-teal-400" />
              {mutation.isPending ? 'Saving...' : 'Save Policy'}
            </button>
          </div>
        </form>

        {/* Live Simulator */}
        <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs p-5 space-y-4 h-fit">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-teal-600" />
            <h2 className="text-sm font-bold text-slate-900">Live Rule Preview</h2>
          </div>
          <p className="text-xs text-slate-500">
            Simulated outcomes for a <span className="font-mono font-semibold text-slate-700">$1,000.00</span> PO with your current settings:
          </p>

          <div className="space-y-3">
            {simCases.map((item) => (
              <div key={item.label} className="p-3 rounded-lg bg-slate-50 border border-slate-200/70 space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-mono font-semibold text-slate-800">{item.label}</span>
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-mono font-bold border ${badgeStyles[item.tone]}`}>
                    {item.badge}
                  </span>
                </div>
                <p className="text-[11px] text-slate-600 leading-relaxed">{item.note}</p>
              </div>
            ))}
          </div>

          {/* Demo Data Reset */}
          <div className="pt-4 border-t border-slate-200/80 space-y-3">
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Demo & Interview Prep
              </h3>
              <p className="text-xs text-slate-500 mt-1 leading-relaxed">
                Clear all existing purchase orders, invoices, and uploaded files so the app starts completely empty.
              </p>
            </div>

            {resetBanner && (
              <div className="p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs font-medium">
                {resetBanner}
              </div>
            )}

            {resetMutation.isError && (
              <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs font-medium">
                Failed to reset demo data. Please try again.
              </div>
            )}

            {!confirmReset ? (
              <button
                type="button"
                onClick={() => setConfirmReset(true)}
                className="w-full inline-flex items-center justify-center gap-2 px-3 py-2 rounded-lg border border-rose-200 bg-rose-50/70 hover:bg-rose-100 text-rose-700 text-xs font-semibold transition-colors"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Reset Demo Data (Start Fresh)
              </button>
            ) : (
              <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 space-y-2.5">
                <p className="text-xs font-semibold text-rose-800">
                  Delete all POs, invoices, and review history?
                </p>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={resetMutation.isPending}
                    onClick={() => resetMutation.mutate()}
                    className="flex-1 px-3 py-1.5 rounded-md bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold disabled:opacity-50"
                  >
                    {resetMutation.isPending ? 'Clearing...' : 'Yes, Clear All'}
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmReset(false)}
                    className="px-3 py-1.5 rounded-md bg-white border border-slate-200 text-slate-600 text-xs font-semibold hover:bg-slate-50"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
