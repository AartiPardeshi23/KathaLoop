/** Same-origin or configured-origin API client. Authentication remains in an HttpOnly cookie. */

export function getApiBase() {
  const isNative =
    typeof window !== 'undefined' &&
    window.Capacitor?.isNativePlatform?.();

  const custom =
    typeof window !== 'undefined'
      ? (
          window.KATHALOOP_API_BASE ||
          localStorage.getItem('kathaloop_api_base') ||
          ''
        )
      : '';

  // Ignore the old emulator URL on Android.
  if (
    custom &&
    !(isNative && custom.includes('10.0.2.2'))
  ) {
    return custom.replace(/\/+$/, '');
  }

  // Production Android backend.
  if (isNative) {
    return 'https://kathaloop.onrender.com';
  }

  return '';
}

export function setApiBase(url) {
  if (typeof localStorage !== 'undefined') localStorage.setItem('kathaloop_api_base', (url || '').trim().replace(/\/+$/, ''));
}
export let csrfToken = '';
export function setCSRF(value) { csrfToken = value || ''; }
export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}
export async function api(path, { method = 'GET', body, headers = {}, signal, keepalive = false } = {}) {
  const base = getApiBase();
  const options = { method, credentials: base ? 'include' : 'same-origin', headers: { ...headers }, signal, keepalive };
  if (method !== 'GET' && method !== 'HEAD') options.headers['X-CSRF-Token'] = csrfToken;
  if (body !== undefined) {
    if (body instanceof Blob || body instanceof ArrayBuffer) options.body = body;
    else { options.body = JSON.stringify(body); options.headers['Content-Type'] = 'application/json'; }
  }
  let response;
  try { response = await fetch(`${base}${path}`, options); }
  catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError('Cannot reach the local server. Keep the startup terminal open and try again.', 0);
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(data.error || `Request failed (${response.status}).`, response.status);
  if (data.csrf) setCSRF(data.csrf);
  return data;
}
export async function initializeSession() { return api('/api/session'); }
export async function uploadFile(path, file, duration, onProgress) {
  const base = getApiBase();
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('PUT', `${base}${path}`); xhr.withCredentials = Boolean(base); xhr.setRequestHeader('X-CSRF-Token', csrfToken);
    xhr.setRequestHeader('Content-Type', duration !== undefined ? 'video/mp4' : 'text/vtt');
    if (duration !== undefined) xhr.setRequestHeader('X-Video-Duration', String(duration));
    xhr.upload.onprogress = e => { if (e.lengthComputable) onProgress?.(Math.round(e.loaded / e.total * 100)); };
    xhr.onload = () => {
      let data; try { data = JSON.parse(xhr.responseText); } catch { data = {}; }
      if (xhr.status >= 200 && xhr.status < 300) resolve(data);
      else reject(new ApiError(data.error || 'Upload failed.', xhr.status));
    };
    xhr.onerror = () => reject(new ApiError('The upload could not reach the server.', 0));
    xhr.send(file);
  });
}
