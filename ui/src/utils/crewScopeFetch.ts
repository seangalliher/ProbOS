/* AD-1378 (#1935) S1-H/S2-H: one same-origin fetch that carries the page's crew-scope token.
 * The token is the page's `?token=` (as threadApi.ts:101-104); headers are MERGED, never replaced. */

/** The page's `?token=`, or `''` when it has none. */
export function pageToken(): string {
  return new URLSearchParams(window.location.search).get('token') ?? '';
}

/** `fetch` for a same-origin route behind `require_crew_scope`: no redirect, no cache. `init.headers`
 *  (any `HeadersInit` form) is merged; the page's token, when there is one, takes `Authorization`. */
export function crewScopeFetch(input: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = pageToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  return fetch(input, { ...init, mode: 'same-origin', redirect: 'error', cache: 'no-store', headers });
}

export function jsonPost(input: string, body: unknown): Promise<Response> {
  return crewScopeFetch(input, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

/** The parsed JSON body, or `null` when the body is not JSON. */
export async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function detailOf(body: unknown): unknown {
  return typeof body === 'object' && body !== null ? (body as Record<string, unknown>).detail : undefined;
}

function detailField(body: unknown, field: 'code' | 'message'): string | null {
  const detail = detailOf(body);
  if (typeof detail !== 'object' || detail === null) return null;
  const value = (detail as Record<string, unknown>)[field];
  return typeof value === 'string' ? value : null;
}

/** FastAPI answers `{"detail": "<code>"}`, or `{"detail": {"code": "<code>", ...}}` when a refusal carries fields. */
export function errorCode(body: unknown): string | null {
  const detail = detailOf(body);
  return typeof detail === 'string' ? detail : detailField(body, 'code');
}

export function errorMessage(body: unknown): string | null {
  return detailField(body, 'message');
}
