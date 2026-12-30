import axios from 'axios';

const baseURL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

export const api = axios.create({
  baseURL,
  timeout: 30000,
});

export function extractApiError(err) {
  const data = err?.response?.data;
  if (data?.error?.message) {
    return `${data.error.code ? `[${data.error.code}] ` : ''}${data.error.message}`;
  }
  if (typeof data?.detail === 'string') return data.detail;
  return err?.message || 'Unexpected local API error.';
}

export async function checkHealth() {
  const res = await api.get('/health');
  return res.data;
}

export async function importFiles({ datasetFile, officeFile, messagesFile, autoAnalyze }) {
  const fd = new FormData();
  if (datasetFile) fd.append('dataset_file', datasetFile);
  if (officeFile) fd.append('office_file', officeFile);
  if (messagesFile) fd.append('messages_file', messagesFile);
  fd.append('auto_analyze', String(Boolean(autoAnalyze)));
  const res = await api.post('/api/import', fd);
  return res.data;
}

export async function runAnalyze(scholarshipId = null) {
  const res = await api.post('/api/analyze', { scholarship_id: scholarshipId });
  return res.data;
}

export async function fetchScholarships() {
  const res = await api.get('/api/scholarships');
  return res.data;
}

export async function fetchTree(scholarshipId) {
  const res = await api.get(`/api/tree/${encodeURIComponent(scholarshipId)}`);
  return res.data;
}

export async function fetchDisputes(scholarshipId, status = null) {
  const params = status ? { status } : {};
  const res = await api.get(`/api/disputes/${encodeURIComponent(scholarshipId)}`, { params });
  return res.data;
}

export async function fetchCorrections(scholarshipId, { status = null, category = null } = {}) {
  const params = {};
  if (status) params.status = status;
  if (category) params.category = category;
  const res = await api.get(`/api/corrections/${encodeURIComponent(scholarshipId)}`, { params });
  return res.data;
}

export async function submitOfficeUpdate(payload) {
  const res = await api.post('/api/office-update', payload);
  return res.data;
}

export async function fetchAudit(scholarshipId) {
  const res = await api.get(`/api/audit/${encodeURIComponent(scholarshipId)}`);
  return res.data;
}

export function getExportUrl(scholarshipId, format = 'json') {
  return `${baseURL}/api/export/${encodeURIComponent(scholarshipId)}?format=${format}`;
}

export async function fetchMessages({ scholarshipId = null, structuralStatus = null } = {}) {
  const params = {};
  if (scholarshipId) params.scholarship_id = scholarshipId;
  if (structuralStatus) params.structural_status = structuralStatus;
  const res = await api.get('/api/messages', { params });
  return res.data;
}

export async function fetchOverviewDetails() {
  const res = await api.get('/api/overview/details');
  return res.data;
}

export async function fetchDisputeExplanation(scholarshipId, groupKey) {
  const res = await api.get(`/api/disputes/${encodeURIComponent(scholarshipId)}/explain`, {
    params: { group_key: groupKey },
  });
  return res.data;
}

export async function previewOfficeUpdate(payload) {
  const res = await api.post('/api/office-update/preview', payload);
  return res.data;
}

export async function fetchEvidenceReportJson(scholarshipId) {
  const res = await api.get(`/api/evidence-report/${encodeURIComponent(scholarshipId)}`, {
    params: { format: 'json' },
  });
  return res.data;
}

export function getEvidenceReportUrl(scholarshipId, format = 'json') {
  return `${baseURL}/api/evidence-report/${encodeURIComponent(scholarshipId)}?format=${format}`;
}
