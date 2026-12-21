/**
 * BF-1102 (#2034 F9): the Captain's words for a refusal by `require_crew_scope` (`src/probos/routers/auth.py:53`, `:68`, `:72`).
 */
import { describe, expect, it } from 'vitest';

import { crewScopeRefusal } from '../crewScopeFetch';

describe('BF-1102 crewScopeRefusal', () => {
  it('U1 names each crew-scope refusal in the Captain\'s words', () => {
    expect(typeof crewScopeRefusal).toBe('function');
    expect(crewScopeRefusal(401, { detail: 'missing_or_malformed_authorization' }))
      .toBe('The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.');
    expect(crewScopeRefusal(401, { detail: 'invalid_token' }))
      .toBe("The token in this page's address was refused. Nothing was sent.");
    expect(crewScopeRefusal(403, { detail: 'crew_scope_token_unavailable' }))
      .toBe('The crew-scope token cannot be read on the vessel. Nothing was sent.');
  });

  it('U2 is null for any other answer, including a matching code under another status', () => {
    expect(typeof crewScopeRefusal).toBe('function');
    expect(crewScopeRefusal(403, { error: 'intent_denied', reason: 'rbac' })).toBeNull();
    expect(crewScopeRefusal(403, { detail: 'Forbidden' })).toBeNull();
    expect(crewScopeRefusal(401, { detail: 'something_else' })).toBeNull();
    expect(crewScopeRefusal(403, { detail: 'invalid_token' })).toBeNull();
    expect(crewScopeRefusal(500, { detail: 'crew_scope_token_unavailable' })).toBeNull();
    expect(crewScopeRefusal(401, null)).toBeNull();
    expect(crewScopeRefusal(200, { response: 'ok' })).toBeNull();
  });
});
