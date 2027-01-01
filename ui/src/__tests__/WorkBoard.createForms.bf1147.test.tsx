/** BF-1147 (#2034 F306): the Work Board's create forms keep what he typed until the vessel confirms the create. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

import WorkBoard from '../components/work/WorkBoard';
import type { WorkItemTemplateView } from '../store/types';
import { useStore } from '../store/useStore';
import {
  installWorkItemNetwork, isBefore, noAnswer, refusal, serverError, settled, type PlannedAnswer, type WorkItemNetwork,
} from './helpers/workItemNetwork';

const WEEKLY: WorkItemTemplateView = {
  template_id: 'tpl-weekly', name: 'Weekly report', description: '', work_type: 'task', title_pattern: 'Weekly report',
  category: 'ops', estimated_tokens: 0, default_priority: 3, tags: [], default_steps: [], variables: ['topic'], ttl_seconds: null,
};
const CLOSE = '\u2715';
const NO_ANSWER = 'Creating the work item got no answer from the vessel. The work item may still have been created. What you typed is kept.';
const created = (): Response => Response.json({ work_item: {} });
const press = (text: string): void => { fireEvent.click(screen.getByText(text)); };
const type = (field: HTMLElement, value: string): void => { fireEvent.change(field, { target: { value } }); };

let net: WorkItemNetwork;

beforeEach(async () => {
  net = installWorkItemNetwork([]);
  useStore.setState({ workTemplates: [WEEKLY] });
  net.planTemplates(() => Response.json({ templates: [WEEKLY] })); // BF-1208: the board reads them when it mounts
  render(<WorkBoard />);
  await settled();
});

afterEach(async () => {
  await settled();
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  useStore.setState(useStore.getInitialState(), true);
  expect(net.unexpected).toEqual([]);
});

describe('BF-1147 Quick Create', () => {
  const NOTE = 'work-board-quick-note';
  const UNAVAILABLE = refusal(503, 'Workforce engine not enabled');
  const UNAVAILABLE_TEXT = 'The vessel did not confirm that the work item was created (503: Workforce engine not enabled). What you typed is kept.';
  const BODY = { title: 'Seal the breach', priority: 1, work_type: 'task', value_band: 'critical', stakes: 'severe' };
  const title = () => screen.getByPlaceholderText('Card title...');

  function typeCard(): void {
    press('+ Quick Create');
    type(title(), 'Seal the breach');
    type(screen.getByDisplayValue('card'), 'task');
    type(screen.getByDisplayValue('P3'), '1');
    type(screen.getByLabelText('Value band'), 'critical');
    type(screen.getByLabelText('Stakes'), 'severe');
  }

  function expectTyped(): void {
    expect(title()).toHaveValue('Seal the breach');
    expect(screen.getByDisplayValue('task')).toBeInTheDocument();
    expect(screen.getByDisplayValue('P1')).toBeInTheDocument();
    expect(screen.getByLabelText('Value band')).toHaveValue('critical');
    expect(screen.getByLabelText('Stakes')).toHaveValue('severe');
  }

  /** The premise: the press sent this one request. The network records it before the press returns. */
  function expectSent(): void {
    expect(net.posts).toEqual([['/api/work-items', BODY]]);
  }

  function expectClosed(): void {
    expect(screen.queryByPlaceholderText('Card title...')).toBeNull();
  }

  it.each([
    ['an error with a reason', UNAVAILABLE, UNAVAILABLE_TEXT],
    ['an error with no reason', serverError,
      'The vessel did not confirm that the work item was created (500). The work item may still have been created. What you typed is kept.'],
    ['no answer', noAnswer, NO_ANSWER],
  ] as Array<[string, PlannedAnswer, string]>)('Q-1 a create that is not confirmed keeps the form and says why: %s', async (_name, answer, text) => {
    net.plan(answer);
    typeCard();
    press('Add');
    expectSent();

    const note = await screen.findByTestId(NOTE);
    expect(note.textContent).toBe(text);
    expect(note).toHaveAttribute('role', 'alert');
    expect(isBefore(title(), note)).toBe(true);
    expect(isBefore(note, screen.getByText('BACKLOG'))).toBe(true);
    expectTyped();
    expect(screen.getByText('Add')).not.toHaveAttribute('aria-busy');

    press(CLOSE);
    expectClosed();
    expect(screen.queryByTestId(NOTE)).toBeNull();
    press('+ Quick Create');
    expectTyped();
  });

  it('Q-2 a confirmed create empties and closes the form', async () => {
    net.plan(created);
    typeCard();
    press('Add');
    expectSent();
    await waitFor(expectClosed);
    expect(screen.queryByTestId(NOTE)).toBeNull();
    press('+ Quick Create');
    expect(title()).toHaveValue('');
    expect(screen.getByDisplayValue('card')).toBeInTheDocument();
    expect(screen.getByDisplayValue('P3')).toBeInTheDocument();
    expect(screen.getByLabelText('Value band')).toHaveValue('');
    expect(screen.getByLabelText('Stakes')).toHaveValue('');
  });

  it('Q-3 while a create runs the form is locked, and a second press or Enter sends nothing', async () => {
    const answer = net.hold();
    typeCard();
    const add = screen.getByText('Add');
    fireEvent.click(add);
    expect(net.posts).toHaveLength(1);
    expect(add).toHaveAttribute('aria-busy', 'true');
    expect(add).toHaveAttribute('aria-disabled', 'true');
    expect(add.textContent).toBe('Adding\u2026');
    expect(title()).toHaveAttribute('readonly');
    expect(screen.getByDisplayValue('task')).toBeDisabled();
    expect(screen.getByDisplayValue('P1')).toBeDisabled();
    expect(screen.getByLabelText('Value band')).toBeDisabled();
    expect(screen.getByLabelText('Stakes')).toBeDisabled();

    fireEvent.click(add);
    fireEvent.keyDown(title(), { key: 'Enter' });
    expect(net.posts).toHaveLength(1);
    answer(created());
    await waitFor(expectClosed);
  });

  it('Q-4 a create that fails after he closed the form says so, and the form still holds his words', async () => {
    const answer = net.hold();
    typeCard();
    press('Add');
    expectSent();
    press(CLOSE);
    expectClosed();
    answer(UNAVAILABLE());

    expect((await screen.findByTestId(NOTE)).textContent).toBe(UNAVAILABLE_TEXT);
    expectClosed();
    press('+ Quick Create');
    expectTyped();
    expect(screen.getByTestId(NOTE)).toBeInTheDocument();
    press('+ Quick Create');
    expectClosed();
    expect(screen.queryByTestId(NOTE)).toBeNull();
  });

  it('Q-5 the next Add takes the note down', async () => {
    net.plan(UNAVAILABLE);
    typeCard();
    press('Add');
    expectSent();
    await screen.findByTestId(NOTE);
    const answer = net.hold();
    press('Add');
    expect(net.posts).toHaveLength(2);
    expect(screen.queryByTestId(NOTE)).toBeNull();
    answer(created());
    await waitFor(expectClosed);
  });
});

describe('BF-1147 From Template', () => {
  const NOTE = 'work-board-template-note';
  const GONE = refusal(404, "Template 'tpl-weekly' not found");
  const GONE_TEXT = "The vessel did not confirm that the work item was created (404: Template 'tpl-weekly' not found). What you typed is kept.";
  const topic = () => screen.getByPlaceholderText('topic');

  function typeTopic(): void {
    press('From Template');
    press('Weekly report');
    type(topic(), 'Q3');
  }

  /** The premise: the press sent this one request. The network records it before the press returns. */
  function expectSent(): void {
    expect(net.posts).toEqual([['/api/work-items/from-template/tpl-weekly', { variables: { topic: 'Q3' }, overrides: {} }]]);
  }

  function expectLeft(): void {
    expect(screen.queryByPlaceholderText('topic')).toBeNull();
  }

  it.each([
    ['an error with a reason, then Back', GONE, GONE_TEXT, 'Back'],
    ['no answer, then the close button', noAnswer, NO_ANSWER, CLOSE],
  ] as Array<[string, PlannedAnswer, string, string]>)('M-1 a create that is not confirmed keeps the form and says why: %s', async (_name, answer, text, leave) => {
    net.plan(answer);
    typeTopic();
    press('Create');
    expectSent();

    const note = await screen.findByTestId(NOTE);
    expect(note.textContent).toBe(text);
    expect(note).toHaveAttribute('role', 'alert');
    expect(isBefore(topic(), note)).toBe(true);
    expect(isBefore(note, screen.getByText('BACKLOG'))).toBe(true);
    expect(topic()).toHaveValue('Q3');
    expect(screen.getByText('Create')).not.toHaveAttribute('aria-busy');

    press(leave);
    expectLeft();
    expect(screen.queryByTestId(NOTE)).toBeNull();
  });

  it('M-2 while a create runs the form is locked; closed, it still says that the create failed', async () => {
    const answer = net.hold();
    typeTopic();
    const create = screen.getByText('Create');
    fireEvent.click(create);
    expect(net.posts).toHaveLength(1);
    expect(create).toHaveAttribute('aria-busy', 'true');
    expect(create).toHaveAttribute('aria-disabled', 'true');
    expect(create.textContent).toBe('Creating\u2026');
    expect(topic()).toHaveAttribute('readonly');
    fireEvent.click(create);
    fireEvent.keyDown(topic(), { key: 'Enter' });
    expect(net.posts).toHaveLength(1);
    press('Back');
    expect(topic()).toHaveValue('Q3');

    press(CLOSE);
    expectLeft();
    answer(GONE());
    expect((await screen.findByTestId(NOTE)).textContent).toBe(GONE_TEXT);
    press('From Template');
    expect(topic()).toHaveValue('Q3');
    expect(screen.getByTestId(NOTE)).toBeInTheDocument();
    press('From Template');
    expectLeft();
    expect(screen.queryByTestId(NOTE)).toBeNull();
  });

  it('M-3 a confirmed create empties and closes the form', async () => {
    net.plan(created);
    typeTopic();
    press('Create');
    expectSent();
    await waitFor(expectLeft);
    expect(screen.queryByTestId(NOTE)).toBeNull();
    press('From Template');
    press('Weekly report');
    expect(topic()).toHaveValue('');
  });

  it('M-4 the next Create takes the note down', async () => {
    net.plan(GONE);
    typeTopic();
    press('Create');
    expectSent();
    await screen.findByTestId(NOTE);
    const answer = net.hold();
    press('Create');
    expect(net.posts).toHaveLength(2);
    expect(screen.queryByTestId(NOTE)).toBeNull();
    answer(created());
    await waitFor(expectLeft);
  });
});
