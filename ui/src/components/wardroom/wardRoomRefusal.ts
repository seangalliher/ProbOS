/* BF-1109 (#2034 F266): the Captain's words for a Ward Room write the server refused. BF-812's rule: a 4xx is the
 * server refusing the request. A refusal by the route's crew-scope check (BF-1102) says what to do; any other 4xx
 * keeps BF-812's text. */
import { crewScopeRefusal, readJson } from '../../utils/crewScopeFetch';

/** The notice for a 4xx answer, from its status and its parsed body (`null` when the body was not read). */
export function refusalNotice(status: number, body: unknown): string {
  return crewScopeRefusal(status, body) ?? `The server refused this request (${status}). Nothing was sent.`;
}

/** The notice for a post's answer, or `null` when its status is not a 4xx. Only a 401 or 403 body is read. */
export async function postRefusal(response: Response): Promise<string | null> {
  if (!(response.status >= 400 && response.status < 500)) return null;
  return refusalNotice(response.status, [401, 403].includes(response.status) ? await readJson(response) : null);
}
