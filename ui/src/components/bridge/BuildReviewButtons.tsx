/* BF-1122 (#2034 F39): Approve and Reject of a build in review. `useBuildReview` sends one write at a time for a build and
 * reports the text for its answer; `BuildReviewButtons` is the pair of controls the Kanban card and the Build Queue panel
 * share. The task card uses the hook with its own controls. */

import type { CSSProperties, ReactElement } from 'react';
import { create } from 'zustand';
import { approveQueuedBuild, rejectQueuedBuild } from '../../store/buildQueueApprove';
import { ANSWER_NOT_SHOWN } from './bridgeWrites';

/** The builds with an Approve or a Reject running, by build id. It is kept outside the controls: a control of the same
 *  build elsewhere on the page, or one mounted later, is pending too until the request ends. */
const useRunningBuilds = create<Record<string, boolean>>(() => ({}));

/** `start` sends `write` for `buildId` unless one is running for that build. `report` gets `null` when it starts, then the
 *  text. When `write` or that first `report` throws, the build is no longer running, `report` gets `ANSWER_NOT_SHOWN`,
 *  and the error goes to the caller. When the last `report` throws, the build is no longer running, nothing more is
 *  reported, and that error goes to the caller (BF-1130). */
export function useBuildReview(buildId: string, report: (text: string | null) => void): {
  busy: boolean;
  start: (write: (buildId: string) => Promise<string>) => Promise<void>;
} {
  const busy = useRunningBuilds((builds) => builds[buildId] === true);
  const start = async (write: (buildId: string) => Promise<string>): Promise<void> => {
    if (useRunningBuilds.getState()[buildId]) return;
    useRunningBuilds.setState({ [buildId]: true });
    let text = ANSWER_NOT_SHOWN;
    try {
      report(null);
      text = await write(buildId);
    } finally {
      useRunningBuilds.setState({ [buildId]: false });
      report(text);
    }
  };
  return { busy, start };
}

function buttonStyle(rgb: string, color: string, busy: boolean): CSSProperties {
  return {
    padding: '2px 8px',
    borderRadius: 4,
    border: `1px solid rgba(${rgb}, 0.3)`,
    background: `rgba(${rgb}, 0.15)`,
    color,
    fontSize: 10,
    fontWeight: 600,
    cursor: busy ? 'wait' : 'pointer',
  };
}

const PENDING = { 'aria-busy': true, 'aria-disabled': true } as const;

export function BuildReviewButtons({ buildId, report }: {
  buildId: string;
  report: (text: string | null) => void;
}): ReactElement {
  const { busy, start } = useBuildReview(buildId, report);
  const pending = busy ? PENDING : undefined;
  return (
    <>
      <button {...pending} style={buttonStyle('80, 200, 120', '#50c878', busy)} onClick={() => start(approveQueuedBuild)}>
        Approve
      </button>
      <button {...pending} style={buttonStyle('255, 85, 85', '#ff5555', busy)} onClick={() => start(rejectQueuedBuild)}>
        Reject
      </button>
    </>
  );
}
