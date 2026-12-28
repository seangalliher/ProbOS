import '@testing-library/jest-dom';
import { beforeEach } from 'vitest';

// BF-765: the speech ledger is module-scoped so a claim survives a remount,
// which means it also survives a TEST -- a reply spoken in one case is already
// claimed in the next. ~40 test files reach that surface, and resetting them
// one at a time missed one, found only under shuffled ordering.
//
// `speechLedgerStore` is deliberately importless so evaluating it here cannot
// pre-empt a test file's `vi.mock` hoisting. Importing `profileTranscript`
// here instead broke an unrelated `loadThreadMessages` test exactly that way.
import { resetSharedSpeechLedger } from '../components/profile/speechLedgerStore';
// AD-1291 (BF-858): the speech arbiter's queue is module-scoped for the same
// reason the ledger is -- one audio device per document -- so it leaks between
// test cases the same way, only worse. Many voice test files stub
// `speechSynthesis.speak` with a spy that never fires `onend`, which leaves an
// entry in flight forever; without this reset the NEXT file's first utterance
// would queue behind it and never be spoken. `speechQueueStore` is importless
// for the same hoisting reason as `speechLedgerStore`: importing `voice.ts`
// here would evaluate its static imports ahead of a test file's
// `vi.mock('.../audio/voice')`.
import { resetSpeechArbiterForTests } from '../audio/speechQueueStore';
// BF-1148: whether speech plays now is module-scoped and importless for the same reason.
import { resetSpeechPlayingForTests } from '../audio/speechPlaying';
// Issue #1375: the live-read fence is module-scoped and importless for the same reason.
import { resetLiveReadFenceForTests } from '../store/liveReadFence';
// BF-1027: the call player election is module-scoped and importless for the same reason; a seat held in
// one case would otherwise decide who plays the call in the next.
import { resetCallSpeakerForTests } from '../audio/callSpeaker';
// BF-1027 (review round 1): the call-live notice channel is module-scoped and importless for the same reason.
import { resetCallLiveChannelForTests } from '../store/callLiveChannel';
import { resetCallLiveFenceForTests } from '../store/callLiveFence';

beforeEach(() => {
  resetSharedSpeechLedger();
  resetSpeechArbiterForTests();
  resetSpeechPlayingForTests();
  resetLiveReadFenceForTests();
  resetCallSpeakerForTests();
  resetCallLiveChannelForTests();
  resetCallLiveFenceForTests();
});

// AD-722b: jsdom ships a `WebSocket` global that hangs in CONNECTING and
// never resolves to onopen/onerror in tests, which would cause SelfImageTab's
// new WS-first branch to stall the existing 7 poll-based tests. Each test
// that exercises the WS branch stubs WebSocket explicitly via
// `vi.stubGlobal('WebSocket', MockWebSocket)`. Tests that don't stub get the
// `undefined` WebSocket, which makes `new WebSocket(...)` throw inside the
// try/catch in SelfImageTab — falling back to the existing poll path.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
delete (globalThis as any).WebSocket;

// BF-1027 (review round 1): Node's own BroadcastChannel reaches every channel of that name in the test process
// and keeps it alive while open, so no test opens one by accident. A test that needs the channel stubs the
// fake (`store/__tests__/fakeBroadcastChannel.ts`) with `vi.stubGlobal`.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
delete (globalThis as any).BroadcastChannel;
