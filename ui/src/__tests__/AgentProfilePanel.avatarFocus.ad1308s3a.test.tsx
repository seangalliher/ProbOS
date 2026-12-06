/**
 * AD-1308 S3a 6.10-5: the quarters keep their claim on focus while focus is held in the avatar window.
 * The avatar window is a React PORTAL child of the quarters, so focus inside it is not a DOM descendant of the quarters: the
 * lifecycle's `document` listener takes the claim away, and only the `onFocus` on the quarters' root, which React delivers through
 * the portal, gives it back. This is the one call site where that matters. The real AgentProfilePanel, the real avatar window
 * and the real lifecycle; only the three.js parts of the window, speech output and the speech engines are stubbed (the harness of
 * AgentProfilePanel.avatarPlacement.test.tsx). Where focus is is the point: focus is put INSIDE the window and then dropped to
 * `body`, which is what a control that unmounts in the same commit leaves, and the case reads `document.activeElement`.
 */
import type { ReactNode } from 'react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { act, cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

vi.mock('@react-three/fiber', () => ({
  useFrame: () => {},
  Canvas: ({ children }: { children?: ReactNode }) => <div data-testid="canvas">{children}</div>,
}));
vi.mock('@react-three/drei', () => ({ OrbitControls: () => null }));
vi.mock('../components/profile/CrewVRM', () => ({
  CrewVRM: () => <div data-testid="crew-vrm" />,
  applyRestingExpressionMultiMesh: () => 0,
}));
vi.mock('../components/profile/ParametricAvatar', () => ({
  ParametricAvatar: () => <div data-testid="parametric-avatar" />,
}));
vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  getAvailableVoices: vi.fn(() => []),
  onSpeechEvent: () => () => {},
  speakResponse: vi.fn(),
  stripMarkdownForSpeech: (s: string) => s,
}));
vi.mock('../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: vi.fn(),
  stopListening: vi.fn(),
}));

import { AgentProfilePanel } from '../components/profile/AgentProfilePanel';
import { useStore } from '../store/useStore';
import type { Agent } from '../store/types';

const AGENT_ID = 'agent-counselor';

const AGENT: Agent = {
  id: AGENT_ID, agentType: 'counselor', callsign: 'Troi', displayName: 'Troi', pool: 'medical', state: 'active',
  confidence: 0.7, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
};

/** The control that opened the quarters: it lives outside React, as a band launcher does. */
let opener: HTMLButtonElement | null = null;

beforeEach(() => {
  // jsdom has no scrollIntoView; the chat tab calls it.
  Element.prototype.scrollIntoView = vi.fn();
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: null,
    agents: new Map([[AGENT_ID, AGENT]]),
    profilePanelPos: { x: 100, y: 100 },
    poolToGroup: { medical: 'medical' },
    agentConversations: new Map(),
  });
  vi.stubGlobal('fetch', vi.fn((url: unknown) => {
    const body = String(url) === '/api/config/avatars-enabled' ? { enabled: true } : {};
    return Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
  }));
});

afterEach(() => {
  cleanup();
  opener?.remove();
  opener = null;
  useStore.setState(useStore.getInitialState(), true);
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('AD-1308 S3a 6.10: focus held in the avatar window counts as focus in the quarters', () => {
  it('6.10-5 a host close of the quarters returns focus to the control that opened it while focus is held in the avatar window', async () => {
    const user = userEvent.setup();
    opener = document.createElement('button');
    opener.textContent = 'opener';
    document.body.appendChild(opener);
    opener.focus();
    // Premise: focus is on the opener when the quarters open.
    expect(document.activeElement).toBe(opener);

    render(<AgentProfilePanel />);
    const quarters = screen.getByRole('region', { name: 'Troi' });
    // Premise: the quarters took focus when they opened, so the opener was captured and left.
    expect(quarters.contains(document.activeElement)).toBe(true);
    await user.click(await screen.findByRole('button', { name: 'Show avatar' }));
    const avatar = screen.getByRole('dialog', { name: `Avatar — ${AGENT_ID}` });
    const toggle = within(avatar).getByTestId('avatar-edit-toggle');

    act(() => toggle.focus());
    // Premises: a control of the avatar window holds focus, and the window is a portal: the quarters do not contain it.
    expect(toggle).toHaveFocus();
    expect(quarters.contains(avatar)).toBe(false);
    act(() => toggle.blur());
    expect(document.activeElement).toBe(document.body);

    act(() => useStore.getState().closeAgentProfile());

    expect(screen.queryByRole('region', { name: 'Troi' })).toBeNull();
    expect(opener.isConnected).toBe(true);
    expect(opener).toHaveFocus();
  });

  it('6.12-5 the avatar window root draws no browser focus ring (outline none)', async () => {
    const user = userEvent.setup();
    render(<AgentProfilePanel />);
    await user.click(await screen.findByRole('button', { name: 'Show avatar' }));
    const avatar = screen.getByRole('dialog', { name: `Avatar \u2014 ${AGENT_ID}` });

    // Premise: the window root is the box that takes focus (tabindex -1) when an inner layer closes with its button disabled.
    expect(avatar).toHaveAttribute('tabindex', '-1');
    act(() => avatar.focus());
    expect(avatar).toHaveFocus();
    expect(avatar.style.outline).toBe('none');
  });
});
