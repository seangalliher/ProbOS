import { Fragment, useId, useLayoutEffect, useRef, useState } from 'react';

import { ConfirmStrip } from '../ui/ConfirmStrip';
import { draftLines, draftMessage, GONE_TEXT, staleText, type AccessDraft, type DraftStatus } from './accessDraft';

export interface AccessState { readonly draft: AccessDraft; readonly applying: boolean; readonly message: string | null }

export interface AccessHost {
  readonly access: AccessState | null;
  readonly outcome: string | null;
  readonly stripId: string;
  readonly regionRef: React.RefObject<HTMLElement | null>;
  readonly discardRef: React.RefObject<HTMLButtonElement | null>;
  open(draft: AccessDraft): void;
  toggle(draft: AccessDraft): void;
  discard(): void;
  begin(draft: AccessDraft): boolean;
  isCurrent(draft: AccessDraft): boolean;
  settle(draft: AccessDraft, message: string | null): void;
  finish(draft: AccessDraft, text: string, stripTestId: string, focusRegion?: boolean): void;
}

export function useAccessDraft(agentId: string, active: boolean): AccessHost {
  const [access, setAccess] = useState<AccessState | null>(null);
  const [outcome, setOutcome] = useState<{ agentId: string; text: string } | null>(null);
  const current = useRef<AccessState | null>(null);
  const regionRef = useRef<HTMLElement>(null);
  const discardRef = useRef<HTMLButtonElement>(null);
  const stripId = useId();
  // AD-1312 S4 (S4-D4, the E-M3b-1 rule): a draft for another crew member, or in a closed Personnel, ends during render.
  if (access !== null && (!active || access.draft.agentId !== agentId)) setAccess(null);
  useLayoutEffect(() => { current.current = access; });
  // AD-1312 S4 (review round 2): an unmounted host ends its draft, so no continuation after the unmount writes or moves focus.
  useLayoutEffect(() => () => { current.current = null; }, []);

  const focusOpener = (rowKey: string): void => {
    const openers = regionRef.current?.querySelectorAll<HTMLElement>('[data-access-opener]') ?? [];
    const opener = Array.from(openers).find(element => element.dataset.accessOpener === rowKey);
    (opener ?? regionRef.current)?.focus();
  };
  const open = (draft: AccessDraft): void => {
    const live = current.current;
    if (live !== null && (live.applying || live.draft.rowKey !== draft.rowKey)) return;
    setAccess({ draft, applying: false, message: null });
  };
  const discard = (): void => {
    const live = current.current;
    if (live === null || live.applying) return;
    focusOpener(live.draft.rowKey);
    setAccess(null);
  };
  const toggle = (draft: AccessDraft): void => {
    const live = current.current;
    if (live !== null && live.draft.rowKey !== draft.rowKey) return;
    if (live !== null) { discard(); return; }
    setAccess({ draft, applying: false, message: null });
  };
  const begin = (draft: AccessDraft): boolean => {
    const live = current.current;
    if (live === null || live.draft !== draft || live.applying) return false;
    current.current = { ...live, applying: true, message: null };
    setAccess(current.current);
    return true;
  };
  const isCurrent = (draft: AccessDraft): boolean => current.current?.draft === draft;
  const settle = (draft: AccessDraft, message: string | null): void => {
    setAccess(live => (live !== null && live.draft === draft ? { ...live, applying: false, message } : live));
  };
  const finish = (draft: AccessDraft, text: string, stripTestId: string, focusRegion = false): void => {
    setOutcome({ agentId: draft.agentId, text });
    if (current.current?.draft !== draft) return;
    const focused = document.activeElement;
    const inStrip = focused instanceof Element && focused.closest(`[data-testid="${stripTestId}"]`) !== null;
    if (focused === null || focused === document.body || inStrip) {
      if (focusRegion) regionRef.current?.focus(); else focusOpener(draft.rowKey);
    }
    setAccess(live => (live !== null && live.draft === draft ? null : live));
  };
  return {
    access, stripId, regionRef, discardRef, open, toggle, discard, begin, isCurrent, settle, finish,
    outcome: outcome !== null && outcome.agentId === agentId ? outcome.text : null,
  };
}

export interface AccessDraftStripProps {
  host: AccessHost;
  access: AccessState;
  testId: string;
  status: DraftStatus;
  nowText: string;
  onApply: () => void;
  focusDiscardOnMount?: boolean;
  relocated?: boolean;
}

/* AD-1312 S4 (S4-D3, S4-D4): the draft's strip, the shared ConfirmStrip with the draft's lines. A relocated strip (after its host's list)
 * focuses Discard from its own mount effect, and only when focus fell to body. The outcome line is the host's. */
export function AccessDraftStrip({
  host, access, testId, status, nowText, onApply, focusDiscardOnMount = true, relocated = false,
}: AccessDraftStripProps): React.JSX.Element {
  const draft = access.draft;
  useLayoutEffect(() => { if (relocated && (document.activeElement === null || document.activeElement === document.body)) host.discardRef.current?.focus(); }, []);
  return (
    <div id={host.stripId}>
      <ConfirmStrip
        testId={testId}
        message={draftMessage(draft)}
        cancelLabel="Discard"
        confirmLabel="Apply"
        onCancel={host.discard}
        onConfirm={onApply}
        status={access.message}
        pending={access.applying}
        confirmDisabled={status !== 'open'}
        focusCancelOnMount={focusDiscardOnMount && !relocated}
        cancelRef={host.discardRef}
      >
        <dl style={{ flexBasis: '100%', margin: 0 }}>
          {draftLines(draft).map(line => (
            <Fragment key={line.label}>
              <dt>{line.label}</dt>
              <dd style={{ margin: 0 }}>{line.text}</dd>
            </Fragment>
          ))}
        </dl>
        {status === 'stale' && <span data-testid={`${testId}-stale`}>{staleText(nowText, draft.fromText)}</span>}
        {status === 'gone' && <span data-testid={`${testId}-gone`}>{GONE_TEXT}</span>}
      </ConfirmStrip>
    </div>
  );
}
