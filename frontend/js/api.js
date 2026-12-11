// API client: attaches the session token and turns error responses into exceptions.
const KEY = 'restolux.session';
let memory = null;

function read() {
  try { return JSON.parse(localStorage.getItem(KEY)) || memory; } catch { return memory; }
}

export const session = {
  get token() { return read()?.token || null; },
  get user() { return read()?.user || null; },
  save(token, user) {
    memory = { token, user };
    try { localStorage.setItem(KEY, JSON.stringify(memory)); } catch { /* storage unavailable */ }
  },
  setUser(user) { this.save(this.token, user); },
  clear() { memory = null; try { localStorage.removeItem(KEY); } catch { /* ignore */ } },
};

export class ApiError extends Error {
  constructor(status, message, details) { super(message); this.status = status; this.details = details || {}; }
}

export async function api(path, { method = 'GET', body, raw = false } = {}) {
  const headers = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (session.token) headers.Authorization = `Bearer ${session.token}`;
  let res;
  try {
    res = await fetch(`/api${path}`, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Check your connection.');
  }
  if (res.status === 401 && session.token && !path.startsWith('/auth/login')) {
    session.clear();
    window.dispatchEvent(new CustomEvent('restolux:logout', { detail: 'Your session has ended. Please sign in again.' }));
  }
  if (raw) {
    if (!res.ok) throw new ApiError(res.status, 'Download failed');
    return res;
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, data?.error?.message || 'Request failed', data?.error?.details);
  return data;
}

export const qs = (params) => {
  const p = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== '') p.set(k, v); });
  const s = p.toString();
  return s ? `?${s}` : '';
};

/** Upload one image file as multipart form data. */
export async function apiUpload(path, file) {
  const form = new FormData();
  form.append('photo', file);
  const headers = {};
  if (session.token) headers.Authorization = `Bearer ${session.token}`;
  let res;
  try { res = await fetch(`/api${path}`, { method: 'POST', headers, body: form }); }
  catch { throw new ApiError(0, 'Upload failed. Check your connection.'); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, data?.error?.message || 'Upload failed', data?.error?.details);
  return data;
}
