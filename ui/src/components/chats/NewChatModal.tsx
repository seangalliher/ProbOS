/**
 * AD-931: "+ New chat" picker for the unified CHATS surface.
 *
 * Reuses the AD-917 `AddParticipantPopover` (crew filter, keyboard nav,
 * dedupe-by-callsign) as a multi-select surface: each `onAdd` accumulates into
 * a local `selected[]`, and the running selection is fed back as
 * `existingParticipantIds` so picked agents drop out of the list. On confirm
 * the flow BRANCHES ON SELECTION COUNT (AD-931 Decision C) to avoid minting a
 * duplicate/divergent 1:1 thread:
 *   - 1 agent  -> the shell's presenter (`navigate` in the full App) with
 *                 `{ kind: 'crew', agentId }` (NO `createThread`; the server-side
 *                 `get_or_create_default_for_agent` owns the 1:1 default thread).
 *   - 2+ agents -> `createThread({ title, participants })` then the shell's presenter
 *                 with `{ kind: 'room', hostId, threadId }` on the host
 *                 (first selected crew), verbatim AD-919 host pattern. Only while the
 *                 modal is still mounted: a Cancel during the creation leaves the new
 *                 thread hydrated and presents, collapses and closes nothing. The modal
 *                 announces the created thread through `announceThreadCreated`
 *                 (createdThreads.ts), in both paths. BF-1119: one creation at a time; if the
 *                 modal is still mounted when one fails, it keeps its selection and says why.
 *
 * Per HXI Design Principle #3: inline SVG glyphs only, amber `#f0b060`, no emoji.
 */
import { useEffect, useRef, useState, type ReactElement } from 'react';
import { useStore } from '../../store/useStore';
import { useDestinationPresenter } from '../../navigation/presenterContext';
import { AddParticipantPopover } from '../profile/AddParticipantPopover';
import { Close } from '../icons/Glyphs';
import { createThread, type CreateThreadFailure } from '../sidebar/threadApi';
import { Button } from '../ui/Button';
import { COLOR_ACTIVE, COLOR_INACTIVE } from './chatFilters';
import { announceThreadCreated } from './createdThreads';

/** BF-1119: the Captain's words for a creation that gave no thread. Only a refusal says the vessel turned it down. */
function createGroupNote({ failure, status }: CreateThreadFailure): string {
  if (failure === 'refused') return `The vessel refused to create the group (${status}).`;
  if (failure === 'no_answer') return 'Creating the group got no answer from the vessel. The group may still have been created.';
  return "The vessel's answer about the new group could not be read. The group may have been created.";
}

export function NewChatModal({ onClose, seedParticipantId }: { onClose: () => void; seedParticipantId?: string }): ReactElement {
  const agents = useStore((s) => s.agents);
  // AD-938: hydrate the created group into chatThreads so its header /
  // participants / meeting toggle show immediately and its transcript loads.
  const setChatThread = useStore((s) => s.setChatThread);
  const closeChats = useStore((s) => s.closeChats);
  // AD-1308 S3b: the presenter of the shell this modal is mounted in (navigate in the full App).
  const present = useDestinationPresenter();
  // AD-1308 S3b: false once this modal has unmounted; every mount unmounts it on close, so that is a Cancel.
  const live = useRef(true);
  useEffect(() => {
    live.current = true;
    return () => { live.current = false; };
  }, []);

  // AD-937: when seeded (the host of a 1:1 being converted to a group), the
  // host is the locked first participant — pre-populated and non-removable.
  const [selected, setSelected] = useState<string[]>(seedParticipantId ? [seedParticipantId] : []);
  // BF-1119: a group creation is running, and why the last one gave no group ('' when there is nothing to say).
  const [creating, setCreating] = useState(false);
  const [note, setNote] = useState('');

  function removeSelected(id: string): void {
    if (id === seedParticipantId) return; // AD-937: the seeded host is locked.
    setSelected((prev) => prev.filter((p) => p !== id));
  }

  async function onStart(): Promise<void> {
    if (selected.length === 0) return;

    // 1 agent -> open the existing 1:1 default thread (NO createThread).
    if (selected.length === 1) {
      void present({ kind: 'crew', agentId: selected[0] });
      closeChats();
      onClose();
      return;
    }

    // 2+ agents -> create a group, open the host (first selected crew).
    const callsigns = selected.map((id) => agents.get(id)?.callsign ?? id);
    const title = callsigns.join(', ') || 'New group chat';
    setNote('');
    setCreating(true);
    const thread = await createThread({ title, participants: selected });
    setCreating(false);
    if ('failure' in thread) {
      setNote(createGroupNote(thread));
      return;
    }
    // AD-938: hydrate the new group first so GroupChatHeader / MeetingView and
    // the thread-keyed transcript resolve the moment the host opens.
    setChatThread(thread);
    announceThreadCreated(thread);
    // AD-1308 S3b: Cancel closed this modal while the creation was pending. The thread exists and is hydrated, but the
    // Captain has moved on: opening it now would replace what they picked since.
    if (!live.current) return;
    // AD-937: open the NEW group via the override so it does NOT clobber the
    // host's threadIdByAgent 1:1 slot — the original 1:1 stays reachable.
    void present({ kind: 'room', hostId: selected[0], threadId: thread.id });
    closeChats();
    onClose();
  }

  return (
    <div
      data-testid="new-chat-modal"
      // AD-1308 S2a (S2-D6): an inner layer of the crew room; Escape closes New Chat, not the room.
      onKeyDown={(e) => { if (e.key === 'Escape' && !e.defaultPrevented) { e.preventDefault(); onClose(); } }}
      style={{
        position: 'absolute',
        inset: 0,
        zIndex: 40,
        display: 'flex',
        flexDirection: 'column',
        minWidth: 0,
        minHeight: 0,
        boxSizing: 'border-box',
        overflowY: 'auto',
        background: 'rgba(8, 8, 14, 0.97)',
        borderRadius: 8,
        padding: 14,
        fontFamily: "'JetBrains Mono', monospace",
        color: '#c0bab0',
      }}
    >
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12, flexShrink: 0, position: 'sticky', top: 0, zIndex: 1, background: '#08080e' }}>
        <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: 1.5, color: COLOR_ACTIVE }}>
          NEW CHAT
        </span>
        <div style={{ flex: 1 }} />
        <button
          type="button"
          data-testid="new-chat-cancel"
          onClick={onClose}
          style={{ cursor: 'pointer', color: COLOR_INACTIVE, display: 'inline-flex', background: 'transparent', border: 0, padding: 4 }}
          aria-label="Cancel new chat"
        >
          <Close size={14} />
        </button>
      </div>

      {/* Selected chips (click to remove -> drops back into the popover list).
          AD-937: the seeded host chip is locked (no remove control). */}
      {selected.length > 0 && (
        <div inert={creating} style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 10, flexShrink: 0, maxHeight: '30%', overflowY: 'auto' }}>
          {selected.map((id) => {
            const label = agents.get(id)?.callsign ?? id;
            const chipStyle = {
              display: 'inline-flex' as const,
              alignItems: 'center' as const,
              gap: 4,
              fontFamily: "'JetBrains Mono', monospace",
              fontSize: 11,
              fontWeight: 600,
              color: COLOR_ACTIVE,
              background: 'rgba(240, 176, 96, 0.08)',
              border: '1px solid rgba(240, 176, 96, 0.35)',
              borderRadius: 12,
              padding: '2px 10px',
            };
            // AD-937: locked seed host — non-removable (no onClick, no Close).
            if (id === seedParticipantId) {
              return (
                <span
                  key={id}
                  data-testid={`new-chat-seed-${id}`}
                  style={{ ...chipStyle, cursor: 'default' }}
                >
                  {label}
                </span>
              );
            }
            return (
              <button
                key={id}
                data-testid={`new-chat-selected-${id}`}
                onClick={() => removeSelected(id)}
                aria-label={`Remove ${label}`}
                style={{ ...chipStyle, cursor: 'pointer' }}
              >
                {label}
                <Close size={10} />
              </button>
            );
          })}
        </div>
      )}

      {/* Picker — AD-917 popover reused as a multi-select selection surface. */}
      <div inert={creating} style={{ position: 'relative', flex: 1, minHeight: 240 }}>
        <AddParticipantPopover
          existingParticipantIds={selected}
          onAdd={(id) => setSelected((prev) => [...prev, id])}
          onClose={onClose}
        />
      </div>

      {/* Actions */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 12, flexShrink: 0, position: 'sticky', bottom: 0, background: '#08080e' }}>
        <div role="status" data-testid="new-chat-status" style={{ flex: 1, minWidth: 0, fontSize: 11, color: COLOR_ACTIVE, overflowWrap: 'anywhere' }}>
          {note}
        </div>
        <Button
          data-testid="new-chat-start"
          onClick={() => void onStart()}
          disabled={selected.length < 1}
          pending={creating}
          style={{
            flexShrink: 0,
            lineHeight: 'normal',
            cursor: selected.length < 1 ? 'default' : 'pointer',
            fontFamily: "'JetBrains Mono', monospace",
            fontSize: 11,
            fontWeight: 700,
            letterSpacing: 1,
            color: selected.length < 1 ? COLOR_INACTIVE : '#0a0a12',
            background: selected.length < 1 ? 'rgba(240, 176, 96, 0.08)' : COLOR_ACTIVE,
            border: '1px solid rgba(240, 176, 96, 0.35)',
            borderRadius: 6,
            padding: '6px 14px',
            opacity: selected.length < 1 ? 0.5 : 1,
          }}
        >
          {creating ? 'Creating…' : 'Start chat'}
        </Button>
      </div>
    </div>
  );
}
