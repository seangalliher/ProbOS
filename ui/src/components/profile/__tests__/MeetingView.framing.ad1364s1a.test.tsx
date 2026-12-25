/** AD-1364 S1a (#1874): what the call camera shows. MeetingView's own framing moves a real PerspectiveCamera, and
 *  points on the crew member are projected through it to pixels on the tile. */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import * as THREE from 'three';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { useStore } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

const seam = vi.hoisted(() => ({ camera: null as any, onHeadY: null as null | ((crownY: number) => void) }));

vi.mock('@react-three/fiber', () => ({
  Canvas: ({ children, camera }: any) => {
    seam.camera ??= new THREE.PerspectiveCamera(camera.fov, 112 / 132);
    return <div>{children}</div>;
  },
  useFrame: () => {},
  useThree: (select: any) => select({ camera: seam.camera }),
}));
vi.mock('../../../avatars/useFleetAvatarTelemetry', () => ({ useFleetAvatarTelemetry: () => {} }));
vi.mock('../CrewVRM', () => ({
  CrewVRM: (props: any) => { seam.onHeadY = props.onHeadY; return <div data-testid="crew-vrm" />; },
}));

import { MeetingView } from '../MeetingView';

const SCALE_KEY = 'hxi_meeting_gallery_scale';
/** The portrait box's height at scale 1. */
const TILE_PX = 132;
/** From the head bone to the crown. */
const HEAD_M = 0.22;

async function mountTile(scale: number): Promise<void> {
  localStorage.setItem(SCALE_KEY, String(scale));
  useStore.setState({
    agents: new Map([['a1', {
      id: 'a1', agentType: 'crew', callsign: 'Host', displayName: '', pool: 'bridge', state: 'active', confidence: 1,
      trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
    } as unknown as Agent]]),
    chatThreads: new Map([['t1', {
      id: 't1', title: 'Call', participants: ['captain', 'a1'], created_at: 0, last_active_at: 0, metadata: {},
    }]]),
  });
  vi.stubGlobal('fetch', vi.fn(async () => ({
    ok: true, status: 200, json: async () => ({ appearance: { vrm_url: 'Host.vrm' } }),
  })));
  render(<MeetingView threadId="t1" />);
  await screen.findByTestId('crew-vrm');
}

/** Pixels from the top of a tile `tilePx` tall to the point at height `y`. */
function pixelY(y: number, tilePx: number): number {
  seam.camera.updateMatrixWorld();
  return ((1 - new THREE.Vector3(0, y, 0).project(seam.camera).y) / 2) * tilePx;
}

const facePx = (crown: number, tilePx: number): number => pixelY(crown - HEAD_M, tilePx) - pixelY(crown, tilePx);

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.removeItem(SCALE_KEY);
  seam.camera = null;
  seam.onHeadY = null;
  useStore.setState({ agents: new Map(), chatThreads: new Map() });
});

describe('AD-1364 S1a the call camera', () => {
  it.each([
    { scale: 1, least: 50, most: 57, below: 0.5, part: 'chest' },
    { scale: 1.5, least: 66, most: 73, below: 0.59, part: 'midriff' },
    { scale: 2, least: 78, most: 87, below: 0.68, part: 'waist' },
    { scale: 3, least: 118, most: 130, below: 0.68, part: 'waist' },
  ])('F1 at scale $scale the face reads and the $part is in frame', async ({ scale, least, most, below }) => {
    await mountTile(scale);
    const crown = 1.6;
    act(() => { seam.onHeadY!(crown); });
    const tilePx = TILE_PX * scale;
    expect(facePx(crown, tilePx)).toBeGreaterThan(least);
    expect(facePx(crown, tilePx)).toBeLessThan(most);
    expect(pixelY(crown, tilePx) / tilePx, 'space above the crown').toBeGreaterThan(0.03);
    expect(pixelY(crown, tilePx) / tilePx, 'space above the crown').toBeLessThan(0.1);
    expect(pixelY(crown - below, tilePx), 'the lowest point is on the tile').toBeLessThan(tilePx);
  });

  it('F2 a short and a tall member are framed alike, from eye height', async () => {
    await mountTile(1);
    const tops: number[] = [];
    for (const crown of [1.25, 1.9]) {
      act(() => { seam.onHeadY!(crown); });
      expect(seam.camera.position.y).toBeCloseTo(crown - 0.12, 5);
      tops.push(pixelY(crown, TILE_PX));
    }
    expect(tops[1]).toBeCloseTo(tops[0]!, 3);
  });

  it('F3 before the crown is measured the view fits a member of ordinary height', async () => {
    await mountTile(1);
    expect(pixelY(1.54, TILE_PX) / TILE_PX).toBeGreaterThan(0.03);
    expect(pixelY(1.54, TILE_PX) / TILE_PX).toBeLessThan(0.1);
  });

  it('F4 dragging the tile larger widens the view at once', async () => {
    await mountTile(1);
    act(() => { seam.onHeadY!(1.6); });
    const portraitHeight = () => screen.getByTestId('crew-vrm').closest<HTMLElement>('[data-dim]')!.style.height;
    const small = facePx(1.6, TILE_PX);
    expect(portraitHeight(), 'premise: the smallest tile').toBe(`${TILE_PX}px`);
    expect(Number.isFinite(small) && small > 0, 'premise: the face projects onto the tile').toBe(true);
    fireEvent.mouseDown(screen.getByTestId('meeting-resize-handle'), { clientY: 0 });
    fireEvent.mouseMove(window, { clientY: 220 });
    fireEvent.mouseUp(window);
    expect(portraitHeight(), 'the drag doubled the tile').toBe(`${TILE_PX * 2}px`);
    expect(facePx(1.6, TILE_PX * 2)).toBeGreaterThan(78);
    expect(facePx(1.6, TILE_PX * 2)).toBeLessThan(87);
  });
});
