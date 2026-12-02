import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api/v1',
  headers: { 'Content-Type': 'application/json' },
});

// --- Purchase Orders ---

export async function createPurchaseOrder(data) {
  const res = await api.post('/purchase-orders', data);
  return res.data;
}

export async function bulkCreatePurchaseOrders(poArray) {
  const res = await api.post('/purchase-orders/bulk', poArray);
  return res.data;
}

export async function uploadPurchaseOrdersJson(file) {
  const formData = new FormData();
  formData.append('file', file);
  const res = await api.post('/purchase-orders/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return res.data;
}

export async function listPurchaseOrders(filters = {}) {
  const params = new URLSearchParams();
  if (filters.currency) params.append('currency', filters.currency);
  if (filters.status) params.append('status', filters.status);
  const res = await api.get(`/purchase-orders?${params.toString()}`);
  return res.data;
}

export async function getPurchaseOrder(id) {
  const res = await api.get(`/purchase-orders/${id}`);
  return res.data;
}

// --- Invoices ---

export async function uploadInvoice(file, poNumber = null) {
  const formData = new FormData();
  formData.append('file', file);
  const params = poNumber ? `?po_number=${encodeURIComponent(poNumber)}` : '';
  const res = await api.post(`/invoices/upload${params}`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return res.data;
}

export async function uploadInvoiceBatch(files, poNumber = null) {
  const formData = new FormData();
  Array.from(files).forEach((f) => {
    formData.append('files', f, f.webkitRelativePath || f.name);
  });
  const params = poNumber ? `?po_number=${encodeURIComponent(poNumber)}` : '';
  const res = await api.post(`/invoices/upload-batch${params}`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return res.data;
}

export async function listInvoices(filters = {}) {
  const params = new URLSearchParams();
  if (filters.status) params.append('status', filters.status);
  if (filters.currency) params.append('currency', filters.currency);
  if (filters.needs_review) params.append('needs_review', 'true');
  const res = await api.get(`/invoices?${params.toString()}`);
  return res.data;
}

export async function getInvoice(id) {
  const res = await api.get(`/invoices/${id}`);
  return res.data;
}

export async function listPendingReviews() {
  const res = await api.get('/invoices/review/pending');
  return res.data;
}

export async function reviewInvoice(id, action, reviewerNotes = null) {
  const res = await api.post(`/invoices/${id}/review`, {
    action,
    reviewer_notes: reviewerNotes,
  });
  return res.data;
}

// --- Validation & Conversion History ---

export async function getValidationHistory(invoiceId) {
  const res = await api.get(`/invoices/${invoiceId}/validations`);
  return res.data;
}

export async function getConversionHistory(invoiceId) {
  const res = await api.get(`/invoices/${invoiceId}/conversions`);
  return res.data;
}

// --- Matching Policy Settings ---

export async function getMatchingSettings() {
  const res = await api.get('/settings/matching');
  return res.data;
}

export async function updateMatchingSettings(data) {
  const res = await api.put('/settings/matching', data);
  return res.data;
}

// --- Demo / Data Reset ---

export async function resetDemoData() {
  const res = await api.post('/admin/reset-data');
  return res.data;
}
