import React, { useState, useRef, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { motion, AnimatePresence } from 'framer-motion';
import { toast } from 'sonner';
import {
  UploadCloud,
  FolderOpen,
  FileText,
  X,
  Sparkles,
  ArrowLeftRight,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  Loader2,
} from 'lucide-react';
import { uploadInvoice, uploadInvoiceBatch, listPurchaseOrders } from '../services/api';
import AmountDisplay from '../components/AmountDisplay';
import StatusBadge from '../components/StatusBadge';
import { formatMoney } from '../utils/format';

const PIPELINE_STEPS = [
  { id: 1, title: 'Gemini OCR Extraction', desc: 'Extracting ISO 4217 currency, line items & totals' },
  { id: 2, title: 'FX Rate Lookup', desc: 'Fetching historical/spot rate & converting to PO currency' },
  { id: 3, title: 'PO Tolerance Match', desc: 'Validating remaining balance & discrepancy thresholds' },
];

export default function InvoiceUpload() {
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [poNumber, setPoNumber] = useState('');
  const [uploading, setUploading] = useState(false);
  const [activeStep, setActiveStep] = useState(0);
  const [singleResult, setSingleResult] = useState(null);
  const [batchResult, setBatchResult] = useState(null);
  const [dragging, setDragging] = useState(false);

  const fileRef = useRef();
  const folderRef = useRef();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const isBatch =
    selectedFiles.length > 1 ||
    (selectedFiles.length === 1 && selectedFiles[0].name.toLowerCase().endsWith('.zip'));

  const { data: purchaseOrders = [] } = useQuery({
    queryKey: ['purchaseOrders'],
    queryFn: () => listPurchaseOrders(),
  });

  useEffect(() => {
    if (selectedFiles.length !== 1 || !selectedFiles[0].type.startsWith('image/')) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(selectedFiles[0]);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [selectedFiles]);

  useEffect(() => {
    if (!uploading) return;
    setActiveStep(1);
    const t1 = setTimeout(() => setActiveStep(2), 1800);
    const t2 = setTimeout(() => setActiveStep(3), 3800);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
    };
  }, [uploading]);

  const setFiles = (fileList) => {
    const arr = Array.from(fileList || []).filter((f) => !f.name.startsWith('.'));
    setSelectedFiles(arr);
    setSingleResult(null);
    setBatchResult(null);
  };

  const handleUpload = async () => {
    if (selectedFiles.length === 0) return;
    setUploading(true);
    setSingleResult(null);
    setBatchResult(null);

    try {
      if (isBatch) {
        const res = await uploadInvoiceBatch(selectedFiles, poNumber.trim() || null);
        setBatchResult(res);
        toast.success(
          `Processed ${res.processed_count} invoices (${res.matched_count} matched, ${res.needs_review_count} review, ${res.error_count} error)`
        );
      } else {
        const res = await uploadInvoice(selectedFiles[0], poNumber.trim() || null);
        setSingleResult(res);
        if (res.status === 'MATCHED') {
          toast.success('Invoice extracted and matched to PO');
        } else if (res.status === 'NEEDS_REVIEW') {
          toast.warning('Invoice processed — flagged for manual review');
        } else if (res.status === 'ERROR') {
          toast.error(res.review_reason || 'Processing completed with errors');
        }
      }

      queryClient.invalidateQueries({ queryKey: ['invoices'] });
      queryClient.invalidateQueries({ queryKey: ['pendingReviews'] });
      queryClient.invalidateQueries({ queryKey: ['purchaseOrders'] });
    } catch (err) {
      const msg = err.response?.data?.detail || err.message;
      toast.error(`Upload failed: ${msg}`);
    } finally {
      setUploading(false);
      setActiveStep(0);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    if (e.dataTransfer.files?.length) {
      setFiles(e.dataTransfer.files);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-slate-900">Process Invoice</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Upload a single invoice, select multiple files, or pick an entire folder / .zip to process at once.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        {/* Left: Upload & PO Selection */}
        <div className="lg:col-span-3 space-y-4">
          <div className="bg-white rounded-xl border border-slate-200/90 p-5 space-y-4">
            {/* Dropzone */}
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
              className={`relative rounded-xl border-2 border-dashed transition-all p-7 text-center ${
                dragging
                  ? 'border-teal-500 bg-teal-50/50'
                  : selectedFiles.length > 0
                  ? 'border-slate-200 bg-slate-50/60'
                  : 'border-slate-200 hover:border-slate-400 hover:bg-slate-50/60'
              }`}
            >
              <input
                ref={fileRef}
                type="file"
                multiple
                accept=".pdf,.png,.jpg,.jpeg,.tiff,.webp,.zip"
                className="hidden"
                onChange={(e) => setFiles(e.target.files)}
              />
              <input
                ref={folderRef}
                type="file"
                webkitdirectory=""
                directory=""
                multiple
                className="hidden"
                onChange={(e) => setFiles(e.target.files)}
              />

              {selectedFiles.length === 1 ? (
                <div className="flex items-center justify-between gap-4 text-left">
                  <div className="flex items-center gap-3.5 min-w-0">
                    {previewUrl ? (
                      <img
                        src={previewUrl}
                        alt="Invoice preview"
                        className="w-14 h-14 rounded-lg object-cover border border-slate-200 shrink-0"
                      />
                    ) : (
                      <div className="w-14 h-14 rounded-lg bg-slate-900 text-teal-400 flex items-center justify-center shrink-0">
                        <FileText className="w-6 h-6" />
                      </div>
                    )}
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-slate-900 truncate">
                        {selectedFiles[0].name}
                      </p>
                      <p className="text-xs font-mono text-slate-500 mt-0.5">
                        {(selectedFiles[0].size / 1024).toFixed(1)} KB •{' '}
                        {selectedFiles[0].name.toLowerCase().endsWith('.zip')
                          ? 'ZIP Batch Archive'
                          : selectedFiles[0].type || 'Document'}
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setFiles([])}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/70"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              ) : selectedFiles.length > 1 ? (
                <div className="flex items-center justify-between gap-4 text-left">
                  <div className="flex items-center gap-3.5">
                    <div className="w-12 h-12 rounded-lg bg-slate-900 text-teal-400 flex items-center justify-center shrink-0">
                      <FolderOpen className="w-6 h-6" />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-slate-900">
                        {selectedFiles.length} files queued for batch processing
                      </p>
                      <p className="text-xs text-slate-500 mt-0.5 truncate max-w-xs">
                        {selectedFiles
                          .slice(0, 3)
                          .map((f) => f.name)
                          .join(', ')}
                        {selectedFiles.length > 3 ? ` +${selectedFiles.length - 3} more` : ''}
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setFiles([])}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/70"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="mx-auto w-11 h-11 rounded-full bg-slate-100 flex items-center justify-center text-slate-600">
                    <UploadCloud className="w-5 h-5" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-slate-800">
                      Drop invoice files or a .zip archive here
                    </p>
                    <p className="text-xs text-slate-400 mt-0.5">
                      PDF, PNG, JPEG, TIFF, WEBP, or ZIP
                    </p>
                  </div>
                  <div className="flex items-center justify-center gap-2 pt-1">
                    <button
                      type="button"
                      onClick={() => fileRef.current?.click()}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700"
                    >
                      <FileText className="w-3.5 h-3.5" />
                      Select Files
                    </button>
                    <button
                      type="button"
                      onClick={() => folderRef.current?.click()}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-teal-200 bg-teal-50/60 hover:bg-teal-100/60 text-xs font-semibold text-teal-800"
                    >
                      <FolderOpen className="w-3.5 h-3.5" />
                      Select Folder
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* PO Selector */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Target Purchase Order{' '}
                <span className="text-slate-400 font-normal">
                  (optional — auto-detected per invoice)
                </span>
              </label>
              <input
                type="text"
                list="po-suggestions"
                value={poNumber}
                onChange={(e) => setPoNumber(e.target.value)}
                placeholder="Select or type PO number (e.g. PO-IN-1001)"
                className="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-teal-500/20 focus:border-teal-600"
              />
              <datalist id="po-suggestions">
                {purchaseOrders.map((po) => (
                  <option key={po.id} value={po.po_number}>
                    {po.vendor_name} ({po.currency} {po.remaining_balance})
                  </option>
                ))}
              </datalist>
            </div>

            <button
              onClick={handleUpload}
              disabled={selectedFiles.length === 0 || uploading}
              className="w-full py-2.5 px-4 rounded-lg bg-slate-900 hover:bg-slate-800 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-semibold flex items-center justify-center gap-2 transition-all"
            >
              {uploading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin text-teal-400" />
                  {isBatch
                    ? `Processing ${selectedFiles.length} file(s)...`
                    : 'Running Pipeline...'}
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4 text-teal-400" />
                  {isBatch
                    ? `Process Batch (${selectedFiles.length} ${
                        selectedFiles.length === 1 ? 'archive' : 'files'
                      })`
                    : 'Extract, Convert & Match'}
                </>
              )}
            </button>
          </div>
        </div>

        {/* Right: Live Pipeline Stepper */}
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200/90 p-5 flex flex-col justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Processing Pipeline</h2>
            <p className="text-xs text-slate-500 mt-0.5 mb-5">
              Strict deterministic order: extract → FX → match.
            </p>

            <div className="space-y-4">
              {PIPELINE_STEPS.map((step) => {
                const isDone = (singleResult || batchResult) && !uploading;
                const isCurrent = uploading && activeStep === step.id;
                const isPassed = uploading && activeStep > step.id;

                return (
                  <div key={step.id} className="flex items-start gap-3">
                    <div
                      className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-mono font-semibold shrink-0 mt-0.5 transition-colors ${
                        isDone || isPassed
                          ? 'bg-teal-600 text-white'
                          : isCurrent
                          ? 'bg-slate-900 text-teal-400 ring-4 ring-teal-100'
                          : 'bg-slate-100 text-slate-500'
                      }`}
                    >
                      {isDone || isPassed ? (
                        <CheckCircle2 className="w-3.5 h-3.5" />
                      ) : isCurrent ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      ) : (
                        step.id
                      )}
                    </div>
                    <div>
                      <div className="text-xs font-semibold text-slate-800">{step.title}</div>
                      <div className="text-[11px] text-slate-500 leading-relaxed">{step.desc}</div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="mt-6 pt-4 border-t border-slate-100 flex items-center gap-2 text-[11px] text-slate-500">
            <ArrowLeftRight className="w-3.5 h-3.5 text-teal-600 shrink-0" />
            Batch uploads run up to 4 invoices concurrently.
          </div>
        </div>
      </div>

      {/* Single Result Card */}
      <AnimatePresence>
        {singleResult && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="bg-white rounded-xl border border-slate-200 p-5 space-y-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-100">
              <div className="flex items-center gap-3">
                <h3 className="text-sm font-bold text-slate-900">Extraction & Match Result</h3>
                <StatusBadge status={singleResult.status} />
              </div>
              <button
                onClick={() => navigate(`/invoices/${singleResult.invoice_id}`)}
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-teal-700 hover:text-teal-800"
              >
                Open Full Audit View <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>

            {singleResult.review_reason && (
              <div className="flex items-start gap-2.5 p-3.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <div>
                  <span className="font-semibold">Flagged: </span>
                  {singleResult.review_reason}
                </div>
              </div>
            )}

            <AmountDisplay invoice={singleResult} />

            {singleResult.match_result && (
              <div className="rounded-lg bg-slate-50 border border-slate-200/80 p-3.5 text-xs space-y-1">
                <div className="font-semibold text-slate-700">
                  Validation: <span className="font-mono">{singleResult.match_result}</span>
                </div>
                {singleResult.match_details && (
                  <p className="text-slate-600">{singleResult.match_details}</p>
                )}
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Batch Result Card */}
      <AnimatePresence>
        {batchResult && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="bg-white rounded-xl border border-slate-200 overflow-hidden"
          >
            <div className="px-5 py-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-bold text-slate-900">Batch Processing Summary</h3>
                <p className="text-xs text-slate-500">
                  Processed {batchResult.processed_count} of {batchResult.total_files} files
                </p>
              </div>
              <div className="flex flex-wrap gap-2 text-xs font-mono">
                <span className="px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 font-semibold">
                  {batchResult.matched_count} matched
                </span>
                <span className="px-2.5 py-1 rounded-full bg-amber-50 text-amber-800 font-semibold">
                  {batchResult.needs_review_count} review
                </span>
                {batchResult.error_count > 0 && (
                  <span className="px-2.5 py-1 rounded-full bg-rose-50 text-rose-700 font-semibold">
                    {batchResult.error_count} error
                  </span>
                )}
                {batchResult.skipped_count > 0 && (
                  <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-600 font-semibold">
                    {batchResult.skipped_count} skipped
                  </span>
                )}
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <th className="py-2.5 px-4">File</th>
                    <th className="py-2.5 px-4">Original</th>
                    <th className="py-2.5 px-4">Converted</th>
                    <th className="py-2.5 px-4">Status</th>
                    <th className="py-2.5 px-4">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {batchResult.results.map((item, idx) => (
                    <tr key={idx} className="hover:bg-slate-50/70">
                      <td className="py-3 px-4 font-medium text-slate-900">
                        {item.invoice_id ? (
                          <Link
                            to={`/invoices/${item.invoice_id}`}
                            className="hover:text-teal-700 underline decoration-slate-300"
                          >
                            {item.filename}
                          </Link>
                        ) : (
                          item.filename
                        )}
                      </td>
                      <td className="py-3 px-4 font-mono tabular-nums">
                        {item.original_amounts?.total_amount != null
                          ? formatMoney(
                              item.original_amounts.total_amount,
                              item.original_amounts.currency
                            )
                          : '—'}
                      </td>
                      <td className="py-3 px-4 font-mono tabular-nums text-slate-600">
                        {item.converted_amounts?.total_amount != null
                          ? formatMoney(
                              item.converted_amounts.total_amount,
                              item.converted_amounts.currency
                            )
                          : '—'}
                      </td>
                      <td className="py-3 px-4">
                        <StatusBadge status={item.status} />
                      </td>
                      <td className="py-3 px-4 text-slate-500 max-w-xs truncate">
                        {item.error || item.review_reason || item.match_details || '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
