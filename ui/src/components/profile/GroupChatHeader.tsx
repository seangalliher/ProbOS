// AD-917: in-chat group controls — editable room title (rename), a participant
// avatar strip, and an add-participant @-picker. Drives the AD-913/914 thread
// endpoints via threadApi; renders nothing until a thread exists. Adding the
// 2nd crew participant is what turns a 1:1 into a group (see ProfileChatTab's
// send-routing branch). HXI #3 — inline-SVG glyphs only (UserPlus / Close),
// amber/dim palette, no emoji.
import { useEffect, useRef, useState, type ReactElement } from 'react';
import { useStore, type AD791aChatThreadView } from '../../store/useStore';
import type { Agent } from '../../store/types';
import { AgentAvatarBadge } from '../AgentAvatarBadge';
import { UserPlus, Close } from '../icons/Glyphs';
import { patchThread, addParticipant, removeParticipant, setMeetingActive, appendMessage } from '../sidebar/threadApi';
import { AddParticipantPopover } from './AddParticipantPopover';
import { chatDisplayName } from '../chats/chatFilters';
// AD-937: on a 1:1 (<=1 crew) the add control opens the seeded picker instead
// of the inline mutate path, so converting a 1:1 mints a SEPARATE group thread.
import { NewChatModal } from '../chats/NewChatModal';
import { useFocusReturnOnClose } from '../ui/overlay';

/** BF-1212 (#2034 F501): what the header says of a press that the vessel did not confirm. Each names the button as it is then. */
const UNCONFIRMED = {
  start: 'The vessel did not confirm the call. Press Start call to try again.',
  end: 'The vessel did not confirm the end of the call. Press End call to try again.',
} as const;

/** BF-1219 (#2034 F517, F518): what the header says of another write that the vessel did not confirm. */
interface FailedWrite {
  text: string;
  /** Whether the header shows what he asked for when this is checked: after a failure, and when the thread or the crew list changes. */
  shown: () => boolean;
}
/** The header does not read the chat's lines, so it cannot see that this one has come. */
const LOST_LINE: FailedWrite = { text: 'The vessel did not confirm the "Meeting ended" line.', shown: () => false };

interface GroupChatHeaderProps {
  threadId: string;
  /** BF-1027 (#1961, review round 1): called when this header has started the call, after the server answered
   *  and before the store shows it live, so the view can take the call for this tab, as the 1:1 Start does. */
  onCallStarted?: (threadId: string) => void;
}

export function GroupChatHeader({ threadId, onCallStarted }: GroupChatHeaderProps): ReactElement | null {
  const thread = useStore((s) => s.chatThreads.get(threadId));
  const agents = useStore((s) => s.agents);
  const setChatThread = useStore((s) => s.setChatThread);
  // AD-984a: meeting-mode chat visibility (default ON). The in-call toggle below
  // hides/shows the transcript so the Captain can make a meeting avatars+voice
  // only; ProfileChatTab gates the message-list on this flag while meetingActive.
  const meetingChatVisible = useStore((s) => s.meetingChatVisible);
  const setMeetingChatVisible = useStore((s) => s.setMeetingChatVisible);

  // BF-1240 (#2034 F526): the name that the title editor opened with. A commit or Escape sets it back to null.
  const [editing, setEditing] = useState<string | null>(null);
  const [titleDraft, setTitleDraft] = useState('');
  const [pickerOpen, setPickerOpen] = useState(false);
  // AD-937: seeded-picker overlay for the 1:1 -> group non-destructive convert.
  const [convertOpen, setConvertOpen] = useState(false);
  // AD-1308 S3a (S3a-D6): closing the seeded New Chat puts focus back on the add control that opened it.
  const addRef = useRef<HTMLButtonElement>(null);
  useFocusReturnOnClose(convertOpen, () => addRef.current);
  // The inline picker that the same control opens in every other room returns focus to it too. The two never render together.
  useFocusReturnOnClose(pickerOpen, () => addRef.current);
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  // AD-920: meeting-mode flag (persisted on the shared thread). The toggle
  // flips metadata.meeting_active via the scoped set_meeting_active writer.
  const meetingActive = !!thread?.metadata?.meeting_active;
  // BF-1212 (#2034 F501): the last press that the vessel did not confirm. Cleared, not hidden, at the next press and when the
  // call reaches the state that the press asked for, by any cause, so that it does not come back later. A change away from that
  // state keeps it: an answer that puts the old flag back also sets the note, and this effect runs after both.
  // PC keys this header by its thread, so the note belongs to one chat.
  const [unconfirmed, setUnconfirmed] = useState<keyof typeof UNCONFIRMED | null>(null);
  useEffect(() => { setUnconfirmed((note) => ((note === 'start') === meetingActive ? null : note)); }, [meetingActive]);
  // BF-1219 (#2034 F517, F518): the last rename, add, remove or "Meeting ended" line that the vessel did not confirm. Cleared, not
  // hidden, at the next rename, add or remove that is sent, and when the header comes to show what it asked for. The name on screen
  // follows the crew list too, so this effect does as well. The line's note also goes at the next call press. Its own slot, so that
  // the press itself does not clear a name that he typed; a line, or another write still waiting, can replace it when it fails.
  const [failed, setFailed] = useState<FailedWrite | null>(null);
  useEffect(() => { setFailed((note) => (note?.shown() ? null : note)); }, [thread, agents]);

  // Empty/cold-start: no thread yet -> render nothing (HXI: the control bar
  // appears only once a thread exists).
  if (!thread) return null;

  const participants = thread.participants ?? [];
  // Resolve each id to its agent, excluding the Captain and any non-crew /
  // unknown id (only crew get an avatar in the strip).
  const crewParticipants = participants
    .filter((id) => id !== 'captain')
    .map((id) => ({ id, agent: agents.get(id) }))
    .filter((p): p is { id: string; agent: Agent } => !!p.agent && p.agent.isCrew);

  // AD-969: the add-control's branch key. ONLY the Captain's 1:1 home DM
  // (metadata.is_default) mints a SEPARATE group thread when adding a peer (the
  // AD-937 non-destructive convert that keeps the pristine 1:1). EVERY other
  // room — a group OR an agent-created room — adds the participant IN PLACE
  // (the Teams behavior). Keying on is_default (not crew count) fixes the
  // Captain-reported bug where adding a member to an agent-created room minted
  // a brand-new chat instead of joining the existing one.
  const isDefaultOneOnOne = !!(thread.metadata as { is_default?: unknown } | undefined)?.is_default;

  // AD-984b: enter title-edit mode (seed the draft from the current display
  // name). Extracted so the click handler and the keyboard (Enter/Space)
  // handler open the editor from one place.
  const beginEdit = () => {
    const name = chatDisplayName(thread, agents);
    setTitleDraft(name);
    setEditing(name);
  };

  // BF-1219: a rename, an add or a remove. One that is not confirmed says so, unless the header already shows what it asked for.
  async function save(write: Promise<AD791aChatThreadView | null>, note: FailedWrite): Promise<void> {
    setFailed(null);
    const updated = await write;
    if (updated) setChatThread(updated);
    else if (!note.shown()) setFailed(note);
  }

  function nameOf(agentId: string): string {
    const callsign = agents.get(agentId)?.callsign;
    return callsign ? callsign : agentId;
  }

  // No members while the store does not hold the chat: a remove then counts as shown, and its note can be lost.
  const membersNow = (): string[] => useStore.getState().chatThreads.get(threadId)?.participants ?? [];

  async function commitTitle() {
    const next = titleDraft.trim();
    setEditing(null);
    // No PATCH for an empty title, or for the name that the editor opened with (BF-1240). Not the stored title: the name on
    // screen can differ from it, and sending a name that he did not change can lock it. Spaces around a name do not count.
    if (!next || next === editing?.trim()) return;
    // ``title_locked`` routes through set_title(lock=True) so first-turn
    // auto-naming skips this thread after a manual rename.
    await save(patchThread(threadId, { title: next, title_locked: true }), {
      // Include the submitted name because sending closes the editor.
      text: `The vessel did not confirm the new name "${next}".`,
      // The name on screen, not the stored title. A locked title with text is shown as it is. Otherwise the header shows the
      // nonempty callsigns that the page has for the chat's crew; if there are none, the trimmed stored title, then `Chat`.
      shown: () => {
        const { chatThreads, agents: crew } = useStore.getState();
        const now = chatThreads.get(threadId);
        return !!now && chatDisplayName(now, crew) === next;
      },
    });
  }

  async function handleAdd(agentId: string) {
    await save(addParticipant(threadId, agentId), {
      text: `The vessel did not confirm adding ${nameOf(agentId)}.`,
      shown: () => membersNow().includes(agentId),
    });
    setPickerOpen(false);
  }

  async function handleRemove(agentId: string) {
    await save(removeParticipant(threadId, agentId), {
      text: `The vessel did not confirm removing ${nameOf(agentId)}.`,
      shown: () => !membersNow().includes(agentId),
    });
  }

  // AD-920: start/end meeting mode. Flips the persisted flag and reflects
  // the returned thread back into the store so the gallery mounts/unmounts.
  // AD-923: ending a meeting writes a deterministic end-of-meeting marker into
  // the thread transcript (the thread IS the transcript). The marker is
  // client-side + deterministic (no LLM, no backend change): role:'system'
  // reuses the existing append endpoint and skips the AD-914 role=="captain"
  // fan-out gate.
  // BF-1212 (#2034 F501): the marker follows an End that the vessel confirmed. AD-923 posted it first, so a failed End left
  // "Meeting ended" in the chat of a running meeting. BF-1219: a marker whose own post is not confirmed shows a note.
  async function handleToggleMeeting() {
    const wanted = !meetingActive;
    setUnconfirmed(null); // BF-1212: a new press
    setFailed((note) => (note === LOST_LINE ? null : note)); // BF-1219: that line belonged to the End before
    const updated = await setMeetingActive(threadId, wanted);
    const confirmed = !!updated && Boolean(updated.metadata?.meeting_active) === wanted;
    // BF-1027 (#1961, review round 1): starting the call here is the Captain choosing this tab to play it.
    if (confirmed && wanted) onCallStarted?.(threadId);
    if (updated) setChatThread(updated);
    if (!confirmed) {
      // The store can show what he asked for by now, as after another tab's notice: then there is nothing to try again.
      const live = Boolean(useStore.getState().chatThreads.get(threadId)?.metadata?.meeting_active);
      if (live !== wanted) setUnconfirmed(wanted ? 'start' : 'end');
      return; // no marker without a confirmed End
    }
    if (wanted) return;
    // The crew that was in the room at the press.
    const n = crewParticipants.length;
    const names = crewParticipants.map((p) => p.agent.callsign).join(', ');
    const marker = names
      ? `Meeting ended — ${n} participant${n === 1 ? '' : 's'}: ${names}.`
      : `Meeting ended — ${n} participants.`;
    const posted = await appendMessage(threadId, {
      author_id: 'system',
      role: 'system',
      body: marker,
      metadata: { meeting_end: true, participant_count: n },
    });
    // BF-1219 (#2034 F518): said, and not posted again: the vessel can have stored it, and another post could then double the line.
    if (!posted) setFailed(LOST_LINE);
  }

  return (
    <div
      data-testid="group-chat-header"
      style={{
        display: 'flex',
        alignItems: 'center',
        flexWrap: 'wrap',
        flexShrink: 0,
        minWidth: 0,
        gap: 8,
        padding: '6px 12px',
        borderBottom: '1px solid rgba(255,255,255,0.06)',
      }}
    >
      {/* Editable room title (click-to-edit; Enter/blur commits, Esc cancels) */}
      {editing !== null ? (
        <input
          data-testid="group-chat-title-input"
          autoFocus
          value={titleDraft}
          onChange={(e) => setTitleDraft(e.target.value)}
          onBlur={() => { void commitTitle(); }}
          onKeyDown={(e) => {
            if (e.key === 'Enter') { e.preventDefault(); void commitTitle(); }
            else if (e.key === 'Escape') { e.preventDefault(); setEditing(null); }
          }}
          style={{
            flex: 1,
            minWidth: 0,
            background: 'transparent',
            border: '1px solid rgba(240,176,96,0.3)',
            borderRadius: 4,
            color: '#e0dcd4',
            fontSize: 13,
            padding: '2px 6px',
            outline: 'none',
          }}
        />
      ) : (
        <span
          data-testid="group-chat-title"
          role="button"
          tabIndex={0}
          aria-label="Rename room"
          onClick={beginEdit}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); beginEdit(); }
          }}
          title="Rename room"
          style={{
            flex: '1 1 120px',
            minWidth: 0,
            color: '#e0dcd4',
            fontSize: 13,
            fontWeight: 600,
            cursor: 'pointer',
            maxHeight: '3em',
            overflowY: 'auto',
            overflowWrap: 'anywhere',
            whiteSpace: 'normal',
          }}
        >
          {chatDisplayName(thread, agents)}
        </span>
      )}

      {/* Participant avatar strip (crew only; hover reveals remove-x) */}
      <div
        data-testid="participant-strip"
        style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', minWidth: 0, maxWidth: '100%', maxHeight: 64, overflowY: 'auto', padding: 4, gap: 4 }}
      >
        {crewParticipants.map(({ id, agent }) => {
          const dept = (agent as Agent & { department?: string }).department ?? '';
          return (
            <span
              key={id}
              role="group"
              aria-label={`Participant ${agent.callsign}`}
              tabIndex={0}
              onMouseEnter={() => setHoveredId(id)}
              onMouseLeave={() => setHoveredId((h) => (h === id ? null : h))}
              onFocus={() => setHoveredId(id)}
              onBlur={event => {
                if (!event.currentTarget.contains(event.relatedTarget)) setHoveredId(current => current === id ? null : current);
              }}
              onTouchStart={() => setHoveredId(id)}
              style={{ position: 'relative', display: 'inline-flex', alignItems: 'center' }}
            >
              <AgentAvatarBadge
                agentId={id}
                callsign={agent.callsign}
                department={dept}
                size={24}
              />
              {hoveredId === id && (
                <button
                  type="button"
                  data-testid={`remove-participant-${id}`}
                  aria-label={`remove ${agent.callsign}`}
                  onClick={() => { void handleRemove(id); }}
                  style={{
                    position: 'absolute',
                    top: -4,
                    right: -4,
                    background: '#12121a',
                    border: 'none',
                    borderRadius: '50%',
                    color: '#666680',
                    cursor: 'pointer',
                    padding: 0,
                    lineHeight: 0,
                    display: 'inline-flex',
                  }}
                >
                  <Close size={10} />
                </button>
              )}
            </span>
          );
        })}
      </div>

      {/* AD-920 / AD-954: Start/End Call toggle. Promotes the group chat to a
          live video call (metadata.meeting_active) so ProfileChatTab mounts the
          AD-947 face-framed avatar gallery — the Teams-style "turn the chat
          into a call" step. Local inline video glyph (HXI #3 —
          no emoji, no Glyphs.tsx export so the Glyphs.test.tsx count is
          untouched). AD-1058: shown for GROUPS (>=2 crew); a 1:1 uses the
          Teams-style CallMenu at the top of ProfileChatTab instead. */}
      {crewParticipants.length >= 2 && (
        <button
          type="button"
          data-testid="meeting-toggle"
          aria-label={meetingActive ? 'End call' : 'Start call'}
          aria-pressed={meetingActive}
          title={meetingActive ? 'End call' : 'Start call'}
          onClick={() => { void handleToggleMeeting(); }}
          style={{
            background: 'none', border: 'none', cursor: 'pointer',
            color: meetingActive ? '#f0b060' : '#666680',
            display: 'inline-flex', alignItems: 'center', padding: 2,
          }}
        >
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none"
               stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"
               strokeLinejoin="round">
            <rect x="1.5" y="4" width="9" height="8" rx="1.5" />
            <path d="M10.5 7 L14.5 5 V11 L10.5 9 Z" />
          </svg>
        </button>
      )}

      {/* AD-984a: in-call chat-visibility toggle. A meeting is one conversation
          viewed by voice; this lets the Captain hide the text transcript so the
          avatars + voice are the whole surface (the message-list is gated on
          this flag in ProfileChatTab while meetingActive; the conversation,
          persistence, and BF-621 voice reveal are unaffected). Shown only while
          a meeting is active. Local inline speech-bubble stroke-SVG (HXI #3 — no
          emoji, no Glyphs.tsx export; amber when the chat is shown, dim with a
          slash when hidden). */}
      {meetingActive && (
        <button
          type="button"
          data-testid="chat-visibility-toggle"
          aria-label={meetingChatVisible ? 'Hide chat' : 'Show chat'}
          aria-pressed={meetingChatVisible}
          title={meetingChatVisible ? 'Hide chat' : 'Show chat'}
          onClick={() => setMeetingChatVisible(!meetingChatVisible)}
          style={{
            background: 'none', border: 'none', cursor: 'pointer',
            color: meetingChatVisible ? '#f0b060' : '#666680',
            display: 'inline-flex', alignItems: 'center', padding: 2,
          }}
        >
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none"
               stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"
               strokeLinejoin="round">
            <path d="M2 4.5 A1.5 1.5 0 0 1 3.5 3 H12.5 A1.5 1.5 0 0 1 14 4.5 V9.5 A1.5 1.5 0 0 1 12.5 11 H6 L3 13.5 V11 H3.5 A1.5 1.5 0 0 1 2 9.5 Z" />
            {!meetingChatVisible && <path d="M1.5 1.5 L14.5 14.5" />}
          </svg>
        </button>
      )}

      {/* AD-937/AD-969: Add control branches on whether this is the Captain's
          1:1 HOME DM (metadata.is_default). On the 1:1 home DM it opens the
          AD-931 NewChatModal SEEDED with the host, so confirming with 2+ mints a
          SEPARATE group thread and the pristine 1:1 is never mutated. On EVERY
          other room — a group OR an agent-created room — it toggles the inline
          @-picker -> addParticipant (in-place mutation, matches Teams). */}
      <div style={{ position: 'relative' }}>
        <button
          type="button"
          data-testid="add-participant-button"
          ref={addRef}
          aria-label="add participant"
          onClick={() => {
            if (isDefaultOneOnOne) setConvertOpen(true);
            else setPickerOpen((o) => !o);
          }}
          style={{
            background: 'transparent',
            border: 'none',
            cursor: 'pointer',
            color: pickerOpen ? '#f0b060' : '#666680',
            padding: 4,
            display: 'inline-flex',
            alignItems: 'center',
          }}
        >
          <UserPlus size={14} />
        </button>
        {!isDefaultOneOnOne && pickerOpen && (
          <div style={{ position: 'absolute', top: '100%', right: 0 }}>
            <AddParticipantPopover
              existingParticipantIds={participants}
              onAdd={handleAdd}
              onClose={() => setPickerOpen(false)}
            />
          </div>
        )}
      </div>
      {/* AD-937: non-destructive 1:1 -> group convert (seeded picker overlay).
          Only the Captain's 1:1 home DM reaches this path (AD-969). */}
      {isDefaultOneOnOne && convertOpen && (
        <NewChatModal
          seedParticipantId={crewParticipants[0]?.id}
          onClose={() => setConvertOpen(false)}
        />
      )}
      {/* BF-1219: on a line of its own under the controls, so that none moves. A name has no length limit: it scrolls after three lines. */}
      {failed !== null && (
        <div
          role="alert" data-testid="group-write-note"
          style={{ flex: '0 0 100%', minWidth: 0, maxHeight: 42, overflowY: 'auto', color: '#e07060', fontSize: 11, lineHeight: '14px', overflowWrap: 'anywhere' }}
        >
          {failed.text}
        </div>
      )}
      {/* BF-1212: last, and on a line of its own, so that no control moves. */}
      {unconfirmed !== null && (
        <div
          role="alert" data-testid="group-call-note"
          style={{ flex: '0 0 100%', minWidth: 0, color: '#e07060', fontSize: 11, lineHeight: '14px', overflowWrap: 'anywhere' }}
        >
          {UNCONFIRMED[unconfirmed]}
        </div>
      )}
    </div>
  );
}
