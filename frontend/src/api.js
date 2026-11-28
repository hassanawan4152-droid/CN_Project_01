const EXPIRED = ['Not logged in', 'Token expired', 'Invalid token'];

function csrf() {
  const m = document.cookie.match(/(?:^|; )csrf_access_token=([^;]+)/);
  return m ? m[1] : '';
}

export async function api(path, method = 'GET', body) {
  const headers = { 'Content-Type': 'application/json' };
  if (method !== 'GET') headers['X-CSRF-TOKEN'] = csrf();
  const res = await fetch('/api/v1' + path, {
    method,
    headers,
    credentials: 'include',
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && EXPIRED.includes(data.error)) {
    window.dispatchEvent(new Event('session-expired'));
  }
  return { ok: res.ok, status: res.status, data };
}
