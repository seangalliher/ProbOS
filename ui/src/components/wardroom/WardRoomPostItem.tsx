import { useState } from 'react';
import { useStore } from '../../store/useStore';
import type { WardRoomPost } from '../../store/types';
import { jsonPost } from '../../utils/crewScopeFetch';
import { AgentMarkdown } from '../ui/AgentMarkdown';
import { EndorsementButtons } from './WardRoomEndorsement';
import { postRefusal } from './wardRoomRefusal';
import { timeAgo } from './timeAgo';

const MAX_THREAD_DEPTH = 2;

function ReplyInput({ threadId, parentId, onDone }: {
  threadId: string;
  parentId: string;
  onDone: () => void;
}) {
  const [text, setText] = useState('');
  // BF-1109 (#2034 F266): a refused reply keeps its text and its input open, and names the refusal below the input.
  const [refusal, setRefusal] = useState<string | null>(null);

  const submit = async () => {
    if (!text.trim()) return;
    setRefusal(null);
    try {
      const res = await jsonPost(`/api/wardroom/threads/${threadId}/posts`, {
        author_id: 'captain',
        body: text.trim(),
        parent_id: parentId,
        author_callsign: 'Captain',
      });
      const refused = await postRefusal(res);
      if (refused !== null) {
        setRefusal(refused);
        return;
      }
      setText('');
      onDone();
      void useStore.getState().rereadWardRoomThread(threadId); // BF-1142 (#2034 F278): read again, not opened again
    } catch { /* swallow */ }
  };

  return (
    <div style={{ marginTop: 6 }}>
      <div style={{ display: 'flex', gap: 6 }}>
        <input
          value={text}
          onChange={e => setText(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter') submit(); }}
          placeholder="Reply..."
          style={{
            flex: 1, background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)',
            borderRadius: 4, padding: '4px 8px', color: '#e0dcd4', fontSize: 12,
            fontFamily: "'Inter', sans-serif", outline: 'none',
          }}
        />
        <button onClick={submit} style={{
          background: 'rgba(240,176,96,0.15)', border: '1px solid rgba(240,176,96,0.3)',
          borderRadius: 4, color: '#f0b060', fontSize: 11, cursor: 'pointer', padding: '4px 10px',
          fontFamily: "'JetBrains Mono', monospace",
        }}>Send</button>
      </div>
      {refusal && (
        <div data-testid="wardroom-reply-refusal" style={{ marginTop: 4, color: '#f0b060', fontSize: 11 }}>{refusal}</div>
      )}
    </div>
  );
}

export function WardRoomPostItem({ post, threadId, depth = 0, flat = false, allPosts, parentCallsign }: {
  post: WardRoomPost;
  threadId: string;
  depth?: number;
  flat?: boolean;
  allPosts?: WardRoomPost[];
  parentCallsign?: string;
}) {
  const [replying, setReplying] = useState(false);

  // AD-612: In flat mode, find parent callsign from allPosts array
  const replyToCallsign = flat && post.parent_id && allPosts
    ? allPosts.find(p => p.id === post.parent_id)?.author_callsign
    : undefined;

  return (
    <div style={{
      marginLeft: flat ? 0 : depth * 16,
      borderLeft: flat ? 'none' : (depth > 0 ? '1px solid rgba(255,255,255,0.08)' : 'none'),
      paddingLeft: flat ? 0 : (depth > 0 ? 12 : 0),
      paddingTop: 8,
      paddingBottom: 4,
    }}>
      {/* AD-612: Back-reference for flat DM replies */}
      {flat && replyToCallsign && (
        <div style={{ fontSize: 10, color: '#6a6a7a', marginBottom: 2 }}>
          ↩ replying to @{replyToCallsign}
        </div>
      )}
      {/* AD-612: Back-reference for deep thread replies */}
      {!flat && depth >= MAX_THREAD_DEPTH && parentCallsign && (
        <div style={{ fontSize: 10, color: '#6a6a7a', marginBottom: 2 }}>
          ↩ replying to @{parentCallsign}
        </div>
      )}
      <div style={{ fontSize: 12, color: '#f0b060' }}>
        {post.author_callsign || 'unknown'}
        <span style={{ color: '#666680', marginLeft: 8 }}>{timeAgo(post.created_at)}</span>
      </div>
      <div style={{ fontSize: 13, color: '#e0dcd4', marginTop: 2, fontFamily: "'Inter', sans-serif" }}>
        <AgentMarkdown text={post.body} />
      </div>
      <div style={{ fontSize: 11, color: '#666680', marginTop: 4, display: 'flex', gap: 12, alignItems: 'center' }}>
        <EndorsementButtons targetId={post.id} targetType="post" netScore={post.net_score} />
        <span onClick={() => setReplying(!replying)} style={{ cursor: 'pointer', color: '#8888a0' }}>Reply</span>
      </div>
      {replying && (
        <ReplyInput threadId={threadId} parentId={post.id} onDone={() => setReplying(false)} />
      )}
      {!flat && post.children?.map(child => (
        <WardRoomPostItem
          key={child.id}
          post={child}
          threadId={threadId}
          depth={Math.min(depth + 1, MAX_THREAD_DEPTH)}
          parentCallsign={post.author_callsign}
        />
      ))}
    </div>
  );
}
