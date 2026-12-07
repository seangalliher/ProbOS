/**
 * AD-1312 S1a (S1a-D2): ResourceStatus, the one HXI view of a resource that is not ready. Its strings are those of
 * Records' ResourceBoundary (KnowledgeBrowserPanel.tsx), unchanged, so Records can move onto it without a new string.
 * States are built with the real resourceState helpers, so "retryable" is the rule the store applies, not a copy of it.
 */
import { describe, it, expect, afterEach, vi } from 'vitest';
import { render, screen, cleanup, fireEvent } from '@testing-library/react';

import { ResourceStatus } from '../ResourceStatus';
import { failedResource, idleResource, loadingResource } from '../../../utils/resourceState';
import type { ResourceState } from '../../../utils/resourceState';

const LABEL = 'Crew list';
const OBSERVED_AT = Date.UTC(2026, 11, 7, 8, 30, 0);

const ready = (): ResourceState<unknown> => ({
  ...idleResource<unknown>('crew'), status: 'ready', data: { manifest: [] }, observedAt: OBSERVED_AT, lastSuccess: 'ready',
});
const empty = (): ResourceState<unknown> => ({ ...ready(), status: 'empty', lastSuccess: 'empty' });
const statusRegion = (): HTMLElement => screen.getByRole('status', { name: `${LABEL} status` });

afterEach(() => {
  cleanup();
});

describe('ResourceStatus (AD-1312 S1a)', () => {
  it('idle and ready render nothing', () => {
    const { container, rerender } = render(<ResourceStatus label={LABEL} state={loadingResource(idleResource<unknown>('crew'), 'crew')} />);
    // Premise: the same label in the same harness does render a status for a state that is neither idle nor ready.
    expect(statusRegion()).toBeInTheDocument();

    rerender(<ResourceStatus label={LABEL} state={idleResource<unknown>('crew')} />);
    expect(container).toBeEmptyDOMElement();

    rerender(<ResourceStatus label={LABEL} state={ready()} onRetry={vi.fn()} />);
    expect(container).toBeEmptyDOMElement();
  });

  it('loading renders "<label>: Loading." in a status named "<label> status"', () => {
    render(<ResourceStatus label={LABEL} state={loadingResource(idleResource<unknown>('crew'), 'crew')} />);

    expect(statusRegion().textContent).toBe('Crew list: Loading.');
    expect(screen.queryByRole('button')).toBeNull();
  });

  it('unavailable with onRetry renders "Retry <label>", which calls onRetry; unauthorized renders no Retry even with onRetry', () => {
    const onRetry = vi.fn();
    const unavailable = failedResource(idleResource<unknown>('crew'), 'unavailable');
    const unauthorized = failedResource(idleResource<unknown>('crew'), 'unauthorized');
    // Premise: only the first state is retryable, so the absence below is about the status and not about a missing prop.
    expect(unavailable.retryable).toBe(true);
    expect(unauthorized.retryable).toBe(false);

    const { rerender } = render(<ResourceStatus label={LABEL} state={unavailable} onRetry={onRetry} />);
    expect(statusRegion().textContent).toBe('Crew list: Unavailable. Retry the request.');
    fireEvent.click(screen.getByRole('button', { name: 'Retry Crew list' }));
    expect(onRetry).toHaveBeenCalledTimes(1);
    expect(onRetry).toHaveBeenCalledWith();

    // A retryable state with nothing to call offers no Retry.
    rerender(<ResourceStatus label={LABEL} state={unavailable} />);
    expect(statusRegion().textContent).toBe('Crew list: Unavailable. Retry the request.');
    expect(screen.queryByRole('button', { name: /Retry/ })).toBeNull();

    rerender(<ResourceStatus label={LABEL} state={unauthorized} onRetry={onRetry} />);
    expect(statusRegion().textContent).toBe('Crew list: Access denied. Request appropriate access.');
    expect(screen.queryByRole('button', { name: /Retry/ })).toBeNull();
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('empty renders emptyText when given, else "No results."', () => {
    const { rerender } = render(
      <ResourceStatus label={LABEL} state={empty()} emptyText="No crew listed. Crew without a billet are listed in Personnel." />,
    );
    expect(statusRegion().textContent).toBe('No crew listed. Crew without a billet are listed in Personnel.');

    rerender(<ResourceStatus label={LABEL} state={empty()} />);
    expect(statusRegion().textContent).toBe('No results.');
  });

  it('a stale failure renders the Records strings: "Stale: showing last successful result." and a <time> whose dateTime is the ISO form of observedAt', () => {
    const stale = failedResource(ready(), 'unavailable');
    // Premise: the failure kept the last good read and the time it was observed.
    expect(stale).toMatchObject({ status: 'unavailable', stale: true, observedAt: OBSERVED_AT, lastSuccess: 'ready' });

    // The text is exact up to the locale rendering of the time, which is read back from the page.
    const expectText = (head: string): void => {
      const time = statusRegion().querySelector('time');
      expect(time).not.toBeNull();
      expect(time?.getAttribute('datetime')).toBe(new Date(OBSERVED_AT).toISOString());
      // The separator before the time sits inside <time>; only the locale text after it may vary.
      expect(time?.textContent?.startsWith(' ')).toBe(true);
      expect(time?.textContent?.length).toBeGreaterThan(1);
      expect(statusRegion().textContent).toBe(`${head}${time?.textContent}`);
    };

    const { rerender } = render(<ResourceStatus label={LABEL} state={stale} />);
    expectText('Crew list: Unavailable. Retry the request. Stale: showing last successful result.');

    rerender(<ResourceStatus label={LABEL} state={failedResource(empty(), 'failed')} />);
    expectText('Crew list: Request failed. Retry the request. Stale: last successful result was empty.');

    rerender(<ResourceStatus label={LABEL} state={loadingResource(ready(), 'crew')} />);
    expectText('Crew list: Loading. Refreshing last successful result.');
  });
});
