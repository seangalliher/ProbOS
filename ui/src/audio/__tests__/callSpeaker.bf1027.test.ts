/** BF-1027 (#1961): the call speaker election. Two coordinators over one fake lock manager act as two tabs of
 *  one browser profile. Each case names the section 6 mutation row it kills (or says it kills none). */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  callSpeaker, callSpeakerLockName, createCallSpeaker, mayPlayCallAudio, resetCallSpeakerForTests,
  type CallSpeaker, type CallSpeakerRole,
} from '../callSpeaker';
import { fakeLockManager, type FakeLocks } from './fakeLockManager';

const THREAD = 't';
const LOCK = 'probos-call-speaker:t';

/** About ten microtasks: enough for a grant, a `null` answer and the re-queue that follows it. */
async function settle(): Promise<void> {
  for (let turn = 0; turn < 10; turn += 1) await Promise.resolve();
}

let fake: FakeLocks;
let tabA: CallSpeaker;
let tabB: CallSpeaker;

beforeEach(() => {
  fake = fakeLockManager();
  tabA = createCallSpeaker(fake.manager);
  tabB = createCallSpeaker(fake.manager);
});

afterEach(() => {
  tabA.releaseAll();
  tabB.releaseAll();
});

describe('BF-1027 call speaker election', () => {
  // Kills no section 6 row. Fails without the `ifAvailable` first request: B would queue as `none` instead of
  // `elsewhere`, or take the call from A.
  it('the first tab to join plays the call; a second waits', async () => {
    tabA.join(THREAD);
    expect(tabA.role(THREAD)).toBe('none');
    await settle();
    expect(tabA.role(THREAD)).toBe('speaker');

    tabB.join(THREAD);
    await settle();

    expect(tabA.role(THREAD)).toBe('speaker');
    expect(tabB.role(THREAD)).toBe('elsewhere');
    expect(fake.held(LOCK)).toBe(1);
    expect(fake.queued(LOCK)).toBe(1);
  });

  // Kills C-R1 (a `null` answer that does not queue) and C-R6 (a leave that does not release the hold): without
  // either, B never becomes the speaker.
  it('closing the playing tab hands the call to the waiting one', async () => {
    const leaveA = tabA.join(THREAD);
    await settle();
    tabB.join(THREAD);
    await settle();
    expect(tabB.role(THREAD)).toBe('elsewhere');

    leaveA();
    await settle();

    expect(tabB.role(THREAD)).toBe('speaker');
    expect(tabA.role(THREAD)).toBe('none');
    expect(fake.held(LOCK)).toBe(1);
    expect(fake.queued(LOCK)).toBe(0);
  });

  // Kills C-R3 (a join that steals): B joining, leaving and joining again must leave A playing throughout.
  it('a tab that joins or rejoins never takes the call', async () => {
    tabA.join(THREAD);
    await settle();

    const leaveB = tabB.join(THREAD);
    await settle();
    expect(tabA.role(THREAD)).toBe('speaker');
    expect(tabB.role(THREAD)).toBe('elsewhere');

    leaveB();
    await settle();
    expect(tabA.role(THREAD)).toBe('speaker');

    tabB.join(THREAD);
    await settle();
    expect(tabA.role(THREAD)).toBe('speaker');
    expect(tabB.role(THREAD)).toBe('elsewhere');
    expect(fake.held(LOCK)).toBe(1);
  });

  // Kills C-R2 (no re-queue after a steal): A must wait in line again and get the call back when B leaves.
  it('taking over moves the call, and the old player waits to get it back', async () => {
    tabA.join(THREAD);
    await settle();
    const leaveB = tabB.join(THREAD);
    await settle();

    expect(tabB.takeOver(THREAD)).toBe(true);
    await settle();
    expect(tabB.role(THREAD)).toBe('speaker');
    expect(tabA.role(THREAD)).toBe('elsewhere');
    expect(fake.held(LOCK)).toBe(1);
    expect(fake.queued(LOCK)).toBe(1);

    leaveB();
    await settle();

    expect(tabA.role(THREAD)).toBe('speaker');
    expect(tabB.role(THREAD)).toBe('none');
    expect(fake.queued(LOCK)).toBe(0);
  });

  // Kills C-R5 (a leave that drops the seat while another view still holds it): the first leave must keep A playing.
  it('two views of one call in one tab share one seat', async () => {
    const leaveFirst = tabA.join(THREAD);
    const leaveSecond = tabA.join(THREAD);
    await settle();
    tabB.join(THREAD);
    await settle();
    expect(tabA.role(THREAD)).toBe('speaker');
    expect(tabB.role(THREAD)).toBe('elsewhere');
    expect(fake.held(LOCK)).toBe(1);

    leaveFirst();
    leaveFirst();
    await settle();
    expect(tabA.role(THREAD)).toBe('speaker');
    expect(tabB.role(THREAD)).toBe('elsewhere');

    leaveSecond();
    await settle();
    expect(tabB.role(THREAD)).toBe('speaker');
    expect(tabA.role(THREAD)).toBe('none');
  });

  // Kills C-R8 (`role` answering `none` where there is no lock manager): every tab must read `unsupported`.
  it('without Web Locks every tab plays as before', () => {
    const bare = createCallSpeaker(null);
    const listener = vi.fn();
    bare.subscribe(listener);

    const leave = bare.join(THREAD);
    expect(bare.role(THREAD)).toBe('unsupported');
    expect(bare.role(null)).toBe('unsupported');
    expect(bare.takeOver(THREAD)).toBe(true);
    leave();
    expect(listener).not.toHaveBeenCalled();

    // The premise of the plain-Vitest read: jsdom's navigator has no lock manager.
    expect('locks' in window.navigator).toBe(false);
    expect(callSpeaker().role(THREAD)).toBe('unsupported');
  });

  // Only `elsewhere` and `claiming` are barred. Of these rows only `claiming` kills C-R4 (a `claiming` tab that may
  // play); the others pin the rest of the table.
  it.each<[CallSpeakerRole, boolean]>([
    ['unsupported', true],
    ['none', true],
    ['speaker', true],
    ['elsewhere', false],
    ['claiming', false],
  ])('only a tab that plays the call, or one that cannot know, may speak or listen (%s)', (role, allowed) => {
    expect(mayPlayCallAudio(role)).toBe(allowed);
  });

  // Kills C-R9 (a stale rejection that resets the role): with grants held, B's aborted queued request must not
  // pull `claiming` back to `elsewhere`.
  it('taking over shows claiming until the browser grants it', async () => {
    tabA.join(THREAD);
    await settle();
    tabB.join(THREAD);
    await settle();
    const listener = vi.fn();
    tabB.subscribe(listener);

    fake.pauseGrants();
    expect(tabB.takeOver(THREAD)).toBe(true);
    expect(tabB.role(THREAD)).toBe('claiming');
    expect(listener).toHaveBeenCalledTimes(1);

    await settle();
    expect(tabB.role(THREAD)).toBe('claiming');
    expect(listener).toHaveBeenCalledTimes(1);

    fake.resumeGrants();
    await settle();
    expect(tabB.role(THREAD)).toBe('speaker');
    expect(tabA.role(THREAD)).toBe('elsewhere');
    expect(listener).toHaveBeenCalledTimes(2);
  });

  // Kills no section 6 row. Fails without one seat and one lock name per thread.
  it('each call has its own seat', async () => {
    tabA.join('t1');
    tabB.join('t2');
    await settle();

    expect(tabA.role('t1')).toBe('speaker');
    expect(tabB.role('t2')).toBe('speaker');
    expect(tabA.role('t2')).toBe('none');
    expect(tabB.role('t1')).toBe('none');
    expect(callSpeakerLockName('t1')).toBe('probos-call-speaker:t1');
    expect(fake.held('probos-call-speaker:t1')).toBe(1);
    expect(fake.held('probos-call-speaker:t2')).toBe(1);
  });

  // Kills no section 6 row. Fails without `releaseAll` in the reset, or without the reset forgetting the coordinator.
  it("the test reset releases the document's seats", async () => {
    expect('locks' in window.navigator).toBe(false);
    Object.defineProperty(window.navigator, 'locks', { configurable: true, value: fake.manager });
    try {
      const first = callSpeaker();
      first.join(THREAD);
      await settle();
      expect(first.role(THREAD)).toBe('speaker');
      expect(fake.held(LOCK)).toBe(1);

      resetCallSpeakerForTests();
      await settle();

      expect(fake.held(LOCK)).toBe(0);
      const second = callSpeaker();
      expect(second).not.toBe(first);
      expect(second.role(THREAD)).toBe('none');
    } finally {
      delete (window.navigator as { locks?: unknown }).locks;
    }
  });

  // Kills C-R7 (a leave that leaves its queued request behind): the request must be aborted and gone.
  it('leaving while waiting drops the queued request', async () => {
    const leaveA = tabA.join(THREAD);
    await settle();
    const leaveB = tabB.join(THREAD);
    await settle();
    expect(fake.queued(LOCK)).toBe(1);
    expect(fake.aborted).toBe(0);

    leaveB();
    await settle();
    expect(fake.aborted).toBe(1);
    expect(fake.queued(LOCK)).toBe(0);

    leaveA();
    await settle();
    expect(tabB.role(THREAD)).toBe('none');
    expect(fake.held(LOCK)).toBe(0);
  });
});
