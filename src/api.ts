// API client for UFDR Sentinel backend
import type {
  AssistantAnswer, AuditEventRow, AuthConfig, CaseRow, DashboardStats, EvidenceRow,
  LocationData, Me, ReportRow, SearchResponse, SystemStatus, UserRow, VerifyResult,
} from './types';

// Production builds call the same origin that serves the app (FastAPI serves dist/).
// The Vite dev server on :5173 calls the local backend on :8000 unless VITE_API_BASE is set.
export const BASE =
  import.meta.env.VITE_API_BASE || (import.meta.env.DEV ? 'http://127.0.0.1:8000' : '');

export function getToken(): string | null {
  return localStorage.getItem('ufdr_token');
}

export function setToken(t: string | null) {
  if (t) localStorage.setItem('ufdr_token', t);
  else localStorage.removeItem('ufdr_token');
}

function qs(params?: Record<string, string | number | undefined | null>): string {
  if (!params) return '';
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') p.set(k, String(v));
  }
  const s = p.toString();
  return s ? `?${s}` : '';
}

async function request(path: string, opts: RequestInit = {}): Promise<any> {
  const token = getToken();
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const res = await fetch(`${BASE}${path}`, { ...opts, headers });
  if (res.status === 401) {
    setToken(null);
    window.dispatchEvent(new Event('ufdr-auth-expired'));
    throw new Error('Session expired. Sign in again.');
  }
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const j = await res.json();
      if (typeof j.detail === 'string') msg = j.detail;
      else if (Array.isArray(j.detail)) msg = j.detail.map((d: any) => d.msg || JSON.stringify(d)).join('; ');
    } catch { /* keep default */ }
    throw new Error(msg);
  }
  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) return res.json();
  return res.blob();
}

async function downloadFile(path: string, filename: string) {
  const token = getToken();
  const res = await fetch(`${BASE}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (res.status === 401) {
    setToken(null);
    window.dispatchEvent(new Event('ufdr-auth-expired'));
    throw new Error('Session expired. Sign in again.');
  }
  if (!res.ok) throw new Error(`Download failed (HTTP ${res.status})`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const api = {
  health: () => request('/health'),
  authConfig: (): Promise<AuthConfig> => request('/api/auth/config'),
  login: async (email: string, password: string) => {
    const form = new URLSearchParams();
    form.append('username', email);
    form.append('password', password);
    const res = await fetch(`${BASE}/api/auth/login`, { method: 'POST', body: form });
    if (!res.ok) {
      let msg = 'Login failed';
      try { const j = await res.json(); if (typeof j.detail === 'string') msg = j.detail; } catch { /* ignore */ }
      throw new Error(msg);
    }
    return res.json();
  },
  register: (email: string, password: string, full_name: string) =>
    request('/api/auth/register', { method: 'POST', body: JSON.stringify({ email, password, full_name }) }),
  me: (): Promise<Me> => request('/api/users/me'),
  changePassword: (current_password: string, new_password: string) =>
    request('/api/auth/change-password', { method: 'POST', body: JSON.stringify({ current_password, new_password }) }),
  dashboardStats: (): Promise<DashboardStats> => request('/api/dashboard/stats'),
  systemStatus: (): Promise<SystemStatus> => request('/api/system/status'),
  cases: {
    list: (): Promise<CaseRow[]> => request('/api/cases'),
    create: (data: any): Promise<CaseRow> => request('/api/cases', { method: 'POST', body: JSON.stringify(data) }),
    get: (id: string): Promise<CaseRow> => request(`/api/cases/${encodeURIComponent(id)}`),
    update: (id: string, data: any) => request(`/api/cases/${encodeURIComponent(id)}`, { method: 'PUT', body: JSON.stringify(data) }),
    archive: (id: string) => request(`/api/cases/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    devices: (id: string) => request(`/api/cases/${encodeURIComponent(id)}/devices`),
    addDevice: (id: string, name: string, device_type: string) =>
      request(`/api/cases/${encodeURIComponent(id)}/devices?name=${encodeURIComponent(name)}&device_type=${encodeURIComponent(device_type)}`, { method: 'POST' }),
    notes: (id: string) => request(`/api/cases/${encodeURIComponent(id)}/notes`),
    addNote: (id: string, content: string) =>
      request(`/api/cases/${encodeURIComponent(id)}/notes?content=${encodeURIComponent(content)}`, { method: 'POST' }),
    bookmarks: (id: string) => request(`/api/cases/${encodeURIComponent(id)}/bookmarks`),
    addBookmark: (id: string, record_id: number, note: string) =>
      request(`/api/cases/${encodeURIComponent(id)}/bookmarks?record_id=${record_id}&note=${encodeURIComponent(note)}`, { method: 'POST' }),
  },
  evidence: {
    list: (caseId: string): Promise<EvidenceRow[]> => request(`/api/cases/${encodeURIComponent(caseId)}/evidence`),
    upload: async (caseId: string, file: File, deviceId?: number) => {
      const form = new FormData();
      form.append('file', file);
      if (deviceId) form.append('device_id', String(deviceId));
      const token = getToken();
      const res = await fetch(`${BASE}/api/cases/${encodeURIComponent(caseId)}/evidence/upload`, {
        method: 'POST', body: form, headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (res.status === 401) {
        setToken(null);
        window.dispatchEvent(new Event('ufdr-auth-expired'));
        throw new Error('Session expired. Sign in again.');
      }
      if (!res.ok) {
        let msg = `Upload failed (HTTP ${res.status})`;
        try { const j = await res.json(); if (typeof j.detail === 'string') msg = j.detail; } catch { /* ignore */ }
        throw new Error(msg);
      }
      return res.json();
    },
    verify: (caseId: string, evidenceId: number): Promise<VerifyResult> =>
      request(`/api/cases/${encodeURIComponent(caseId)}/evidence/${evidenceId}/verify`),
    download: (caseId: string, evidenceId: number, filename: string) =>
      downloadFile(`/api/cases/${encodeURIComponent(caseId)}/evidence/${evidenceId}/download`, filename),
    records: (caseId: string, params?: Record<string, string | number | undefined>) =>
      request(`/api/cases/${encodeURIComponent(caseId)}/records${qs(params)}`),
  },
  search: (caseId: string, params: Record<string, string | number | undefined>): Promise<SearchResponse> =>
    request(`/api/cases/${encodeURIComponent(caseId)}/search${qs(params)}`),
  rebuildIndex: (caseId: string) =>
    request(`/api/cases/${encodeURIComponent(caseId)}/search/rebuild-index`, { method: 'POST' }),
  entities: (caseId: string, params?: Record<string, string | number | undefined>) =>
    request(`/api/cases/${encodeURIComponent(caseId)}/entities${qs(params)}`),
  anomalies: {
    list: (caseId: string, status?: string) =>
      request(`/api/cases/${encodeURIComponent(caseId)}/anomalies${qs({ status })}`),
    detect: (caseId: string) =>
      request(`/api/cases/${encodeURIComponent(caseId)}/anomalies/detect`, { method: 'POST' }),
    review: (caseId: string, id: number, status: string) =>
      request(`/api/cases/${encodeURIComponent(caseId)}/anomalies/${id}/review?status=${status}`, { method: 'PUT' }),
  },
  timeline: (caseId: string, params?: Record<string, string | number | undefined>) =>
    request(`/api/cases/${encodeURIComponent(caseId)}/timeline${qs(params)}`),
  graph: (caseId: string, params?: Record<string, string | number | undefined>) =>
    request(`/api/cases/${encodeURIComponent(caseId)}/graph${qs(params)}`),
  locations: (caseId: string, params?: Record<string, string | number | undefined>): Promise<LocationData> =>
    request(`/api/cases/${encodeURIComponent(caseId)}/locations${qs(params)}`),
  reports: {
    list: (caseId: string): Promise<ReportRow[]> => request(`/api/cases/${encodeURIComponent(caseId)}/reports`),
    create: (data: { case_id: string; report_type: string; format: string }) =>
      request(`/api/cases/${encodeURIComponent(data.case_id)}/reports`, { method: 'POST', body: JSON.stringify(data) }),
    download: (caseId: string, reportId: number, filename: string) =>
      downloadFile(`/api/cases/${encodeURIComponent(caseId)}/reports/${reportId}/download`, filename),
  },
  assistant: {
    ask: (caseId: string, question: string): Promise<AssistantAnswer> =>
      request(`/api/cases/${encodeURIComponent(caseId)}/assistant/ask`, { method: 'POST', body: JSON.stringify({ question }) }),
  },
  audit: {
    case: (caseId: string): Promise<AuditEventRow[]> => request(`/api/cases/${encodeURIComponent(caseId)}/audit`),
    verify: () => request('/api/audit/verify'),
    recent: (): Promise<AuditEventRow[]> => request('/api/audit/recent'),
  },
  demo: {
    status: () => request('/api/demo/status'),
    cases: () => request('/api/demo/cases'),
    generate: (size: string, seed: number) =>
      request('/api/demo/generate', { method: 'POST', body: JSON.stringify({ size, seed }) }),
  },
  users: {
    list: (): Promise<UserRow[]> => request('/api/users'),
    create: (data: { email: string; password: string; full_name: string; role: string }) =>
      request('/api/users', { method: 'POST', body: JSON.stringify(data) }),
    update: (id: number, data: { role?: string; is_active?: boolean; full_name?: string; password?: string }) =>
      request(`/api/users/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  },
};

export default api;
