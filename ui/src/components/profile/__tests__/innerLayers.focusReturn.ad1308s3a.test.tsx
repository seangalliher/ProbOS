/**
 * AD-1308 S3a 6.7: the inner layers of a crew member's quarters return focus to their opener when they close (S3a-D6, F64).
 * One case per row of the contract's 4.5, plus eight that cover the avatar layers' disabled openers, the add control's
 * popover, layers that stop being rendered while their flag stays set, the room changing under the add control and the template
 * picker beside the create form: the real component, the real store and the real layer, opened from its opener and closed by its
 * own Escape (the template picker and the avatar editor by their Cancel: neither takes focus when it opens, so an Escape would not
 * reach them) or, in the four cases before the last, by the change the case names.
 * Where focus is is the point, so every case first puts focus INSIDE the layer, which a layer closed with focus still on its
 * opener would not (that case passes with no hook at all), and then reads `document.activeElement`. "+ Create Task" is replaced
 * while its form is open, so that case asserts the live element, not the one it clicked.
 *
 * The eight added cases: the add control opens an inline picker in every room but the Captain's 1:1 home DM, and its Escape
 * returns focus to the control. The avatar window's two toggles are DISABLED by the time their layer closes, when a proposal
 * arrives while the editor is open (closed by its Cancel) and when the last allowed revision is submitted from the note (closed by
 * its own submit): a disabled button takes no focus, so focus goes to the avatar window, the dialog. The next four cover a layer
 * that goes away with something other than its own close: the avatar revision note when its proposal is approved away or a
 * proposal update reaches the cap (focus goes to the avatar window), and the add control's two layers when the room changes under
 * them. Those two render the real ProfileChatTab, whose header is keyed by its room: an open picker or seeded New Chat closes with
 * the room and the composer takes focus, as on any room entry, and a New Chat opened afterwards is seeded with the new room's host.
 * The last case closes the template picker by its Cancel while the create form is open: its opener is unmounted then, so focus
 * goes to the form's title field. The doubles are the ones the existing harnesses of these components use; the store is put back
 * after each case.
 */
import { useState, type ReactElement } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, type RenderResult } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  getAvailableVoices: vi.fn(() => []),
  speakResponse: vi.fn(),
  // The real ProfileChatTab, which the room-change cases render, reads these two as well.
  stripMarkdownForSpeech: (s: string) => s,
  onSpeechEvent: vi.fn(() => () => {}),
}));
vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => false,
  startListening: vi.fn(),
  stopListening: vi.fn(),
}));
vi.mock('@react-three/fiber', () => ({ Canvas: () => null }));
vi.mock('@react-three/drei', () => ({ OrbitControls: () => null }));
vi.mock('../CrewVRM', () => ({ CrewVRM: () => null }));
vi.mock('../ParametricAvatar', () => ({ ParametricAvatar: () => null }));
// NewChatModal, opened by both New Chat sites, imports createThread; the header imports the rest. The conversation tab keeps its own reads.
vi.mock('../../sidebar/threadApi', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../sidebar/threadApi')>()),
  createThread: vi.fn(),
  patchThread: vi.fn(),
  addParticipant: vi.fn(),
  removeParticipant: vi.fn(),
  setMeetingActive: vi.fn(),
  appendMessage: vi.fn(),
}));

import { CrewAvatarPopout } from '../CrewAvatarPopout';
import { EmptyChatAddPeople } from '../EmptyChatAddPeople';
import { GroupChatHeader } from '../GroupChatHeader';
import { ProfileChatTab } from '../ProfileChatTab';
import { ProfileInfoTab } from '../ProfileInfoTab';
import { ProfileWorkTab } from '../ProfileWorkTab';
import type { AgentSignals } from '../avatarSignals';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent, AgentProfileData, AvatarDSLDict } from '../../../store/types';

const PROPOSAL_BODY = {
  agent_id: 'agent-007',
  voice_profile: { voice_name: 'Aria', pitch: 1.05, rate: 0.92, volume: 0.85 },
  rationale: 'warm cadence',
};

const VOICE_AGENT = {
  id: 'agent-007', name: 'Counselor', agent_type: 'counselor', state: 'active', isCrew: true,
} as unknown as Agent;

const PROFILE_DATA = {
  id: 'agent-007', rank: 'lieutenant', agencyLevel: 'autonomous', department: 'bridge', callsign: 'Troi',
  displayName: 'Counselor', personality: {}, specialization: [], trust: 0.55, trustHistory: [], hebbianConnections: [],
  voiceProfile: { voice_name: '', pitch: 0.9, rate: 0.95, volume: 0.8 },
} as unknown as AgentProfileData;

const IDLE_SIGNALS: AgentSignals = { trust_delta: 0, load: 0, working_state: 'idle', tier3_alert: false };

const DSL: AvatarDSLDict = {
  body: { type: 'average', height_cm: 170 },
  hair: { style: 'short', color_hsl: [0, 0, 30] },
  face: { warmth: 0.5, jaw: 'neutral', eyes: 'almond' },
  outfit: { style: 'uniform', primary_color: '#2a4a6a', accents: [] },
  expression_resting: 'neutral',
  notes: '',
};

function crew(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active', confidence: 1, trust: 0.5,
    tier: 'domain', isCrew: true, position: [0, 0, 0] as [number, number, number], department: '',
  } as Agent;
}

function seedAgents(list: Agent[]): void {
  useStore.setState({ agents: new Map(list.map((a) => [a.id, a])), chatThreads: new Map(), threadIdByAgent: new Map() });
}

/** What the work tab draws from. It reads the templates on mount (BF-1208), and the answer here carries none. */
function seedWork(): void {
  useStore.setState({ workItems: [], workBookings: [], bookableResources: [], agents: new Map(), scheduledTasks: [], workTemplates: [] });
}

/** The avatar window's parent in the middle of a revision: once the request is made it installs a new proposal and raises the iteration, as `AgentProfilePanel` does. */
function RevisingParent(): ReactElement {
  const [iteration, setIteration] = useState(2);
  const [dsl, setDsl] = useState<AvatarDSLDict>(DSL);
  return (
    <CrewAvatarPopout
      agentId="agent-007"
      appearance={null}
      departmentColor="#d0a030"
      agentSignals={IDLE_SIGNALS}
      onClose={() => {}}
      proposedDsl={dsl}
      iteration={iteration}
      maxIterations={3}
      onRequestRevision={async () => {
        setIteration(3);
        setDsl({ ...DSL, notes: 'A second design.' });
      }}
    />
  );
}

/** The avatar window's parent when the Captain approves: it clears the proposal, as `AgentProfilePanel` does once the save succeeds, and the window stays mounted. */
function ApprovingParent(): ReactElement {
  const [dsl, setDsl] = useState<AvatarDSLDict | null>(DSL);
  return (
    <CrewAvatarPopout
      agentId="agent-007"
      appearance={null}
      departmentColor="#d0a030"
      agentSignals={IDLE_SIGNALS}
      onClose={() => {}}
      proposedDsl={dsl}
      iteration={2}
      maxIterations={3}
      onApproveDsl={async () => setDsl(null)}
    />
  );
}

/** Raises the iteration `CappedParent` passes down: a proposal update that the note's own submit did not make. */
let raiseIteration: (iteration: number) => void = () => {};

/** The avatar window's parent while a late proposal update brings the iteration up to the cap. */
function CappedParent(): ReactElement {
  const [iteration, setIteration] = useState(2);
  raiseIteration = setIteration;
  return (
    <CrewAvatarPopout
      agentId="agent-007"
      appearance={null}
      departmentColor="#d0a030"
      agentSignals={IDLE_SIGNALS}
      onClose={() => {}}
      proposedDsl={DSL}
      iteration={iteration}
      maxIterations={3}
    />
  );
}

/** A room with no `is_default`, and the Captain's 1:1 home DM: the add control opens the inline picker in the first and New Chat in the second. */
const ROOM: AD791aChatThreadView = {
  id: 't-room', title: 'Room', participants: ['captain', 'a1', 'a2'], created_at: 0, last_active_at: 0,
};
const HOME_DM: AD791aChatThreadView = {
  id: 't-home', title: 'Home', participants: ['captain', 'a1'], created_at: 0, last_active_at: 0, metadata: { is_default: true },
};

function seedRoomAndHomeDm(): void {
  seedAgents([crew('a1', 'Vex'), crew('a2', 'Lume'), crew('a3', 'Rix')]);
  useStore.setState({ chatThreads: new Map([[ROOM.id, ROOM], [HOME_DM.id, HOME_DM]]) });
}

/** The real conversation tab on a thread, once what it reads on mount is answered empty: no history and no stored voice. */
async function mountChatTab(agentId: string, threadId: string): Promise<RenderResult> {
  // jsdom has no scrollIntoView, which the tab calls.
  if (!Element.prototype.scrollIntoView) Element.prototype.scrollIntoView = vi.fn();
  vi.stubGlobal('fetch', vi.fn(async (url: RequestInfo | URL) => {
    const path = String(url);
    const body = path.endsWith('/chat/history') ? { memories: [] }
      : path.endsWith('/profile') ? { voiceProfile: null }
      : { work_items: [], count: 0 };
    return { ok: true, status: 200, json: async () => body };
  }));
  const view = render(<ProfileChatTab agentId={agentId} threadId={threadId} />);
  await waitFor(() => expect(fetch).toHaveBeenCalled());
  return view;
}

/** What NewChatModal.test.tsx asserts of a seeded host: the locked chip, not the removable one. */
function expectSeededWith(hostId: string): void {
  expect(screen.getByTestId(`new-chat-seed-${hostId}`)).toBeInTheDocument();
  expect(screen.queryByTestId(`new-chat-selected-${hostId}`)).toBeNull();
}

beforeEach(() => {
  // The work tab reads its agent's work on mount and the voice tab asks for a proposal: every request is answered empty or with the proposal.
  vi.stubGlobal('fetch', vi.fn(async (url: RequestInfo | URL) => ({
    ok: true,
    status: 200,
    json: async () => (String(url).endsWith('/voice-profile/propose') ? PROPOSAL_BODY : { work_items: [], count: 0 }),
  })));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
});

describe('the inner layers of the quarters return focus to their opener (AD-1308 S3a)', () => {
  it('create task', async () => {
    const user = userEvent.setup();
    seedWork();
    render(<ProfileWorkTab agentId="agent-1" />);
    const clicked = screen.getByRole('button', { name: '+ Create Task' });
    await user.click(clicked);
    // Premise: the form holds focus, and the button that opened it left with it.
    expect(screen.getByPlaceholderText('Task title...')).toHaveFocus();
    expect(clicked.isConnected).toBe(false);

    await user.keyboard('{Escape}');

    expect(screen.queryByPlaceholderText('Task title...')).toBeNull();
    const live = screen.getByRole('button', { name: '+ Create Task' });
    expect(live).not.toBe(clicked);
    expect(live).toHaveFocus();
  });

  it('template picker', async () => {
    const user = userEvent.setup();
    seedWork();
    render(<ProfileWorkTab agentId="agent-1" />);
    const opener = screen.getByRole('button', { name: 'From Template' });
    await user.click(opener);
    const cancel = screen.getByRole('button', { name: 'Cancel' });
    cancel.focus();
    // Premise: focus is on a control that leaves with the picker.
    expect(cancel).toHaveFocus();

    await user.click(cancel);

    expect(screen.queryByRole('button', { name: 'Cancel' })).toBeNull();
    // The opener stays mounted while the picker is open: the same element gets focus back.
    expect(opener.isConnected).toBe(true);
    expect(opener).toHaveFocus();
  });

  it('voice revision note', async () => {
    const user = userEvent.setup();
    useStore.setState({ wardRoomDmChannels: [], refreshWardRoomDmChannels: () => {}, activeGame: null, challengeAgent: async () => {} });
    render(<ProfileInfoTab profileData={PROFILE_DATA} agent={VOICE_AGENT} />);
    await user.click(screen.getByLabelText('Propose voice'));
    await screen.findByRole('region', { name: /voice proposal preview/i });
    const opener = screen.getByLabelText('Request voice revisions');
    await user.click(opener);
    const note = screen.getByLabelText('Captain revision note');
    await user.click(note);
    expect(note).toHaveFocus();

    await user.keyboard('{Escape}');

    expect(screen.queryByLabelText('Captain revision note')).toBeNull();
    expect(opener.isConnected).toBe(true);
    expect(opener).toHaveFocus();
  });

  it('avatar editor', async () => {
    const user = userEvent.setup();
    render(
      <CrewAvatarPopout
        agentId="agent-bones"
        appearance={{ vrm_url: '', expression_overrides: {}, color_palette_hint: '', dsl: null }}
        departmentColor="#6090f0"
        agentSignals={IDLE_SIGNALS}
        onClose={() => {}}
      />,
    );
    const opener = screen.getByTestId('avatar-edit-toggle');
    await user.click(opener);
    const cancel = screen.getByTestId('editor-cancel');
    cancel.focus();
    expect(cancel).toHaveFocus();

    await user.click(cancel);

    expect(screen.queryByTestId('crew-avatar-editor')).toBeNull();
    expect(opener.isConnected).toBe(true);
    expect(opener).toHaveFocus();
  });

  it('avatar revision note', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(
      <CrewAvatarPopout
        agentId="agent-007"
        appearance={null}
        departmentColor="#d0a030"
        agentSignals={IDLE_SIGNALS}
        onClose={onClose}
        proposedDsl={DSL}
        iteration={1}
        maxIterations={3}
      />,
    );
    const opener = screen.getByTestId('request-revision-btn');
    await user.click(opener);
    const note = screen.getByTestId('revision-note');
    await user.click(note);
    expect(note).toHaveFocus();

    await user.keyboard('{Escape}');

    // The note took the Escape: the avatar window stays.
    expect(screen.queryByTestId('revision-textarea-wrap')).toBeNull();
    expect(onClose).not.toHaveBeenCalled();
    expect(opener.isConnected).toBe(true);
    expect(opener).toHaveFocus();
  });

  it('New Chat from an empty room', async () => {
    const user = userEvent.setup();
    seedAgents([crew('a1', 'Vex'), crew('a2', 'Lume')]);
    render(<EmptyChatAddPeople agentId="a1" />);
    const opener = screen.getByTestId('empty-chat-add-people');
    await user.click(opener);
    // Premise: focus is inside New Chat (its picker takes it when it opens), so closing the layer removes the focused control.
    expect(screen.getByTestId('new-chat-modal').contains(document.activeElement)).toBe(true);

    await user.keyboard('{Escape}');

    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(opener.isConnected).toBe(true);
    expect(opener).toHaveFocus();
  });

  it('New Chat from the group header', async () => {
    const user = userEvent.setup();
    seedAgents([crew('a1', 'Vex'), crew('a2', 'Lume')]);
    // The Captain's 1:1 home DM: its add control opens New Chat seeded with the host (any other room opens the inline picker).
    const thread: AD791aChatThreadView = {
      id: 't1', title: 'Room', participants: ['captain', 'a1'], created_at: 0, last_active_at: 0, metadata: { is_default: true },
    };
    useStore.setState({ chatThreads: new Map([[thread.id, thread]]) });
    render(<GroupChatHeader threadId="t1" />);
    const opener = screen.getByTestId('add-participant-button');
    await user.click(opener);
    expect(screen.getByTestId('new-chat-modal').contains(document.activeElement)).toBe(true);

    await user.keyboard('{Escape}');

    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(opener.isConnected).toBe(true);
    expect(opener).toHaveFocus();
  });

  it('add-participant popover', async () => {
    const user = userEvent.setup();
    seedAgents([crew('a1', 'Vex'), crew('a2', 'Lume'), crew('a3', 'Rix')]);
    // No `is_default`: any room but the Captain's 1:1 home DM, whose add control opens the inline picker.
    const thread: AD791aChatThreadView = {
      id: 't2', title: 'Room', participants: ['captain', 'a1', 'a2'], created_at: 0, last_active_at: 0,
    };
    useStore.setState({ chatThreads: new Map([[thread.id, thread]]) });
    render(<GroupChatHeader threadId="t2" />);
    const opener = screen.getByTestId('add-participant-button');
    await user.click(opener);
    // Premise: the picker's input took focus when it opened.
    expect(screen.getByTestId('add-participant-filter')).toHaveFocus();

    await user.keyboard('{Escape}');

    expect(screen.queryByTestId('add-participant-popover')).toBeNull();
    expect(opener.isConnected).toBe(true);
    expect(opener).toHaveFocus();
  });

  it('avatar editor closed after a proposal arrives', async () => {
    const user = userEvent.setup();
    const avatar = (proposedDsl: AvatarDSLDict | null) => (
      <CrewAvatarPopout
        agentId="agent-bones"
        appearance={{ vrm_url: '', expression_overrides: {}, color_palette_hint: '', dsl: null }}
        departmentColor="#6090f0"
        agentSignals={IDLE_SIGNALS}
        onClose={() => {}}
        proposedDsl={proposedDsl}
        iteration={1}
        maxIterations={3}
      />
    );
    const { rerender } = render(avatar(null));
    const opener = screen.getByTestId('avatar-edit-toggle');
    expect(opener).toBeEnabled();
    await user.click(opener);
    const cancel = screen.getByTestId('editor-cancel');
    cancel.focus();
    expect(cancel).toHaveFocus();

    // A "Design avatar" proposal arrives while the editor is open: the toggle is disabled for as long as it stays.
    rerender(avatar(DSL));
    expect(opener).toBeDisabled();
    expect(screen.getByTestId('approval-bar')).toBeInTheDocument();
    expect(screen.getByTestId('crew-avatar-editor')).toBeInTheDocument();

    await user.click(cancel);

    expect(screen.queryByTestId('crew-avatar-editor')).toBeNull();
    expect(opener.isConnected).toBe(true);
    expect(screen.getByRole('dialog', { name: /^Avatar — / })).toHaveFocus();
  });

  it('avatar revision note after the final allowed revision', async () => {
    const user = userEvent.setup();
    render(<RevisingParent />);
    const opener = screen.getByTestId('request-revision-btn');
    expect(opener).toBeEnabled();
    await user.click(opener);
    const note = screen.getByTestId('revision-note');
    await user.type(note, 'a shorter fringe');
    expect(note).toHaveFocus();

    // The window closes the note after it has awaited the request, and by then the parent has raised the iteration to the cap:
    // the note is gone and the toggle is disabled. The act settles that await.
    await act(async () => { fireEvent.click(screen.getByTestId('submit-revision-btn')); });

    expect(screen.queryByTestId('revision-textarea-wrap')).toBeNull();
    expect(opener.isConnected).toBe(true);
    expect(opener).toBeDisabled();
    expect(screen.getByRole('dialog', { name: /^Avatar — / })).toHaveFocus();
  });

  it('avatar revision note removed by Approve', async () => {
    const user = userEvent.setup();
    render(<ApprovingParent />);
    const avatar = screen.getByRole('dialog', { name: /^Avatar — / });
    await user.click(screen.getByTestId('request-revision-btn'));
    const note = screen.getByTestId('revision-note');
    await user.type(note, 'a shorter fringe');
    // Premise: the note is open and holds focus.
    expect(screen.getByTestId('revision-textarea-wrap')).toBeInTheDocument();
    expect(note).toHaveFocus();
    const approve = screen.getByTestId('approve-dsl-btn');

    // The click focuses Approve; the parent then clears the proposal, and the bar, the note, Approve and the revision toggle all leave
    // in that commit while the window stays. Approve does not clear the revision flag: the note is gone, not closed by its own flag.
    await user.click(approve);

    expect(screen.queryByTestId('approval-bar')).toBeNull();
    expect(screen.queryByTestId('revision-textarea-wrap')).toBeNull();
    expect(approve.isConnected).toBe(false);
    expect(avatar.isConnected).toBe(true);
    expect(avatar).toHaveFocus();
  });

  it('avatar revision note removed by a proposal that reaches the cap', async () => {
    const user = userEvent.setup();
    render(<CappedParent />);
    const opener = screen.getByTestId('request-revision-btn');
    await user.click(opener);
    const note = screen.getByTestId('revision-note');
    await user.type(note, 'a shorter fringe');
    // Premise: the note is open and holds focus.
    expect(screen.getByTestId('revision-textarea-wrap')).toBeInTheDocument();
    expect(note).toHaveFocus();

    // A proposal update that the note's own submit did not make brings the iteration to the cap while focus is in the note.
    act(() => raiseIteration(3));

    // The proposal stays, so the note left because of the cap; the toggle is disabled for as long as it stays.
    expect(screen.getByTestId('approval-bar')).toBeInTheDocument();
    expect(screen.queryByTestId('revision-textarea-wrap')).toBeNull();
    expect(opener.isConnected).toBe(true);
    expect(opener).toBeDisabled();
    expect(screen.getByRole('dialog', { name: /^Avatar — / })).toHaveFocus();
  });

  it('the room opens on its composer when a room change closes the add-participant popover', async () => {
    const user = userEvent.setup();
    seedRoomAndHomeDm();
    const view = await mountChatTab('a1', ROOM.id);
    // Premises: the header is mounted, and the add control opened the inline picker, whose input took focus.
    expect(screen.getByTestId('group-chat-header')).toBeInTheDocument();
    await user.click(screen.getByTestId('add-participant-button'));
    expect(screen.getByTestId('add-participant-popover')).toBeInTheDocument();
    expect(screen.getByTestId('add-participant-filter')).toHaveFocus();

    // The active thread changes to the Captain's 1:1 home DM, where the same control opens New Chat: the header is keyed by its
    // room, so the old one goes with its picker, and the room-entry focus finds focus on the body.
    view.rerender(<ProfileChatTab agentId="a1" threadId={HOME_DM.id} />);

    expect(screen.queryByTestId('add-participant-popover')).toBeNull();
    expect(screen.getByTestId('group-chat-header')).toBeInTheDocument();
    expect(screen.getByPlaceholderText('Message...')).toHaveFocus();
  });

  it('a seeded New Chat closes with its room and reopens seeded with the new room\'s host', async () => {
    const user = userEvent.setup();
    const homeA: AD791aChatThreadView = {
      id: 't-home-a', title: 'Home A', participants: ['captain', 'a1'], created_at: 0, last_active_at: 0, metadata: { is_default: true },
    };
    const homeB: AD791aChatThreadView = {
      id: 't-home-b', title: 'Home B', participants: ['captain', 'b1'], created_at: 0, last_active_at: 0, metadata: { is_default: true },
    };
    seedAgents([crew('a1', 'Vex'), crew('b1', 'Rix'), crew('a3', 'Lume')]);
    useStore.setState({ chatThreads: new Map([[homeA.id, homeA], [homeB.id, homeB]]) });
    const view = await mountChatTab('a1', homeA.id);
    await user.click(screen.getByTestId('add-participant-button'));
    // Premises: New Chat is open on A's room, holds focus, and is seeded with A's host.
    expect(screen.getByTestId('new-chat-modal').contains(document.activeElement)).toBe(true);
    expectSeededWith('a1');

    // The active thread changes to another home DM: the same kind of room with another host, so only its key tells the two
    // headers apart. New Chat goes with the room it was opened in.
    view.rerender(<ProfileChatTab agentId="b1" threadId={homeB.id} />);

    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(screen.getByPlaceholderText('Message...')).toHaveFocus();
    await user.click(screen.getByTestId('add-participant-button'));
    expectSeededWith('b1');
    expect(screen.queryByTestId('new-chat-seed-a1')).toBeNull();
    expect(screen.queryByTestId('new-chat-selected-a1')).toBeNull();
  });

  it('template picker closed while the create form is open returns focus to the form', async () => {
    const user = userEvent.setup();
    seedWork();
    render(<ProfileWorkTab agentId="agent-1" />);
    await user.click(screen.getByRole('button', { name: 'From Template' }));
    // Premise: the picker is open, with its own Cancel.
    expect(screen.getAllByRole('button', { name: 'Cancel' })).toHaveLength(1);
    await user.click(screen.getByRole('button', { name: '+ Create Task' }));
    // Premises: the form is open beside the picker, and the picker's opener left with the buttons the form replaced.
    expect(screen.getByPlaceholderText('Task title...')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'From Template' })).toBeNull();
    const cancels = screen.getAllByRole('button', { name: 'Cancel' });
    expect(cancels).toHaveLength(2);
    // The form comes first on the page, so the picker's Cancel is the second.
    const pickerCancel = cancels[1];
    pickerCancel.focus();
    expect(pickerCancel).toHaveFocus();

    await user.click(pickerCancel);

    expect(screen.getAllByRole('button', { name: 'Cancel' })).toHaveLength(1);
    expect(pickerCancel.isConnected).toBe(false);
    expect(screen.getByPlaceholderText('Task title...')).toHaveFocus();
  });
});
