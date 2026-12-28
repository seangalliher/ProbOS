import { useRef, useState } from 'react';
import { loadingResource, type ResourceState } from '../../utils/resourceState';
import { ResourceStatus } from './ResourceStatus';
import { useFocusReturnOnClose } from './overlay';

/** BF-1151 (#2034): the line of a list whose first read runs or whose last read failed, with Retry when it can be read again.
 *  A list that was read shows no line: an empty one keeps the words of its own surface. From the next render on, a second
 *  press sends nothing while his Retry runs. When Retry goes with the focus on it, this region takes the focus, so Escape
 *  still reaches the surface around it. */
export function ListReadLine({ label, read, onRetry }: {
  label: string;
  read: ResourceState<unknown>;
  onRetry: () => void | Promise<void>;
}): React.JSX.Element {
  const region = useRef<HTMLDivElement>(null);
  // The identities of the lists whose Retry runs: he can press it in one channel and then in another. A press does nothing
  // when the last render has its list in here. So only two presses before the next render put a list in it twice, and then
  // the end of either read takes out both. The end of a Retry never takes out another list.
  const [retried, setRetried] = useState<readonly string[]>([]);
  const running = retried.includes(read.identity);
  // Without a held good read the failure would stand there unchanged while his Retry runs.
  const shown = running && read.retryable && read.data === null ? loadingResource(read, read.identity) : read;
  // Read in the render: a Retry that this render takes off is still on the page then. Once it is gone the focus is on the body,
  // and nothing tells whose Retry had it when several lines lose theirs together.
  const focusHere = region.current?.contains(document.activeElement) ?? false;
  useFocusReturnOnClose(shown.retryable, () => (focusHere ? region.current : null));

  const retry = async (): Promise<void> => {
    if (running) return;
    setRetried((now) => [...now, read.identity]);
    try {
      await onRetry();
    } catch (error) { // the reads of the lists do not throw; one that does must not hold the line
      console.warn('BF-1151: the read after Retry threw:', label, error);
    }
    setRetried((now) => now.filter((identity) => identity !== read.identity));
  };

  return (
    <div ref={region} tabIndex={-1} style={{ outline: 'none', flexShrink: 0 }}>
      {shown.status !== 'empty' && <ResourceStatus label={label} state={shown} onRetry={() => { void retry(); }} />}
    </div>
  );
}
