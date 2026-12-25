/** AD-1364 S1a (#1874): the wider call view shows the arms, so they must hang down whichever way the rig faces. */
import { act, cleanup, render } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const doubles = vi.hoisted(() => ({
  frames: [] as Array<(state: unknown, delta: number) => void>,
  loads: [] as Array<(gltf: unknown) => void>,
}));

vi.mock('@react-three/fiber', () => ({
  useFrame: (callback: (state: unknown, delta: number) => void) => { doubles.frames.push(callback); },
}));
vi.mock('three/examples/jsm/loaders/GLTFLoader.js', () => ({
  GLTFLoader: class {
    register(): this { return this; }
    load(_url: string, success: (gltf: unknown) => void): void { doubles.loads.push(success); }
  },
}));

import { CrewVRM } from '../CrewVRM';
import { buildRig } from './vrmRig';

beforeEach(() => {
  doubles.frames.length = 0;
  doubles.loads.length = 0;
  vi.stubGlobal('fetch', vi.fn(async () => Response.json({ clips: [] })));
  vi.spyOn(console, 'log').mockImplementation(() => {});
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('AD-1364 S1a the resting arms', () => {
  it.each([
    { model: 'VRM 1', facing: 1 as const },
    { model: 'VRM 0', facing: -1 as const },
  ])('A1 they hang at the sides on a $model model', async ({ facing }) => {
    const rig = buildRig(facing);
    expect(rig.world('leftHand').y, 'premise: a T-pose').toBeCloseTo(rig.world('leftUpperArm').y, 5);
    render(
      <CrewVRM
        agentId="a1" vrmUrl="/avatars/test.vrm" expressionOverrides={{}} onLoadError={vi.fn()}
        signals={{ trust_delta: 0, load: 0, working_state: 'idle', tier3_alert: false } as any}
      />,
    );
    await act(async () => { doubles.loads[0]!(rig.gltf); });
    doubles.frames[doubles.frames.length - 1]!({}, 0.05);
    for (const side of ['left', 'right']) {
      const drop = rig.world(`${side}UpperArm`).y - rig.world(`${side}Hand`).y;
      expect(drop, `${side} hand below its shoulder, in metres`).toBeGreaterThan(0.35);
    }
  });
});
