// API client for UFDR Sentinel backend
const BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";

export function getToken(): string | null {
  return localStorage.getItem("ufdr_token");
}
export function setToken(t: string | null) {
  if (t) localStorage.setItem("ufdr_token", t);
  else localStorage.removeItem("ufdr_token");
}

async function request(path: string, opts: RequestInit = {}) {
  const token = getToken();
  const headers: Record<string, string> = { "Content-Type": "application/json", ...(opts.headers as any) };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(`${BASE}${path}`, { ...opts, headers });
  if (res.status === 401) {
    setToken(null);
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try { const j = await res.json(); msg = j.detail || msg; } catch {}
    throw new Error(msg);
  }
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) return res.json();
  return res.blob();
}

export const api = {
  health: () => request("/health"),
  login: (email: string, password: string) => {
    const form = new URLSearchParams();
    form.append("username", email);
    form.append("password", password);
    return fetch(`${BASE}/api/auth/login`, { method: "POST", body: form }).then(async r => {
      if (!r.ok) throw new Error("Login failed");
      return r.json();
    });
  },
  register: (email: string, password: string, full_name: string) =>
    request("/api/auth/register", { method: "POST", body: JSON.stringify({ email, password, full_name }) }),
  me: () => request("/api/users/me"),
  cases: {
    list: () => request("/api/cases"),
    create: (data: any) => request("/api/cases", { method: "POST", body: JSON.stringify(data) }),
    get: (id: string) => request(`/api/cases/${id}`),
    update: (id: string, data: any) => request(`/api/cases/${id}`, { method: "PUT", body: JSON.stringify(data) }),
    archive: (id: string) => request(`/api/cases/${id}`, { method: "DELETE" }),
    devices: (id: string) => request(`/api/cases/${id}/devices`),
    addDevice: (id: string, name: string, device_type: string) => request(`/api/cases/${id}/devices?name=${encodeURIComponent(name)}&device_type=${encodeURIComponent(device_type)}`, { method: "POST" }),
    notes: (id: string) => request(`/api/cases/${id}/notes`),
    addNote: (id: string, content: string) => request(`/api/cases/${id}/notes?content=${encodeURIComponent(content)}`, { method: "POST" }),
    bookmarks: (id: string) => request(`/api/cases/${id}/bookmarks`),
  },
  evidence: {
    list: (caseId: string) => request(`/api/cases/${caseId}/evidence`),
    upload: async (caseId: string, file: File, deviceId?: number) => {
      const form = new FormData();
      form.append("file", file);
      if (deviceId) form.append("device_id", String(deviceId));
      const token = getToken();
      const res = await fetch(`${BASE}/api/cases/${caseId}/evidence/upload`, {
        method: "POST", body: form, headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) throw new Error(await res.text());
      return res.json();
    },
    verify: (caseId: string, evidenceId: number) => request(`/api/cases/${caseId}/evidence/${evidenceId}/verify`),
    records: (caseId: string, params?: any) => request(`/api/cases/${caseId}/records${params ? "?" + new URLSearchParams(params) : ""}`),
  },
  search: (caseId: string, params: any) => request(`/api/cases/${caseId}/search?${new URLSearchParams(params)}`),
  entities: (caseId: string) => request(`/api/cases/${caseId}/entities`),
  anomalies: {
    list: (caseId: string) => request(`/api/cases/${caseId}/anomalies`),
    detect: (caseId: string) => request(`/api/cases/${caseId}/anomalies/detect`, { method: "POST" }),
    review: (caseId: string, id: number, status: string) => request(`/api/cases/${caseId}/anomalies/${id}/review?status=${status}`, { method: "PUT" }),
  },
  timeline: (caseId: string, params?: any) => request(`/api/cases/${caseId}/timeline${params ? "?" + new URLSearchParams(params) : ""}`),
  graph: (caseId: string, params?: any) => request(`/api/cases/${caseId}/graph${params ? "?" + new URLSearchParams(params) : ""}`),
  locations: (caseId: string) => request(`/api/cases/${caseId}/locations`),
  reports: {
    list: (caseId: string) => request(`/api/cases/${caseId}/reports`),
    create: (data: any) => request(`/api/cases/${data.case_id}/reports`, { method: "POST", body: JSON.stringify(data) }),
  },
  assistant: {
    ask: (caseId: string, question: string) => request(`/api/cases/${caseId}/assistant/ask`, { method: "POST", body: JSON.stringify({ question }) }),
  },
  audit: {
    case: (caseId: string) => request(`/api/cases/${caseId}/audit`),
    verify: () => request("/api/audit/verify"),
    recent: () => request("/api/audit/recent"),
  },
  demo: {
    generate: (size: string, seed: number) => request("/api/demo/generate", { method: "POST", body: JSON.stringify({ size, seed }) }),
  },
  users: {
    list: () => request("/api/users"),
  },
};
export default api;
