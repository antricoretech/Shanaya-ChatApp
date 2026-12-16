'use client';

export interface AdminUser {
  id: string;
  email: string;
  display_name: string;
  role: 'super_admin' | 'content_editor' | 'support_operator' | 'auditor';
  status: string;
  mfa_enabled: boolean;
  last_login_at?: string;
  created_at: string;
}

export interface AdminSession {
  admin: AdminUser;
  csrf_token: string;
}

export async function adminFetch<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const csrf = typeof window !== 'undefined' ? sessionStorage.getItem('shanaya_admin_csrf') : null;
  const headers = new Headers(options.headers || {});
  headers.set('Accept', 'application/json');

  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  if (csrf && ['POST', 'PUT', 'PATCH', 'DELETE'].includes(options.method?.toUpperCase() || '')) {
    headers.set('x-admin-csrf-token', csrf);
    headers.set('x-csrf-token', csrf);
  }

  const res = await fetch(`/api/v1/admin${path}`, {
    ...options,
    headers,
    credentials: 'include',
  });

  if (!res.ok) {
    let errCode = 'admin_error';
    let errMsg = `Server returned status ${res.status}`;
    try {
      const data = await res.json();
      if (data.error) {
        errCode = data.error.code || errCode;
        errMsg = data.error.message || errMsg;
      }
    } catch {
      // non-json response
    }
    const err = new Error(errMsg) as any;
    err.status = res.status;
    err.code = errCode;
    throw err;
  }

  return res.json();
}
