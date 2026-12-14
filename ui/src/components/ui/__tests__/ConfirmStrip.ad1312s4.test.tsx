/**
 * AD-1312 S4 (S4-D2), section 6.2: the promoted ConfirmStrip. With none of the new props it renders S3's strip (case 1); `pending`,
 * `confirmDisabled`, `focusCancelOnMount`, `status` and `children` are S4's additions (cases 2 to 4). Presses and keys go through
 * user-event, a parent listener reads `defaultPrevented`, and each negative assertion has a premise that the same selector finds
 * the thing where it exists.
 */
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, cleanup, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { ConfirmStrip } from '../ConfirmStrip';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.clear();
});

type StripProps = Partial<React.ComponentProps<typeof ConfirmStrip>>;

/** The strip inside a parent that records whether each Escape reached it already prevented. */
function Host({ escapes, ...props }: StripProps & { escapes: boolean[] }) {
  return (
    <div onKeyDown={event => { if (event.key === 'Escape') escapes.push(event.defaultPrevented); }}>
      <ConfirmStrip
        testId="strip"
        message="Discard 2 unsaved changes?"
        cancelLabel="Keep editing"
        confirmLabel="Discard and close"
        onCancel={() => undefined}
        onConfirm={() => undefined}
        {...props}
      />
    </div>
  );
}

function WithPrior({ show, status }: { show: boolean; status?: string | null }) {
  return (
    <div>
      <input aria-label="Prior" />
      {show && (
        <ConfirmStrip
          testId="strip"
          message="Change the think interval for Kirk?"
          cancelLabel="Discard"
          confirmLabel="Apply"
          onCancel={() => undefined}
          onConfirm={() => undefined}
          focusCancelOnMount={false}
          status={status}
        >
          <span data-testid="detail">Detail</span>
        </ConfirmStrip>
      )}
    </div>
  );
}

describe('ConfirmStrip (AD-1312 S4, 6.2)', () => {
  it("6.2-1 with S3's six props it is a named group with Cancel focused, Escape is prevented and cancels, and it has no status, aria-disabled or aria-busy", async () => {
    const user = userEvent.setup();
    const onCancel = vi.fn();
    const onConfirm = vi.fn();
    const escapes: boolean[] = [];
    const { rerender } = render(<Host escapes={escapes} onCancel={onCancel} onConfirm={onConfirm} />);

    const group = screen.getByRole('group', { name: 'Discard 2 unsaved changes?' });
    expect(screen.getByTestId('strip-cancel')).toHaveFocus();
    expect(screen.getByTestId('strip-cancel')).toHaveTextContent('Keep editing');
    expect(screen.getByTestId('strip-confirm')).toHaveTextContent('Discard and close');
    await user.keyboard('{Escape}');
    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(escapes).toEqual([true]);
    expect(onConfirm).not.toHaveBeenCalled();

    expect(within(group).queryByRole('status')).toBeNull();
    expect(group.querySelector('[aria-disabled]')).toBeNull();
    expect(group.querySelector('[aria-busy]')).toBeNull();
    // Premise: the same three selectors find a status region and both busy buttons once the strip is given those props.
    rerender(<Host escapes={escapes} status={null} pending />);
    const busy = screen.getByRole('group', { name: 'Discard 2 unsaved changes?' });
    expect(within(busy).getByRole('status')).toBeInTheDocument();
    expect(busy.querySelectorAll('[aria-disabled]')).toHaveLength(2);
    expect(busy.querySelectorAll('[aria-busy]')).toHaveLength(2);
  });

  it('6.2-2 pending: both buttons are busy and aria-disabled yet focusable, a press or Enter does nothing, and Escape is prevented without cancelling', async () => {
    const user = userEvent.setup();
    const onCancel = vi.fn();
    const onConfirm = vi.fn();
    const escapes: boolean[] = [];
    const { rerender } = render(<Host escapes={escapes} pending onCancel={onCancel} onConfirm={onConfirm} />);

    const cancel = screen.getByTestId('strip-cancel');
    const confirm = screen.getByTestId('strip-confirm');
    for (const button of [cancel, confirm]) {
      expect(button).toHaveAttribute('aria-busy', 'true');
      expect(button).toHaveAttribute('aria-disabled', 'true');
      expect(button).not.toHaveAttribute('disabled');
    }
    confirm.focus();
    expect(confirm).toHaveFocus();
    cancel.focus();
    expect(cancel).toHaveFocus();

    await user.click(cancel);
    await user.click(confirm);
    await user.keyboard('{Enter}');
    expect(onCancel).not.toHaveBeenCalled();
    expect(onConfirm).not.toHaveBeenCalled();
    await user.keyboard('{Escape}');
    expect(escapes).toEqual([true]);
    expect(onCancel).not.toHaveBeenCalled();

    // Premise: the same presses reach both callbacks once the strip is not pending, so the zeros above are the pending state's doing.
    rerender(<Host escapes={escapes} onCancel={onCancel} onConfirm={onConfirm} />);
    const liveCancel = screen.getByTestId('strip-cancel');
    const liveConfirm = screen.getByTestId('strip-confirm');
    await user.click(liveCancel);
    expect(onCancel).toHaveBeenCalledTimes(1);
    await user.click(liveConfirm);
    expect(onConfirm).toHaveBeenCalledTimes(1);
    await user.keyboard('{Enter}');
    expect(onConfirm).toHaveBeenCalledTimes(2);
    await user.keyboard('{Escape}');
    expect(onCancel).toHaveBeenCalledTimes(2);
    expect(escapes).toEqual([true, true]);
  });

  it('6.2-3 confirmDisabled: Confirm is aria-disabled and never natively disabled, stays focusable and does nothing, and Cancel still works', async () => {
    const user = userEvent.setup();
    const onCancel = vi.fn();
    const onConfirm = vi.fn();
    const { rerender } = render(<Host escapes={[]} confirmDisabled onCancel={onCancel} onConfirm={onConfirm} />);

    const confirm = screen.getByTestId('strip-confirm');
    expect(confirm).toHaveAttribute('aria-disabled', 'true');
    expect(confirm).not.toHaveAttribute('disabled');
    expect(confirm).not.toHaveAttribute('aria-busy');
    expect(screen.getByTestId('strip-cancel')).not.toHaveAttribute('aria-disabled');
    confirm.focus();
    expect(confirm).toHaveFocus();

    await user.click(confirm);
    await user.keyboard('{Enter}');
    expect(onConfirm).not.toHaveBeenCalled();
    await user.click(screen.getByTestId('strip-cancel'));
    expect(onCancel).toHaveBeenCalledTimes(1);

    // Premise: the same press calls onConfirm once Confirm is enabled, so the zero above is the disabled state's doing.
    rerender(<Host escapes={[]} confirmDisabled={false} onCancel={onCancel} onConfirm={onConfirm} />);
    expect(screen.getByTestId('strip-confirm')).not.toHaveAttribute('aria-disabled');
    await user.click(screen.getByTestId('strip-confirm'));
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });

  it('6.2-4 focusCancelOnMount false leaves focus on a prior field; children sit between the message and the buttons; status null is an empty status that later shows a string', () => {
    const { rerender } = render(<WithPrior show={false} />);
    const prior = screen.getByLabelText('Prior');
    prior.focus();
    expect(prior).toHaveFocus();

    rerender(<WithPrior show status={null} />);
    const group = screen.getByRole('group', { name: 'Change the think interval for Kirk?' });
    expect(group).toBeInTheDocument();
    expect(prior).toHaveFocus();
    expect(Array.from(group.children).map(child => child.textContent)).toEqual(['Change the think interval for Kirk?', 'Detail', '', 'Discard', 'Apply']);
    const status = within(group).getByRole('status');
    expect(status).toBeEmptyDOMElement();

    rerender(<WithPrior show status="Applied." />);
    expect(within(group).getByRole('status')).toBe(status);
    expect(status).toHaveTextContent('Applied.');
  });
});
