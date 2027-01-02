// Cliente de /api/entreno. Los GET guardan su ultimo dato bueno para abrir sin cobertura.
export class ApiError extends Error { constructor(msg, kind) { super(msg); this.kind = kind; } }
const key = p => 'reino:' + p;
export const cached = p => { try { return JSON.parse(localStorage.getItem(key(p))); } catch { return null; } };

export async function api(path, { method = 'GET', body, timeout = 25000 } = {}) {
  let r;
  try {
    r = await fetch('/api/entreno/' + path, {
      method, redirect: 'manual', cache: 'no-store', signal: AbortSignal.timeout(timeout),
      headers: { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest', ...(body && { 'Content-Type': 'application/json' }) },
      body: body && JSON.stringify(body),
    });
  } catch (e) { throw new ApiError(e.name === 'TimeoutError' ? 'Ha tardado demasiado. Prueba otra vez.' : 'Sin conexión con el servidor.', 'net'); }
  if (r.type === 'opaqueredirect' || r.status === 401) throw new ApiError('Tu sesión ha caducado.', 'auth');
  const j = await r.json().catch(() => null);
  if (!r.ok || !j) throw new ApiError(j?.error || 'Algo ha fallado en el servidor.', 'server');
  if (method === 'GET') { try { localStorage.setItem(key(path), JSON.stringify(j)); } catch { /* cuota llena: solo se pierde el modo sin conexion */ } }
  return j;
}
