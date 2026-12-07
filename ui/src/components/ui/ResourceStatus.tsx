import { resourceMessage } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';
import { IconButton } from './IconButton';

/* AD-1312 S1a: the one HXI view of a resource that is not ready. Its strings are those of Records'
 * ResourceBoundary (KnowledgeBrowserPanel.tsx), unchanged, so Records can move onto it without a new string. */
export interface ResourceStatusProps {
  label: string;
  state: Pick<ResourceState<unknown>, 'status' | 'refreshing' | 'stale' | 'observedAt' | 'lastSuccess' | 'retryable'>;
  onRetry?: () => void;
  emptyText?: string;
}

const STATUS_STYLE: React.CSSProperties = { padding: 10, fontSize: 11, color: '#cccce0' };
const RETRY_STYLE: React.CSSProperties = {
  marginLeft: 8, width: 28, height: 28, textAlign: 'center', color: '#f0b060', background: 'transparent',
  border: '1px solid rgba(240,176,96,0.3)', borderRadius: 4,
};

export function ResourceStatus({ label, state, onRetry, emptyText }: ResourceStatusProps): React.JSX.Element | null {
  if (state.status === 'idle' || state.status === 'ready') return null;
  if (state.status === 'empty') {
    return (
      <div role="status" aria-label={`${label} status`} style={STATUS_STYLE}>
        {emptyText ?? resourceMessage('empty')}
      </div>
    );
  }
  const observed = state.observedAt !== null && (state.stale || state.refreshing) ? new Date(state.observedAt) : null;
  return (
    <div role="status" aria-label={`${label} status`} style={STATUS_STYLE}>
      {label}: {resourceMessage(state.status)}
      {state.refreshing && ' Refreshing last successful result.'}
      {state.stale && (state.lastSuccess === 'empty' ? ' Stale: last successful result was empty.' : ' Stale: showing last successful result.')}
      {observed !== null && <time dateTime={observed.toISOString()}> {observed.toLocaleString()}</time>}
      {state.retryable && onRetry && (
        <IconButton label={`Retry ${label}`} title={`Retry ${label}`} onClick={() => { onRetry(); }} style={RETRY_STYLE}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M20 7v5h-5M4 17v-5h5M6.1 7a7 7 0 0 1 11.6-1L20 9M4 15l2.3 3A7 7 0 0 0 17.9 17" />
          </svg>
        </IconButton>
      )}
    </div>
  );
}
