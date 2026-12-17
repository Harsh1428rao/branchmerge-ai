export const API = import.meta.env.VITE_API_URL || 'http://localhost:8000';
let selectedWorkspace=null;
export function setActiveWorkspace(id){selectedWorkspace=id}
export function workspaceHeaders(){return selectedWorkspace==null?{}:{'X-Workspace-ID':String(selectedWorkspace)}}

export async function errorMessage(response) {
  const raw = await response.text();
  const requestId = response.headers.get("X-Request-ID");
  const suffix = response.status >= 500 && requestId ? " (Request ID: " + requestId + ")" : "";
  try {
    const body = JSON.parse(raw);
    if (typeof body.detail === 'string') return body.detail + suffix;
    if (Array.isArray(body.detail)) return body.detail.map(e => e.msg).join('; ');
    if (typeof body.message === 'string') return body.message + suffix;
  } catch { /* plain response */ }
  return (raw || `Request failed (HTTP ${response.status}).`) + suffix;
}

export async function api(path, method = 'GET', body) {
  const response = await fetch(API + path, {
    method, credentials: 'include', cache:'no-store', headers: {'Content-Type':'application/json',...workspaceHeaders()},
    ...(body !== undefined ? {body: JSON.stringify(body)} : {}),
  });
  if (!response.ok) {
    const error = Error(await errorMessage(response)); error.status=response.status;
    if(response.status===401 && !path.startsWith('/auth/')) sessionExpired();
    throw error;
  }
  return response.json();
}

export const sessionExpired = () => window.dispatchEvent(new Event('branchmerge-session-expired'));
