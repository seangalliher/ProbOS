import { useRef, useState } from 'react';
import { AgentMarkdown } from '../ui/AgentMarkdown';
import { useStore } from '../../store/useStore';
import type { ChatAttachment, WardRoomPost } from '../../store/types';
import { EndorsementButtons } from './WardRoomEndorsement';
import { KeptReplies, WardRoomPostItem } from './WardRoomPostItem';
import { timeAgo } from './timeAgo';
import { captureScreenShareFrame } from '../../hooks/useScreenShare';
import { denialNotice, policyDenialOf } from '../../chat/policyDenial';
import { jsonPost } from '../../utils/crewScopeFetch';
import { UnsentLine } from './UnsentLine';
import { handBack, lineUnder, postOutcome, refusalNotice, threadDraft } from './wardRoomRefusal';

// AD-730-1: file-picker attachments for WardRoom DM replies. Mirrors the
// ProfileChatTab pattern (same /api/agent/{id}/chat endpoint).
const ALLOWED_ATTACHMENT_MIMES = [
  'image/png', 'image/jpeg', 'image/webp', 'image/gif',
  'application/pdf', 'text/plain', 'text/markdown',
  'application/json', 'text/csv',
] as const;
const MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024;

// AD-574b: Resolve the target agent_id for the active DM thread.
// BF-721: the thread's OWN target wins. One DM channel holds many threads and
// may have several authors — the channel-level value is a single answer for the
// whole channel and routes some replies to the wrong agent. The backend derives
// the thread-level value from that thread's author_id, so prefer it and keep the
// channel-level value as the fallback (Captain-authored threads, and any thread
// whose author is no longer a registered agent).
// Returns null when not in a DM view, when the thread has no resolvable
// channel, or when the backend could not resolve the participant.
function resolveDmTargetAgentId(
  view: 'channels' | 'dms' | 'dm-detail',
  activeChannel: string | null,
  dmChannels: { channel: { id: string }; target_agent_id: string | null }[],
  threadTargetAgentId?: string | null
): string | null {
  if (view !== 'dm-detail') return null;
  if (threadTargetAgentId) return threadTargetAgentId;
  if (!activeChannel) return null;
  const entry = dmChannels.find(c => c.channel.id === activeChannel);
  return entry?.target_agent_id ?? null;
}

/** AD-612: Recursively flatten a post tree into chronological order. */
function flattenPosts(posts: WardRoomPost[]): WardRoomPost[] {
  const result: WardRoomPost[] = [];
  function collect(list: WardRoomPost[]) {
    for (const p of list) {
      result.push(p);
      if (p.children?.length) collect(p.children);
    }
  }
  collect(posts);
  result.sort((a, b) => a.created_at - b.created_at);
  return result;
}

export function WardRoomThreadDetail() {
  const detail = useStore(s => s.wardRoomThreadDetail);
  const activeThread = useStore(s => s.wardRoomActiveThread);
  const readFailed = useStore(s => s.wardRoomThreadReadFailed);
  const view = useStore(s => s.wardRoomView);
  const activeChannel = useStore(s => s.wardRoomActiveChannel);
  const dmChannels = useStore(s => s.wardRoomDmChannels);
  const dmPending = useStore(s => s.wardRoomDmPending);
  // BF-1143 (#2034 F279): what he typed and staged here, and the line about a failed send, are this thread's draft in the
  // store. They stay with the thread when he opens another one or closes this one.
  const owner = threadDraft(activeThread ?? '');
  const draft = useStore(s => s.composerDrafts.get(owner));
  const editDraft = useStore(s => s.updateComposerDraft);
  const replyText = draft?.text ?? '';
  const pendingAttachments = draft?.attachments ?? [];
  // An upload error belongs to the thread the file was picked in.
  const [attachError, setAttachError] = useState<{ threadId: string; text: string } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  // AD-744: explicit "Share screen to {agent}" state. ``shareInFlight``
  // blocks double-clicks during the getDisplayMedia + capture round-trip;
  // ``shareError`` surfaces a transient stroke-banner on failure (HXI #4).
  const [shareInFlight, setShareInFlight] = useState(false);
  const [shareError, setShareError] = useState<string | null>(null);


  if (!activeThread) return null;
  // BF-1142 (#2034): the stored thread can be the one he left, while this one is read or when its read failed. A composer
  // under it would post his words to a thread he does not see.
  if (!detail || detail.thread?.id !== activeThread) {
    return (
      <div
        role="status"
        data-testid="wardroom-thread-not-shown"
        style={{ padding: 16, color: '#8888a0', fontSize: 12, textAlign: 'center' as const }}
      >
        {readFailed ? 'This thread could not be read. Open it again to retry.' : 'Loading the thread…'}
      </div>
    );
  }

  const { thread, posts } = detail;
  const isDm = view === 'dm-detail';
  const flatPosts = isDm ? flattenPosts(posts) : null;
  // BF-721: thread-level target first, channel-level default as fallback.
  const targetAgentId = resolveDmTargetAgentId(
    view, activeChannel, dmChannels, thread.target_agent_id,
  );
  const isThinking = dmPending?.threadId === activeThread;
  // BF-812: an AD-698 refusal is shown on this line rather than posted, so nothing the policy refused reaches the thread by
  // any route. BF-1109 (#2034 F266): the line shows only while its thread is open.
  const line = draft?.error ?? null;
  const attachErrorHere = attachError?.threadId === activeThread ? attachError.text : null;
  const stageFile = (file: ChatAttachment) => editDraft(owner, current => ({
    ...current, attachments: [...current.attachments, file],
  }));
  // BF-1109: the strip's attachment chips and its upload and share errors show only in a DM with a resolvable target.
  const resolvableDm = Boolean(isDm && targetAgentId);

  // AD-574b: Synchronous DM reply via /api/agent/{id}/chat with dual-write to
  // Ward Room. Falls back to async post-only path when not a DM view, when
  // target agent cannot be resolved, or when the chat call fails.
  const submitReply = async () => {
    const text = (useStore.getState().composerDrafts.get(owner)?.text ?? '').trim();
    if (!text || isThinking) return;
    // BF-1143: the composer empties at once, and what the vessel does not take comes back to it (`handBack`).
    editDraft(owner, current => ({ ...current, text: '', error: null }));

    // BF-1109 (#2034 F266): the page's crew-scope token.
    const postCaptain = () => jsonPost(`/api/wardroom/threads/${activeThread}/posts`, {
      author_id: 'captain',
      body: text,
      author_callsign: 'Captain',
    });

    if (!isDm || !targetAgentId) {
      // Existing async path — proactive cycle responds.
      // BF-1143: a post that was not taken is named on its own thread, whichever thread he is in by then. A file staged in the
      // DM view stays staged, because a post carries none.
      const failed = await postOutcome(postCaptain);
      if (failed !== null) handBack(owner, { text }, failed);
      void useStore.getState().rereadWardRoomThread(activeThread); // BF-1142 (#2034 F278): read again, not opened again
      return;
    }

    // Synchronous DM path with thinking indicator + dual-write. The staged files go with this message.
    const attachments = pendingAttachments;
    editDraft(owner, current => ({ ...current, attachments: [] }));
    const pending = {
      threadId: activeThread,
      captainText: text,
      startedAt: Date.now(),
    };
    useStore.getState().setWardRoomDmPending(pending);
    try {
      const history = (flatPosts ?? []).slice(-20).map(p => ({
        role: p.author_id === 'captain' ? 'user' : 'agent',
        text: p.body,
      }));
      // BF-1102 (#2034 F9): the page's crew-scope token.
      const res = await jsonPost(`/api/agent/${targetAgentId}/chat`, {
        message: text,
        history,
        // AD-730-1: surface picker-selected attachments to the backend.
        attachment_ids: attachments.map(a => a.attachment_id),
      });
      // BF-812: read the body BEFORE deciding, so a policy refusal is never
      // mistaken for a transport failure. Falling through to the catch posts
      // the Captain's text into the thread, where the proactive cycle answers
      // it on the next tick -- completing by a different intent the one policy
      // just refused. A policy is evaluated per intent, so a hook refusing
      // `direct_message` may well permit `ward_room_notification`.
      const data = await res.json().catch(() => null);
      const refusal = policyDenialOf(data);
      if (refusal) {
        handBack(owner, { text, attachments }, denialNotice(refusal));
        return;
      }
      if (!res.ok) {
        // BF-812: a 4xx is the server refusing this request, whatever shape the
        // body took -- FastAPI's `{"detail": ...}`, an HTML error page, or an
        // unparseable one. Rerouting any of them completes a refused request by
        // another intent, so only transport failures and 5xx use the fallback.
        if (res.status >= 400 && res.status < 500) {
          // BF-1102 (#2034 F9): a crew-scope refusal says what to do; any other 4xx keeps BF-812's text.
          handBack(owner, { text, attachments }, refusalNotice(res.status, data));
          return;
        }
        throw new Error(`chat ${res.status}`);
      }
      const responseText = typeof data?.response === 'string' && data.response ? data.response : '(no response)';
      // Dual-write: post Captain message, then agent response. Sequential to
      // preserve created_at ordering.
      // BF-1143: she has answered, so his message is not sent again. `postOutcome` never rejects, so a copy that fails does not
      // reach the catch below. Her answer goes on the line, with his words, when the thread did not take both copies.
      const lost = await postOutcome(postCaptain)
        ?? await postOutcome(() => jsonPost(`/api/wardroom/threads/${activeThread}/posts`, {
          author_id: targetAgentId,
          body: responseText,
        }));
      if (lost !== null) {
        // Another message of this DM can have been answered too, and its answer can be on the line.
        const kept = `Your message was answered, but this thread may not have kept the exchange. You said: "${text}" The answer: "${responseText}"`;
        editDraft(owner, current => ({ ...current, error: lineUnder(current.error, kept) }));
      }
    } catch {
      // Fallback: ensure the user message lands so the proactive cycle can
      // still respond on the next think tick.
      const failed = await postOutcome(postCaptain);
      if (failed !== null) {
        handBack(owner, { text, attachments }, failed);
      } else if (attachments.length > 0) {
        const noFiles = 'Your message was posted to the thread without its files. They are still attached here.';
        editDraft(owner, current => ({
          ...current,
          attachments: [...attachments, ...current.attachments],
          error: lineUnder(current.error, noFiles),
        }));
      }
    } finally {
      // BF-1142: only this send's own mark. He may have sent in another thread since.
      if (useStore.getState().wardRoomDmPending === pending) useStore.getState().setWardRoomDmPending(null);
      void useStore.getState().rereadWardRoomThread(activeThread); // BF-1142: the copies, if he is still here
    }
  };

  // AD-730-1: upload a single file → /api/chat/attachments/multipart.
  async function uploadAttachment(file: File): Promise<void> {
    if (file.size > MAX_ATTACHMENT_BYTES) {
      setAttachError({ threadId: thread.id, text: `Too large: ${file.name} (${file.size} bytes)` });
      return;
    }
    try {
      const fd = new FormData();
      fd.append('file', file, file.name);
      const res = await fetch('/api/chat/attachments/multipart', { method: 'POST', body: fd });
      if (!res.ok) {
        let reason = 'unknown';
        try { reason = (await res.json())?.error ?? reason; } catch { /* ignore */ }
        setAttachError({ threadId: thread.id, text: `Upload failed: ${reason}` });
        return;
      }
      const data = await res.json() as ChatAttachment;
      stageFile({ ...data, filename: file.name });
      setAttachError(null);
    } catch (err) {
      setAttachError({ threadId: thread.id, text: `Upload error: ${(err as Error).message}` });
    }
  }

  async function onFilePickerChange(e: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? []);
    for (const file of files) {
      await uploadAttachment(file);
    }
    if (e.target) e.target.value = '';
  }

  function removePendingAttachment(id: string) {
    editDraft(owner, current => ({
      ...current, attachments: current.attachments.filter(a => a.attachment_id !== id),
    }));
  }

  // AD-744: Captain-initiated one-shot "Share screen to {agent}". One frame
  // captured + posted with source=screen + force=true + agent_ids=<target>.
  // Returned attachment_id appended to pendingAttachments — the existing
  // submitReply path forwards it under attachment_ids verbatim.
  async function onShareScreen() {
    if (!isDm || !targetAgentId || shareInFlight) return;
    setShareInFlight(true);
    setShareError(null);
    try {
      const result = await captureScreenShareFrame({ agentId: targetAgentId });
      if (!result) {
        setShareError('Screen share cancelled or failed.');
        // Honest-degrade fade after 5s per HXI #4.
        setTimeout(() => setShareError(null), 5000);
        return;
      }
      const enriched: ChatAttachment = {
        attachment_id: result.attachment_id,
        url: `/api/attachments/${result.attachment_id}`,
        sha256: result.attachment_id,
        mime: result.mime,
        size_bytes: result.size_bytes,
        filename: 'screen-share.jpg',
      };
      stageFile(enriched);
    } finally {
      setShareInFlight(false);
    }
  }

  // AD-730-1-1: paste image from clipboard. Mirrors IntentSurface.handlePaste.
  // AD-720e (Wave 159): also accept audio MIMEs (chip-only render — see AD).
  async function handlePaste(event: React.ClipboardEvent<HTMLTextAreaElement>) {
    if (!isDm || !targetAgentId) return; // only DM threads accept attachments
    const items = Array.from(event.clipboardData?.items ?? []);
    const audioOrImageItem = items.find(
      it => it.type && (it.type.startsWith('image/') || it.type.startsWith('audio/')),
    );
    if (!audioOrImageItem) return; // text paste — let the textarea handle it
    event.preventDefault();
    const blob = audioOrImageItem.getAsFile();
    if (!blob) return;
    // Wrap as File so uploadAttachment's MIME/size guards apply uniformly.
    const ext = (blob.type.split('/')[1] || 'png').replace(/[^a-z0-9]/gi, '');
    const file = new File([blob], `pasted-${Date.now()}.${ext}`, { type: blob.type });
    await uploadAttachment(file);
  }

  // AD-730-1-1: drag/drop file upload. Targets the reply-input container; the
  // ALLOWED_ATTACHMENT_MIMES allow-list inside uploadAttachment + the
  // server-side check at /api/chat/attachments/multipart enforce MIME/size.
  // Per-AD-730-1-2 forward marker: visible drop-zone hover state deferred.
  async function handleDrop(event: React.DragEvent<HTMLDivElement>) {
    if (!isDm || !targetAgentId) return;
    event.preventDefault();
    const files = Array.from(event.dataTransfer?.files ?? []);
    for (const file of files) {
      await uploadAttachment(file);
    }
  }

  function handleDragOver(event: React.DragEvent<HTMLDivElement>) {
    if (!isDm || !targetAgentId) return;
    // Required to allow the drop event to fire.
    event.preventDefault();
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      {/* Thread header — compact, fixed */}
      <div style={{ padding: '12px', borderBottom: '1px solid rgba(255,255,255,0.06)', flexShrink: 0 }}>
        <div style={{ fontSize: 16, fontWeight: 600, color: '#e0dcd4' }}>
          {thread.title}
        </div>
        <div style={{ fontSize: 12, color: '#8888a0', marginTop: 4 }}>
          by {thread.author_callsign || 'unknown'} · {timeAgo(thread.created_at)}
        </div>
      </div>

      {/* Scrollable content — thread body + posts */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '0 12px' }}>
        {thread.body && (
          <div style={{ fontSize: 13, color: '#e0dcd4', padding: '12px 0', fontFamily: "'Inter', sans-serif", lineHeight: 1.5, borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
            <AgentMarkdown text={thread.body} />
            <div style={{ marginTop: 8 }}>
              <EndorsementButtons targetId={thread.id} targetType="thread" netScore={thread.net_score} />
            </div>
          </div>
        )}
        {!thread.body && (
          <div style={{ padding: '8px 0' }}>
            <EndorsementButtons targetId={thread.id} targetType="thread" netScore={thread.net_score} />
          </div>
        )}
        {/* BF-1143: above the posts, where the older ones were. */}
        <KeptReplies threadId={activeThread} shown={flatPosts ?? flattenPosts(posts)} />
        {posts.length === 0 && !isThinking && (
          <div style={{ padding: 16, color: '#666680', fontSize: 12, textAlign: 'center' as const }}>
            No replies yet
          </div>
        )}
        {isThinking && (
          <div
            data-testid="dm-thinking-indicator"
            style={{ padding: '12px 8px', color: '#8888a0', fontSize: 12, fontStyle: 'italic' }}
          >
            agent is thinking…
          </div>
        )}
        {isDm && flatPosts
          ? flatPosts.map(post => (
              <WardRoomPostItem key={post.id} post={post} threadId={activeThread} flat allPosts={flatPosts} />
            ))
          : posts.map(post => (
              <WardRoomPostItem key={post.id} post={post} threadId={activeThread} depth={0} />
            ))
        }
      </div>

      {/* AD-730-1: attachment chip strip (DM-only). Renders above the
          textarea when the picker has staged at least one file or after a
          failed upload so the operator sees the error.
          BF-1109 (#2034 F266): it also holds the open thread's notice, outside a DM too; its chips and errors stay DM-only. */}
      {(line || (resolvableDm && (pendingAttachments.length > 0 || attachErrorHere || shareError))) && (
        <div
          data-testid="wardroom-dm-attachment-chips"
          style={{
            padding: '4px 12px',
            borderTop: '1px solid rgba(255,255,255,0.04)',
            display: 'flex', flexWrap: 'wrap', gap: 4,
            fontSize: 11,
          }}
        >
          {resolvableDm && pendingAttachments.map(a => (
            <span key={a.attachment_id} style={{
              display: 'inline-flex', alignItems: 'center', gap: 4,
              background: 'rgba(240,176,96,0.10)',
              border: '1px solid rgba(240,176,96,0.25)',
              borderRadius: 4, padding: '2px 6px',
              color: '#f0b060',
              maxWidth: 200,
            }}>
              <span style={{
                overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
              }}>{a.filename || a.attachment_id.slice(0, 12)}</span>
              <button
                type="button"
                onClick={() => removePendingAttachment(a.attachment_id)}
                aria-label="remove attachment"
                style={{
                  background: 'transparent', border: 'none', cursor: 'pointer',
                  color: '#f0b060', fontSize: 11, padding: 0, lineHeight: 1,
                }}
              >×</button>
            </span>
          ))}
          {resolvableDm && attachErrorHere && (
            <span style={{ color: '#ff8080' }}>{attachErrorHere}</span>
          )}
          {resolvableDm && shareError && (
            <span data-testid="wardroom-dm-share-error" style={{ color: '#ff8080' }}>{shareError}</span>
          )}
          {line && <UnsentLine text={line} testId="wardroom-dm-policy-denial" />}
        </div>
      )}

      {/* Reply input */}
      <div
        style={{
          borderTop: '1px solid rgba(255,255,255,0.06)',
          padding: '8px 12px',
          display: 'flex', gap: 6,
        }}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
      >
        {/* AD-730-1: paperclip + hidden file picker (DM-only). */}
        {isDm && targetAgentId && (
          <>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept={ALLOWED_ATTACHMENT_MIMES.join(',')}
              onChange={onFilePickerChange}
              style={{
                position: 'absolute', width: 1, height: 1, opacity: 0,
                pointerEvents: 'none', left: -9999,
              }}
              tabIndex={-1}
              aria-hidden="true"
            />
            <button
              type="button"
              data-testid="wardroom-dm-attach-button"
              onClick={() => fileInputRef.current?.click()}
              aria-label="attach file"
              title="Attach a file"
              style={{
                background: 'transparent',
                border: 'none',
                color: '#f0b060',
                cursor: 'pointer',
                padding: '4px',
                borderRadius: 4,
                flexShrink: 0,
                alignSelf: 'flex-end',
              }}
            >
              <svg width="14" height="14" viewBox="0 0 16 16" fill="none"
                   stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
                <path d="M11 4l-5 5a2 2 0 002.8 2.8l5-5a3 3 0 00-4.2-4.2l-5 5a4 4 0 005.7 5.7" />
              </svg>
            </button>
            {/* BF-317: separator between attach + share-screen — two distinct affordances. */}
            <span
              role="separator"
              aria-orientation="vertical"
              data-testid="wardroom-dm-composer-separator"
              style={{
                display: 'inline-block',
                width: 1,
                height: 18,
                background: 'rgba(255,255,255,0.06)',
                flexShrink: 0,
                alignSelf: 'flex-end',
                marginBottom: 6,
              }}
            />
            {/* AD-744 + BF-317: stroke-SVG "Share screen" button (HXI #3) with
                persistent text label + larger glyph + filled monitor base
                so it reads as distinct from the icon-only attach paperclip. */}
            <button
              type="button"
              data-testid="wardroom-dm-share-screen-button"
              onClick={onShareScreen}
              disabled={shareInFlight}
              aria-label="share screen to agent"
              title="Share screen to agent (one-shot)"
              style={{
                background: 'transparent',
                border: 'none',
                color: shareInFlight ? '#666680' : '#f0b060',
                cursor: shareInFlight ? 'not-allowed' : 'pointer',
                padding: '4px 8px',
                borderRadius: 4,
                flexShrink: 0,
                alignSelf: 'flex-end',
                opacity: shareInFlight ? 0.5 : 1,
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                filter: shareInFlight ? 'none' : 'drop-shadow(0 0 4px rgba(240,176,96,0.35))',
              }}
            >
              <svg width="18" height="18" viewBox="0 0 16 16"
                   stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <rect x="1.5" y="2.5" width="13" height="9" rx="1" fill="currentColor" fillOpacity="0.15" />
                <rect x="1.5" y="2.5" width="13" height="9" rx="1" fill="none" />
                <path d="M5 14h6" fill="none" />
                <path d="M8 11.5v2.5" fill="none" />
                <path d="M8 8.5V4.5M6 6.5L8 4.5l2 2" fill="none" />
              </svg>
              <span style={{ fontSize: 12, lineHeight: 1, whiteSpace: 'nowrap' }}>
                Share screen
              </span>
            </button>
          </>
        )}
        <textarea
          value={replyText}
          onChange={e => { const text = e.target.value; editDraft(owner, current => ({ ...current, text })); }}
          onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submitReply(); } }}
          onPaste={handlePaste}
          placeholder="Reply..."
          rows={2}
          style={{
            flex: 1, background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)',
            borderRadius: 4, padding: '6px 8px', color: '#e0dcd4', fontSize: 12,
            fontFamily: "'Inter', sans-serif", outline: 'none', resize: 'none',
          }}
        />
        <button
          onClick={submitReply}
          disabled={isThinking}
          style={{
            background: 'rgba(240,176,96,0.15)', border: '1px solid rgba(240,176,96,0.3)',
            borderRadius: 4, color: isThinking ? '#666680' : '#f0b060', fontSize: 11,
            cursor: isThinking ? 'not-allowed' : 'pointer', padding: '4px 10px',
            fontFamily: "'JetBrains Mono', monospace", alignSelf: 'flex-end',
            opacity: isThinking ? 0.5 : 1,
          }}
        >Send</button>
      </div>
    </div>
  );
}
