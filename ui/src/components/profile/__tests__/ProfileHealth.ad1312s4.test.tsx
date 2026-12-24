/**
 * AD-1312 S4 (S4-D7, S4-D8), section 6.12: the Health tab without Trust and with the cooldown draft, and the Info tab's reported trust.
 * Health is mounted with its real host, strip and profile validator and `fetch` stubbed, so the profile read and the PUT's URL, headers
 * and body are what the ship would receive, in the order it would receive them. Health reads no store. The Info tab is mounted as
 * ProfileInfoTab.volumeSlider.test.tsx mounts it, with its audio and store modules replaced. jsdom does not step a range on a key: a
 * step here is the focus, the key and the change event the browser sends after one ArrowRight (the browser spec presses the real key).
 */
import { Profiler } from 'react';
import { describe, it, expect, afterEach, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within, type RenderResult } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { Agent, AgentProfileData } from '../../../store/types';

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  getAvailableVoices: vi.fn(() => []),
  speakResponse: vi.fn(),
}));

vi.mock('../../../store/useStore', () => {
  const _state = {
    wardRoomDmChannels: [],
    refreshWardRoomDmChannels: vi.fn(),
    activeGame: null,
    challengeAgent: vi.fn(),
  };
  const useStore = ((selector: (s: typeof _state) => unknown) =>
    selector(_state)) as unknown as { getState: () => typeof _state };
  useStore.getState = () => _state;
  return { useStore };
});

import { ProfileHealthTab } from '../ProfileHealthTab';
import { ProfileInfoTab } from '../ProfileInfoTab';

const keys: Array<{ key: string; prevented: boolean }> = [];
const strips: boolean[] = [];

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  keys.length = 0;
  strips.length = 0;
});

type Reply = () => Response | Promise<Response>;
type Reload = (rendered: RenderResult, shown: AgentProfileData, refresh: () => void) => void;
interface Call { url: string; method: string; headers: unknown; body: string | null }

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
const fail: Reply = () => { throw new TypeError('network down'); };
/** One macrotask: every microtask chain a held answer set going (parse, setter, next call) has run to its end when this resolves. */
const turn = (): Promise<void> => new Promise((resolve) => { setTimeout(resolve, 0); });

function held<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve: (value: T) => void = () => undefined;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

const AGENT: Agent = {
  id: 'a1', agentType: 'CognitiveAgent', callsign: 'Ezri', displayName: 'Counselor', pool: 'crew', state: 'active',
  confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
};
const SPOCK: Agent = { ...AGENT, id: 'a2', callsign: 'Spock', displayName: 'Science Officer' };

/** A profile `validProfile` accepts: the shape the ship's GET /api/agent/{id}/profile answers. */
function profile(over: Partial<AgentProfileData> = {}): AgentProfileData {
  return {
    id: 'a1', agentType: 'CognitiveAgent', callsign: 'Ezri', displayName: 'Counselor', rank: 'lieutenant', agencyLevel: 'autonomous',
    department: 'medical', personality: {}, specialization: ['counseling'], trust: 0.62, trustHistory: [0.4, 0.5, 0.62], confidence: 0.8,
    state: 'active', tier: 'domain', pool: 'crew', hebbianConnections: [], memoryCount: 0, uptime: 0, proactiveCooldown: 300, isCrew: true,
    ...over,
  };
}

/** The ship: the profile reads answer in order (the last answer repeats), a PUT answers `write`, and any other request throws. */
function ship(reads: Array<object | Reply>, write: Reply = () => json({ cooldown: 330 })): Call[] {
  const calls: Call[] = [];
  let served = 0;
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const call: Call = {
      url: String(input), method: init?.method ?? 'GET', headers: init?.headers, body: typeof init?.body === 'string' ? init.body : null,
    };
    calls.push(call);
    if (call.method === 'PUT' && call.url === '/api/agent/a1/proactive-cooldown') return write();
    if (call.method === 'GET' && call.url === '/api/agent/a1/profile') {
      const answer = reads[Math.min(served, reads.length - 1)];
      served += 1;
      return typeof answer === 'function' ? (answer as Reply)() : json(answer);
    }
    throw new Error(`no answer is scripted for ${call.method} ${call.url}`);
  }));
  return calls;
}
const methods = (calls: Call[]): string[] => calls.map((call) => call.method);

/** Records every key as the parent sees it (after the slider's own handler) and, once per committed render, whether the strip is on screen. */
const frame = (child: React.JSX.Element): React.JSX.Element => (
  <Profiler id="health" onRender={() => { strips.push(document.querySelector('[data-testid="cooldown-draft"]') !== null); }}>
    <div onKeyDown={(event) => { keys.push({ key: event.key, prevented: event.defaultPrevented }); }}>{child}</div>
  </Profiler>
);
const health = (data: AgentProfileData | null, onRefresh: () => void, agent: Agent = AGENT): React.JSX.Element => (
  frame(<ProfileHealthTab profileData={data} agent={agent} onRefresh={onRefresh} />)
);

const slider = (): HTMLInputElement => screen.getByRole('slider', { name: 'Proactive think interval' }) as HTMLInputElement;
const valueText = (): string => slider().nextElementSibling?.textContent ?? '';
const strip = (): HTMLElement => screen.getByTestId('cooldown-draft');
const applyButton = (): HTMLElement => screen.getByTestId('cooldown-draft-confirm');
const discardButton = (): HTMLElement => screen.getByTestId('cooldown-draft-cancel');
const stripStatus = (): string => within(strip()).getByRole('status').textContent ?? '';
const textOf = (testId: string): string => screen.getByTestId(testId).textContent ?? '';
const draftTexts = (): Array<string | null> => Array.from(strip().querySelectorAll('dd'), (node) => node.textContent);
const escapes = (): Array<{ key: string; prevented: boolean }> => keys.filter((entry) => entry.key === 'Escape');

function arrowRight(): void {
  const input = slider();
  act(() => { input.focus(); });
  fireEvent.keyDown(input, { key: 'ArrowRight' });
  fireEvent.change(input, { target: { value: String(Number(input.value) + 30) } });
  fireEvent.keyUp(input, { key: 'ArrowRight' });
}

const STALE_AT_CHECK = 'Now 10 min at the last Apply check; this draft was made from 5 min.';

describe('ProfileHealthTab and ProfileInfoTab (AD-1312 S4, 6.12)', () => {
  it('6.12-1 Health has no Trust heading, sparkline or high, medium and low words; with no profile, a non-crew one or no interval it has no slider and no cooldown-draft', () => {
    const errors = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    const crew = profile();
    const view = render(health(crew, vi.fn()));

    // Premise: the profile carries a trust of 0.62 and three history values (the old block drew both), and the crew profile renders the slider.
    expect(crew.trust).toBe(0.62);
    expect(crew.trustHistory).toHaveLength(3);
    expect(screen.getByRole('slider', { name: 'Proactive think interval' })).toBeInTheDocument();

    expect(view.container.textContent).not.toMatch(/trust/i);
    expect(view.container.textContent).not.toContain('62%');
    expect(screen.queryByText(/^(high|medium|low)$/i)).toBeNull();
    expect(view.container.querySelector('polyline')).toBeNull();

    for (const hidden of [null, profile({ isCrew: false }), profile({ proactiveCooldown: null })]) {
      view.rerender(health(hidden, vi.fn()));
      expect(screen.queryByRole('slider')).toBeNull();
      expect(screen.queryByTestId('cooldown-draft')).toBeNull();
    }
    expect(errors).not.toHaveBeenCalled();
  });

  it('6.12-2 ProfileInfoTab shows "Trust score (reported)" 62% with its caption directly after the Rank row, and no verdict word', async () => {
    render(<ProfileInfoTab profileData={profile()} agent={AGENT} />);
    await act(async () => { await turn(); });

    const rank = screen.getByText('Rank:').parentElement as HTMLElement;
    // Premise: this is the Rank row, and the Agency row is the one that followed it before the trust row existed.
    expect(rank.textContent).toBe('Rank: Lieutenant');
    const trust = rank.nextElementSibling as HTMLElement;
    expect(trust.textContent).toBe('Trust score (reported): 62%');
    expect(within(trust).getByTestId('profile-trust').textContent).toBe('62%');
    const caption = screen.getByTestId('profile-trust-caption');
    expect(trust.nextElementSibling).toBe(caption);
    expect(caption.textContent).toBe('The ship sends a number whether or not trust was measured.');
    expect(caption.nextElementSibling?.textContent).toBe('Agency: Autonomous');
    expect(screen.queryByText(/^(high|medium|low)$/i)).toBeNull();
  });

  it('6.12-3 the slider is named "Proactive think interval"; one ArrowRight from 300 opens cooldown-draft (Now 5 min, Change 5 min 30 s), focus stays on the slider and no PUT is sent', () => {
    const calls = ship([profile()]);
    render(health(profile(), vi.fn()));
    const input = slider();

    // Premise: the slider reads 300 (5 min) and no draft is open.
    expect(input.value).toBe('300');
    expect(valueText()).toBe('5 min');
    expect(screen.queryByTestId('cooldown-draft')).toBeNull();

    arrowRight();

    expect(draftTexts()).toEqual([
      'Ezri', 'Proactive think interval (how often this crew member reviews activity independently)', '5 min', '5 min 30 s',
      'Source not reported', "Replaces any think-interval override, including one the Counselor set; the Counselor's reason is removed.",
    ]);
    expect(input.value).toBe('330');
    expect(valueText()).toBe('5 min 30 s');
    expect(document.activeElement).toBe(input);
    expect(calls).toEqual([]);
  });

  it('6.12-4 Apply reads the profile, then sends exactly one PUT with {"cooldown":330}, calls onRefresh once and says C1; the ship\'s other answers say C2 to C5', async () => {
    const user = userEvent.setup();
    const reply = held<Response>();
    const calls = ship([profile()], () => reply.promise);
    const onRefresh = vi.fn();
    const view = render(health(profile(), onRefresh));
    arrowRight();
    await user.click(applyButton());
    await waitFor(() => expect(methods(calls)).toEqual(['GET', 'PUT']));

    expect(calls.map((call) => `${call.method} ${call.url}`)).toEqual(['GET /api/agent/a1/profile', 'PUT /api/agent/a1/proactive-cooldown']);
    expect(Object.fromEntries(new Headers(calls[1].headers as HeadersInit))).toEqual({ 'content-type': 'application/json' });
    expect(calls[1].body).toBe('{"cooldown":330}');

    // The write is in flight: Apply is busy and still focused, a step of the slider changes nothing, and nothing has been refreshed.
    expect(applyButton()).toHaveAttribute('aria-busy', 'true');
    expect(document.activeElement).toBe(applyButton());
    fireEvent.change(slider(), { target: { value: '360' } });
    expect(slider().value).toBe('330');
    expect(onRefresh).not.toHaveBeenCalled();

    await act(async () => { reply.resolve(json({ cooldown: 330 })); });
    await screen.findByTestId('cooldown-draft-outcome');
    expect(calls).toHaveLength(2);
    expect(onRefresh).toHaveBeenCalledTimes(1);
    expect(textOf('cooldown-draft-outcome')).toBe('Applied. The think interval is now 5 min 30 s.');
    expect(screen.queryByTestId('cooldown-draft')).toBeNull();
    expect(document.activeElement).toBe(slider());

    // The room's reload brings the new value; the outcome stays.
    view.rerender(health(profile({ proactiveCooldown: 330 }), onRefresh));
    expect(slider().value).toBe('330');
    expect(valueText()).toBe('5 min 30 s');
    expect(textOf('cooldown-draft-outcome')).toBe('Applied. The think interval is now 5 min 30 s.');

    // C2 and C3 finish with the outcome line; C4 and C5 keep the strip with its status and Apply usable. Each refreshes once and reads the profile once.
    const answers: Array<[string, Reply, string, boolean]> = [
      ['C2', () => json({ cooldown: 300 }), 'Applied; the ship reports 5 min.', true],
      ['C3', () => json({}), 'Applied; the ship did not report the new interval.', true],
      ['C4', fail, 'No answer. The profile is read again to show the current interval.', false],
      ['C5', () => json({}, 500), 'The ship answered HTTP 500. The profile is read again to show the current interval.', false],
    ];
    for (const [id, write, sentence, finishes] of answers) {
      cleanup();
      const refresh = vi.fn();
      const run = ship([profile()], write);
      render(health(profile(), refresh));
      arrowRight();
      await user.click(applyButton());
      if (finishes) {
        await waitFor(() => expect(textOf('cooldown-draft-outcome'), id).toBe(sentence));
        expect(screen.queryByTestId('cooldown-draft'), id).toBeNull();
      } else {
        await waitFor(() => expect(stripStatus(), id).toBe(sentence));
        expect(applyButton(), id).not.toHaveAttribute('aria-busy');
        expect(applyButton(), id).not.toHaveAttribute('aria-disabled');
        expect(document.activeElement, id).toBe(applyButton());
        expect(screen.queryByTestId('cooldown-draft-outcome'), id).toBeNull();
      }
      expect(methods(run), id).toEqual(['GET', 'PUT']);
      expect(refresh, id).toHaveBeenCalledTimes(1);
    }
  });

  it('6.12-5 a changed profile makes the draft stale; Discard and Escape on the slider end a draft; a stale fresh read sends no PUT and stays stale; a failed one says T3', async () => {
    const user = userEvent.setup();

    // The room's value changes under the draft: Apply is aria-disabled and sends nothing; Discard shows the room's value and focuses the slider.
    // The ship's one scripted read (600) is the fresh read of the stale run below; nothing before it reads.
    const calls = ship([profile({ proactiveCooldown: 600 })]);
    const onRefresh = vi.fn();
    const view = render(health(profile(), onRefresh));
    arrowRight();
    expect(applyButton()).not.toHaveAttribute('aria-disabled');
    view.rerender(health(profile({ proactiveCooldown: 600 }), onRefresh));
    expect(applyButton()).toHaveAttribute('aria-disabled', 'true');
    expect(textOf('cooldown-draft-stale')).toBe('Now 10 min; this draft was made from 5 min.');
    await user.click(applyButton());
    expect(calls).toEqual([]);
    await user.click(discardButton());
    expect(screen.queryByTestId('cooldown-draft')).toBeNull();
    expect(slider().value).toBe('600');
    expect(valueText()).toBe('10 min');
    expect(document.activeElement).toBe(slider());

    // A new draft ends on Escape in the slider, which is prevented for the room; with no draft open Escape is left alone.
    arrowRight();
    expect(strip()).toBeInTheDocument();
    expect(slider().value).toBe('630');
    expect(fireEvent.keyDown(slider(), { key: 'Escape' })).toBe(false);
    expect(escapes()).toEqual([{ key: 'Escape', prevented: true }]);
    expect(screen.queryByTestId('cooldown-draft')).toBeNull();
    expect(slider().value).toBe('600');
    expect(valueText()).toBe('10 min');
    expect(document.activeElement).toBe(slider());
    expect(fireEvent.keyDown(slider(), { key: 'Escape' })).toBe(true);
    expect(escapes()).toEqual([{ key: 'Escape', prevented: true }, { key: 'Escape', prevented: false }]);

    // Apply's fresh read finds 600 while the room still says 300: no PUT, the found value is shown at once, and the draft stays stale whatever
    // the parent's reload brings. onRefresh is a mock that never rerenders (a held reload); the reload is then nothing, the same profile after
    // a failed reload, or another value.
    const staleRun = async (name: string, rendered: RenderResult, shown: AgentProfileData, refresh: () => void, run: Call[], reload: Reload): Promise<void> => {
      arrowRight();
      await user.click(applyButton());
      await waitFor(() => expect(stripStatus(), name).toBe(STALE_AT_CHECK));
      expect(methods(run), name).toEqual(['GET']);
      expect(refresh, name).toHaveBeenCalledTimes(1);
      expect(document.activeElement, name).toBe(discardButton());
      expect(applyButton(), name).toHaveAttribute('aria-disabled', 'true');
      expect(textOf('cooldown-draft-stale'), name).toBe(STALE_AT_CHECK);

      reload(rendered, shown, refresh);
      expect(applyButton(), name).toHaveAttribute('aria-disabled', 'true');
      expect(textOf('cooldown-draft-stale'), name).toBe(STALE_AT_CHECK);
      expect(methods(run), name).toEqual(['GET']);
    };
    const reloads: Array<[string, Reload]> = [
      ['the reload never reaches the tab', () => undefined],
      ['a failed reload keeps the last profile object', (rendered, shown, refresh) => rendered.rerender(health(shown, refresh))],
      ['a reload brings 900', (rendered, _shown, refresh) => rendered.rerender(health(profile({ proactiveCooldown: 900 }), refresh))],
    ];
    // First run: this mount, rerendered back at 300. The next runs mount again.
    const back = profile();
    view.rerender(health(back, onRefresh));
    expect(slider().value).toBe('300');
    await staleRun(reloads[0][0], view, back, onRefresh, calls, reloads[0][1]);
    for (const [name, reload] of reloads.slice(1)) {
      cleanup();
      const run = ship([profile({ proactiveCooldown: 600 })]);
      const refresh = vi.fn();
      const mounted = profile();
      await staleRun(name, render(health(mounted, refresh)), mounted, refresh, run, reload);
    }

    // A fresh read that fails, or answers another crew member's profile, says T3 and sends nothing; Apply stays usable and focused.
    const unreadable: Array<[string, Reply]> = [['a read that fails', fail], ["another crew member's profile", () => json(profile({ id: 'a2' }))]];
    for (const [name, read] of unreadable) {
      cleanup();
      const run = ship([read]);
      const refresh = vi.fn();
      render(health(profile(), refresh));
      arrowRight();
      await user.click(applyButton());
      await waitFor(() => expect(stripStatus(), name).toBe('Could not read the current value. Nothing was sent.'));
      expect(methods(run), name).toEqual(['GET']);
      expect(refresh, name).not.toHaveBeenCalled();
      expect(applyButton(), name).not.toHaveAttribute('aria-disabled');
      expect(applyButton(), name).not.toHaveAttribute('aria-busy');
      expect(document.activeElement, name).toBe(applyButton());
    }
  });

  it('6.12-6 a 400 says T4 with the server detail and keeps the strip; another crew member removes the draft during render', async () => {
    const user = userEvent.setup();
    const calls = ship([profile()], () => json({ detail: 'cooldown out of range' }, 400));
    const refresh = vi.fn();
    const view = render(health(profile(), refresh));
    arrowRight();
    await user.click(applyButton());
    await waitFor(() => expect(stripStatus()).toBe('Refused: cooldown out of range. Nothing changed.'));
    expect(methods(calls)).toEqual(['GET', 'PUT']);
    expect(refresh).not.toHaveBeenCalled();
    expect(document.activeElement).toBe(applyButton());
    expect(applyButton()).not.toHaveAttribute('aria-busy');

    // Premise: Ezri's draft was on screen in the last committed render. The render-phase clear discards renders React never commits.
    expect(strips[strips.length - 1]).toBe(true);
    const committed = strips.length;

    view.rerender(health(profile({ id: 'a2', callsign: 'Spock' }), refresh, SPOCK));
    expect(strips.length).toBeGreaterThan(committed);
    expect(strips.slice(committed).every((present) => !present)).toBe(true);
    expect(screen.queryByTestId('cooldown-draft')).toBeNull();
    expect(slider().value).toBe('300');
  });

  it('6.12-7 a tab unmounted while Apply\'s fresh read is pending sends no PUT, calls no onRefresh and logs no error', async () => {
    const user = userEvent.setup();

    // Control: the same steps without the unmount send the PUT, as 6.12-4 shows.
    const control = held<Response>();
    const kept = ship([() => control.promise]);
    const keptRefresh = vi.fn();
    render(health(profile(), keptRefresh));
    arrowRight();
    await user.click(applyButton());
    await waitFor(() => expect(methods(kept)).toEqual(['GET']));
    await act(async () => { control.resolve(json(profile())); });
    await waitFor(() => expect(methods(kept)).toEqual(['GET', 'PUT']));
    await waitFor(() => expect(keptRefresh).toHaveBeenCalledTimes(1));
    cleanup();

    const errors = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    const pending = held<Response>();
    const calls = ship([() => pending.promise]);
    const refresh = vi.fn();
    const view = render(health(profile(), refresh));
    arrowRight();
    await user.click(applyButton());
    await waitFor(() => expect(methods(calls)).toEqual(['GET']));

    view.unmount();
    // Ten macrotasks: far more than the control leg's read, parse and write need to complete.
    await act(async () => { pending.resolve(json(profile())); for (let step = 0; step < 10; step += 1) await turn(); });

    expect(methods(calls)).toEqual(['GET']);
    expect(refresh).not.toHaveBeenCalled();
    expect(errors).not.toHaveBeenCalled();
  });
});
