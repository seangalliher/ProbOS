/** AD-1364 S1b (#1874): a body clip moves the bones of a real three-vrm humanoid, and the call status picks the clip.
 *  Replaced: the renderer, the file loader, `fetch`, the fleet telemetry, and the VRM object around the humanoid. The
 *  mixer, the retarget and the humanoid are the real ones. */
import { act, cleanup, render } from '@testing-library/react';
import * as THREE from 'three';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useStore } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

const doubles = vi.hoisted(() => ({
  frames: [] as Array<(state: unknown, delta: number) => void>,
  loads: [] as Array<{ url: string; success: (gltf: unknown) => void }>,
}));

vi.mock('@react-three/fiber', () => ({
  Canvas: ({ children }: any) => <div>{children}</div>,
  useFrame: (callback: (state: unknown, delta: number) => void) => { doubles.frames.push(callback); },
  useThree: (select: any) => select({
    camera: { position: { set: () => {} }, lookAt: () => {}, updateProjectionMatrix: () => {} },
  }),
}));
vi.mock('three/examples/jsm/loaders/GLTFLoader.js', () => ({
  GLTFLoader: class {
    register(): this { return this; }
    load(url: string, success: (gltf: unknown) => void): void { doubles.loads.push({ url, success }); }
  },
}));
vi.mock('../../../avatars/useFleetAvatarTelemetry', () => ({ useFleetAvatarTelemetry: () => {} }));

import { CALL_IDLE, CALL_SPEAKING, type BodyState, type CallStatusKind } from '../callStatus';
import { CrewVRM } from '../CrewVRM';
import { MeetingView } from '../MeetingView';
import { buildPack } from './packRig';
import { buildRig } from './vrmRig';

const AGENT = 'a1';
/** Held poses of one arm about one axis: talking is 1.4 rad from idle, thinking 2. None is within 0.6 rad of the resting
 *  arm, which is turned by 1.2. While the weights of the clips add up to 1, the arm is at the weighted mean. */
const IDLE = { upperarm_l: [0.6, 0.6] } as const;
const TALKING = { upperarm_l: [2, 2] } as const;
const THINKING = { upperarm_l: [2.6, 2.6] } as const;
/** Radians: single-precision tracks give up to about 0.001. */
const SAME = 0.01;

let clock = 0;

interface Show { bodyState?: BodyState; callStatus?: CallStatusKind }

/** Serves the clip list, and the profile that MeetingView asks for. */
function serve(clips: readonly string[]): void {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url === '/api/avatars/animations') {
      return Response.json({ clips: clips.map((name) => ({ name, url: `/clips/${name}` })) });
    }
    if (url === `/api/agent/${AGENT}/profile`) return Response.json({ appearance: { vrm_url: 'Host.vrm' } });
    return new Response(null, { status: 404 });
  }));
}

/** Answers the request for one clip file, once CrewVRM has made it. */
async function deliver(name: string, gltf: unknown): Promise<void> {
  const url = `/clips/${name}`;
  await vi.waitFor(() => {
    expect(doubles.loads.map((load) => load.url), 'premise: the clip was asked for').toContain(url);
  }, { timeout: 4000 });
  await act(async () => { doubles.loads.find((load) => load.url === url)!.success(gltf); });
}

/** Steps `count` frames of 50 ms. */
function step(count: number, each: () => void = () => {}): void {
  for (let i = 0; i < count; i += 1) {
    clock += 50;
    doubles.frames[doubles.frames.length - 1]!({}, 0.05);
    each();
  }
}

async function mountAvatar(facing: 1 | -1, clips: readonly string[], initial: Show = {}) {
  doubles.frames.length = 0;
  doubles.loads.length = 0;
  serve(clips);
  const rig = buildRig(facing);
  const element = (show: Show) => (
    <CrewVRM
      agentId={AGENT} vrmUrl="/avatars/test.vrm" expressionOverrides={{}} onLoadError={vi.fn()}
      signals={{ trust_delta: 0, load: 0, working_state: 'idle', tier3_alert: false } as any} {...show}
    />
  );
  const view = render(element(initial));
  await act(async () => { doubles.loads[0]!.success(rig.gltf); });
  return {
    rig,
    arm: (): THREE.Quaternion => rig.raw('leftUpperArm').quaternion.clone(),
    show: (next: Show): void => { view.rerender(element(next)); },
    unmount: view.unmount,
  };
}

const headYaw = (rig: ReturnType<typeof buildRig>): number =>
  rig.humanoid.getNormalizedBoneNode('head')!.rotation.y - Math.sin((clock / 1000) * 0.6) * 0.03;

beforeEach(() => {
  clock = 1000;
  vi.stubGlobal('performance', { now: () => clock, measure: vi.fn(), getEntriesByName: () => [], clearMeasures: vi.fn() });
  vi.spyOn(console, 'log').mockImplementation(() => {});
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  useStore.setState({ agents: new Map(), chatThreads: new Map() });
});

describe('AD-1364 S1b body clips', () => {
  it('B1 a clip that arrives after its state moves the arm bones, to the same place on a VRM 1 and a VRM 0 model', async () => {
    const reach: THREE.Vector3[] = [];
    for (const facing of [1, -1] as const) {
      const avatar = await mountAvatar(facing, ['talking'], { bodyState: 'talking' });
      step(1);
      const rest = avatar.arm();
      step(3);
      expect(avatar.arm().angleTo(rest), 'premise: no clip yet, the arm is still').toBeLessThan(1e-6);
      await deliver('talking', buildPack().gltf('talking', { upperarm_l: [0, 1.2] }));
      step(10);
      const first = avatar.arm();
      step(4);
      expect(avatar.arm().angleTo(first), `facing ${facing}: turned between two frames`).toBeGreaterThan(0.15);
      reach.push(avatar.rig.world('leftHand').sub(avatar.rig.world('leftUpperArm')));
      avatar.unmount();
    }
    expect(reach[0]!.distanceTo(reach[1]!)).toBeLessThan(1e-3);
  });

  it('B2 a change of state fades to the other clip in 0.3 s, and back', async () => {
    const avatar = await mountAvatar(1, ['idle', 'talking'], { bodyState: 'idle' });
    await deliver('idle', buildPack().gltf('idle', IDLE));
    await deliver('talking', buildPack().gltf('talking', TALKING));
    step(10);
    const idle = avatar.arm();
    avatar.show({ bodyState: 'talking' });
    step(3);
    const middle = avatar.arm();
    step(3);
    const talking = avatar.arm();
    expect(talking.angleTo(idle), 'complete at 0.3 s').toBeCloseTo(1.4, 2);
    expect(middle.angleTo(idle), 'half way at 0.15 s').toBeCloseTo(0.7, 2);
    expect(middle.angleTo(talking), 'half way at 0.15 s').toBeCloseTo(0.7, 2);
    avatar.show({ bodyState: 'idle' });
    step(6);
    expect(avatar.arm().angleTo(idle)).toBeLessThan(SAME);
  });

  it('B3 a state without a clip uses the idle clip, and without that the arms go back to rest', async () => {
    const both = await mountAvatar(1, ['idle', 'talking'], { bodyState: 'idle' });
    step(1);
    const rest = both.arm();
    await deliver('idle', buildPack().gltf('idle', IDLE));
    await deliver('talking', buildPack().gltf('talking', TALKING));
    step(10);
    const idle = both.arm();
    expect(idle.angleTo(rest), 'premise: the idle clip moved the arm').toBeGreaterThan(0.5);
    both.show({ bodyState: 'talking' });
    step(10);
    both.show({ bodyState: 'listening' });
    step(10);
    expect(both.arm().angleTo(idle)).toBeLessThan(SAME);
    both.unmount();

    const one = await mountAvatar(1, ['talking'], { bodyState: 'talking' });
    await deliver('talking', buildPack().gltf('talking', TALKING));
    step(10);
    expect(one.arm().angleTo(rest), 'premise: the talking clip moved the arm').toBeGreaterThan(0.5);
    one.show({ bodyState: 'listening' });
    step(10);
    expect(one.arm().angleTo(rest)).toBeLessThan(SAME);
  });

  it('B4 the head cue and the breathing go on under a clip, whatever the clip does with its head', async () => {
    const avatar = await mountAvatar(1, ['talking'], { bodyState: 'talking', callStatus: 'thinking' });
    step(1);
    const rest = avatar.arm();
    await deliver('talking', buildPack().gltf('talking', { ...TALKING, neck_01: [1, 1], Head: [1, 1] }));
    step(20);
    expect(avatar.arm().angleTo(rest), 'premise: the clip plays').toBeGreaterThan(0.5);
    expect(headYaw(avatar.rig)).toBeCloseTo(0.1, 3);
    const neck = avatar.rig.humanoid.getNormalizedBoneNode('neck')!;
    expect(neck.quaternion.angleTo(new THREE.Quaternion())).toBeLessThan(1e-6);
    const chest = avatar.rig.humanoid.getNormalizedBoneNode('chest')!;
    const sizes: number[] = [];
    step(40, () => { sizes.push(chest.scale.x); });
    expect(Math.max(...sizes) - Math.min(...sizes)).toBeGreaterThan(0.01);
  });

  it('B5 a clip with unknown bone names is named in the console and changes nothing', async () => {
    const avatar = await mountAvatar(1, ['talking'], { bodyState: 'talking', callStatus: 'thinking' });
    step(1);
    const rest = avatar.arm();
    const source = new THREE.Group();
    const bone = new THREE.Object3D();
    bone.name = 'mixamorigLeftArm';
    source.add(bone);
    const track = new THREE.QuaternionKeyframeTrack('mixamorigLeftArm.quaternion', [0, 1], [0, 0, 0, 1, 0, 0, 1, 0]);
    await deliver('talking', { scene: source, animations: [new THREE.AnimationClip('talking', 1, [track])] });
    step(20);
    expect(vi.mocked(console.warn).mock.calls.flat().join(' ')).toContain('clip talking moves no bone');
    expect(avatar.arm().angleTo(rest)).toBeLessThan(SAME);
    expect(headYaw(avatar.rig)).toBeCloseTo(0.1, 3);
  });

  it('B6 without a body state no clip plays', async () => {
    const avatar = await mountAvatar(1, ['idle']);
    step(1);
    const rest = avatar.arm();
    await deliver('idle', buildPack().gltf('idle', IDLE));
    step(10);
    expect(avatar.arm().angleTo(rest)).toBeLessThan(SAME);
    avatar.show({ bodyState: 'idle' });
    step(10);
    expect(avatar.arm().angleTo(rest), 'the clip was there to play').toBeGreaterThan(0.5);
  });

  it('B7 the status of a call moves the bones, through MeetingView', async () => {
    serve(['idle', 'talking']);
    doubles.frames.length = 0;
    doubles.loads.length = 0;
    useStore.setState({
      agents: new Map([[AGENT, {
        id: AGENT, agentType: 'crew', callsign: 'Host', displayName: '', pool: 'bridge', state: 'active', confidence: 1,
        trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
      } as unknown as Agent]]),
      chatThreads: new Map([['t1', {
        id: 't1', title: 'Call', participants: ['captain', AGENT], created_at: 0, last_active_at: 0, metadata: {},
      }]]),
    });
    const rig = buildRig(1);
    const arm = (): THREE.Quaternion => rig.raw('leftUpperArm').quaternion.clone();
    const view = render(<MeetingView threadId="t1" callStatus={{ agentId: AGENT, status: CALL_SPEAKING }} />);
    await act(async () => { await new Promise((resolve) => { setTimeout(resolve, 0); }); });
    expect(doubles.loads.map((load) => load.url)).toEqual(['/api/system/avatars/Host.vrm']);
    await act(async () => { doubles.loads[0]!.success(rig.gltf); });
    await deliver('idle', buildPack().gltf('idle', IDLE));
    await deliver('talking', buildPack().gltf('talking', TALKING));
    step(20);
    const speaking = arm();
    view.rerender(<MeetingView threadId="t1" callStatus={{ agentId: AGENT, status: CALL_IDLE }} />);
    step(20);
    expect(arm().angleTo(speaking)).toBeGreaterThan(1);
  });

  it('B8 a change during a fade goes on from the pose in view, back to the first clip and on to a third', async () => {
    const avatar = await mountAvatar(1, ['idle', 'talking', 'thinking'], { bodyState: 'idle' });
    await deliver('idle', buildPack().gltf('idle', IDLE));
    await deliver('talking', buildPack().gltf('talking', TALKING));
    await deliver('thinking', buildPack().gltf('thinking', THINKING));
    step(10);
    const idle = avatar.arm();
    const turn = (): number => avatar.arm().angleTo(idle);

    avatar.show({ bodyState: 'talking' });
    step(3);
    expect(turn(), 'idle 1/2, talking 1/2').toBeCloseTo(0.7, 2);
    avatar.show({ bodyState: 'idle' });
    step(1);
    expect(turn(), 'back: idle 7/12, talking 5/12').toBeCloseTo((1.4 * 5) / 12, 2);
    step(5);
    expect(turn(), 'back at idle').toBeLessThan(SAME);

    avatar.show({ bodyState: 'talking' });
    step(3);
    expect(turn(), 'idle 1/2, talking 1/2').toBeCloseTo(0.7, 2);
    avatar.show({ bodyState: 'thinking' });
    step(1);
    expect(turn(), 'on: idle 5/12, talking 5/12, thinking 1/6').toBeCloseTo((1.4 * 5) / 12 + 2 / 6, 2);
    step(5);
    expect(turn(), 'at thinking').toBeCloseTo(2, 2);
  });

  it('B9 the neck undoes the turn of the torso, so the head keeps its direction, on a VRM 1 and a VRM 0 model', async () => {
    const torso = { pelvis: [0.2, 0.2], spine_01: [0.3, 0.3], spine_02: [0.2, 0.2], spine_03: [0.2, 0.2] } as const;
    for (const facing of [1, -1] as const) {
      const avatar = await mountAvatar(facing, ['idle'], { bodyState: 'idle' });
      const off = (bone: string): number =>
        avatar.rig.raw(bone).getWorldQuaternion(new THREE.Quaternion()).angleTo(avatar.rig.scene.quaternion);
      await deliver('idle', buildPack().gltf('idle', torso));
      const necks: number[] = [];
      step(10, () => { necks.push(off('neck')); });
      expect(off('upperChest'), `facing ${facing}: premise: the clip turned the torso`).toBeGreaterThan(0.5);
      expect(Math.max(...necks), `facing ${facing}: the neck, during the fade and after`).toBeLessThan(SAME);
      avatar.show({});
      step(10);
      expect(off('upperChest'), `facing ${facing}: the torso is back at rest`).toBeLessThan(SAME);
      expect(off('neck'), `facing ${facing}: the neck too`).toBeLessThan(SAME);
      avatar.unmount();
    }
  });
});
