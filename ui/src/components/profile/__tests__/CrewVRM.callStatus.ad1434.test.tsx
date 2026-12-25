/** AD-1434 (#2261): the avatar's head and eye cues. The loader and the render loop are replaced, as in
 *  CrewVRM.mouthClock.bf931.test.tsx: a case hands the component a small model and steps its frames on a fake clock. */
import { act, cleanup, render } from '@testing-library/react';
import * as THREE from 'three';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const doubles = vi.hoisted(() => ({
  frames: [] as Array<(state: unknown, delta: number) => void>,
  loads: [] as Array<(gltf: unknown) => void>,
  speech: new Set<(event: any) => void>(),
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
vi.mock('../../../audio/voice', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../audio/voice')>()),
  onSpeechEvent: (listener: (event: any) => void) => {
    doubles.speech.add(listener);
    return () => { doubles.speech.delete(listener); };
  },
  getActiveAudioTimeMs: () => null,
}));

import type { CallStatusKind } from '../callStatus';
import { easeCue, headCueTarget, restCue } from '../callStatusCues';
import { CrewVRM } from '../CrewVRM';

const AGENT = 'cue-agent';
const MORPHS = ['Fcl_MTH_A', 'Fcl_MTH_I', 'Fcl_MTH_U', 'Fcl_MTH_E', 'Fcl_MTH_O', 'Fcl_ALL_Sorrow'];
const SIGNALS = { trust_delta: 0, load: 0, working_state: 'idle', tier3_alert: false } as const;
const FRAME_MS = 50;

let clock = 0;

/** The look on a rig whose eyes are expressions, as three-vrm 3.5.2 applies it (three-vrm-core.module.js:2553-2569,
 *  :2689-2697, :2839-2846): a written angle is applied once, at the next update. Vertical only, without a range map. */
class LookAt {
  writes = 0;
  private y = 0;
  private p = 0;
  private dirty = false;
  get yaw(): number { return this.y; }
  set yaw(value: number) { this.writes += 1; this.dirty = true; this.y = value; }
  get pitch(): number { return this.p; }
  set pitch(value: number) { this.writes += 1; this.dirty = true; this.p = value; }
  update(weights: Map<string, number>): void {
    if (!this.dirty) return;
    this.dirty = false;
    weights.set('lookUp', Math.max(0, -this.p) / 90);
    weights.set('lookDown', Math.max(0, this.p) / 90);
  }
}

/** `load`: the signal that makes CrewVRM raise the lookUp expression when it is above 0.5. */
async function mountAvatar(metaVersion: '0' | '1', status?: CallStatusKind, load = 0) {
  doubles.frames.length = 0;
  doubles.loads.length = 0;
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.2, 0.2), new THREE.MeshBasicMaterial());
  mesh.morphTargetDictionary = Object.fromEntries(MORPHS.map((name, index) => [name, index]));
  mesh.morphTargetInfluences = MORPHS.map(() => 0);
  const head = new THREE.Object3D();
  const lookAt = new LookAt();
  const scene = new THREE.Group();
  scene.add(mesh);
  const arm = new THREE.Object3D(); // AD-1364: a bone a clip can move
  arm.name = 'Normalized_arm';
  scene.add(arm);
  const weights = new Map<string, number>();
  const vrm = {
    scene, lookAt, meta: { metaVersion },
    expressionManager: { expressions: [], setValue: (name: string, weight: number) => { weights.set(name, weight); } },
    update: () => { lookAt.update(weights); },
    humanoid: {
      getNormalizedBoneNode: (name: string) => (name === 'head' ? head : name === 'leftUpperArm' ? arm : null),
    },
  };
  const element = (callStatus?: CallStatusKind, bodyState?: 'talking') => (
    <CrewVRM
      agentId={AGENT} vrmUrl="/avatars/test.vrm" expressionOverrides={{}} signals={{ ...SIGNALS, load } as any}
      onLoadError={vi.fn()} restingExpression="focused" callStatus={callStatus} bodyState={bodyState}
    />
  );
  const view = render(element(status));
  expect(doubles.loads, 'premise: the model was asked for').toHaveLength(1);
  await act(async () => { doubles.loads[0]!({ scene, userData: { vrm } }); });
  return {
    ...view, head, arm, lookAt, mesh, weights,
    setStatus: (next?: CallStatusKind, body?: 'talking') => view.rerender(element(next, body)),
  };
}

/** Steps `count` frames of `frameMs`; `each` runs after every one. */
function step(count: number, each: () => void = () => {}, frameMs = FRAME_MS): void {
  for (let i = 0; i < count; i += 1) {
    clock += frameMs;
    doubles.frames[doubles.frames.length - 1]!({}, frameMs / 1000);
    each();
  }
}

/** The head's pitch and yaw without the idle movement CrewVRM adds. */
const cuePitch = (head: THREE.Object3D): number => head.rotation.x - Math.sin((clock / 1000) * 1.4) * 0.015;
const cueYaw = (head: THREE.Object3D): number => head.rotation.y - Math.sin((clock / 1000) * 0.6) * 0.03;

beforeEach(() => {
  clock = 1000;
  vi.stubGlobal('performance', { now: () => clock, measure: vi.fn(), getEntriesByName: () => [], clearMeasures: vi.fn() });
  vi.stubGlobal('fetch', vi.fn(async () => Response.json({ clips: [] })));
  vi.spyOn(console, 'log').mockImplementation(() => {});
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});

afterEach(() => {
  cleanup();
  doubles.speech.clear();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('AD-1434 the call-status cues', () => {
  it('V1 each status has its pose', () => {
    const at = (kind: CallStatusKind | undefined, age: number) => headCueTarget(kind, age, restCue());
    for (const kind of [undefined, 'idle', 'speaking', 'failed'] as const) {
      for (const age of [0, 0.4, 5.4]) expect(at(kind, age), `${kind} at ${age}`).toEqual(restCue());
    }
    expect(at('heard', 0.4).pitch).toBeCloseTo(0.2, 5);
    expect(at('heard', 1)).toEqual(restCue());
    expect(at('listening', 1)).toEqual({ ...restCue(), roll: 0.07 });
    expect(at('listening', 5.4).pitch).toBeCloseTo(0.07, 5);
    const aside = at('thinking', 1);
    expect(aside.eyeYaw).toBeGreaterThan(0);
    expect(aside.eyePitch, 'up').toBeLessThan(0);
    expect(aside.yaw).toBeGreaterThan(0);
    expect(at('thinking', 4)).toEqual(aside);
    expect(at('still_thinking', 1)).toEqual(aside);
    expect(at('still_thinking', 4), 'looks back at the Captain').toEqual(restCue());
    expect(at('still_thinking', 6)).toEqual(aside);
    const eased = restCue();
    easeCue(eased, aside, 0.05);
    expect(eased.eyeYaw).toBeGreaterThan(0);
    expect(eased.eyeYaw).toBeLessThan(aside.eyeYaw);
  });

  it('V2 heard nods down once, on a VRM 1 and on a VRM 0 model', async () => {
    for (const [metaVersion, down] of [['1', 1], ['0', -1]] as const) {
      const avatar = await mountAvatar(metaVersion, 'heard');
      const samples: number[] = [];
      step(20, () => { samples.push(down * cuePitch(avatar.head)); });
      expect(Math.max(...samples), `VRM ${metaVersion}`).toBeGreaterThan(0.08);
      expect(Math.min(...samples), `VRM ${metaVersion}`).toBeGreaterThan(-0.001);
      step(20);
      expect(Math.abs(cuePitch(avatar.head)), `VRM ${metaVersion} rests`).toBeLessThan(0.001);
      avatar.unmount();
    }
  });

  it('V3 thinking turns the head and the eyes aside, and the cue leaves with the status', async () => {
    for (const [metaVersion, facing] of [['1', 1], ['0', -1]] as const) {
      const avatar = await mountAvatar(metaVersion, 'thinking');
      step(20);
      expect(cueYaw(avatar.head), metaVersion).toBeCloseTo(0.1, 3);
      expect(avatar.head.rotation.z, metaVersion).toBeCloseTo(facing * 0.04, 3);
      expect(avatar.lookAt.yaw, metaVersion).toBeCloseTo(45, 1);
      expect(avatar.lookAt.pitch, metaVersion).toBeCloseTo(-35, 1);
      avatar.setStatus(undefined);
      step(30);
      expect(cueYaw(avatar.head), metaVersion).toBeCloseTo(0, 3);
      expect(avatar.lookAt.yaw, metaVersion).toBeCloseTo(0, 1);
      const writes = avatar.lookAt.writes;
      step(5);
      expect(avatar.lookAt.writes, `${metaVersion}: at rest nothing is written`).toBe(writes);
      avatar.unmount();
    }
  });

  it('V4 without a status the eyes are never written and the head only sways', async () => {
    const avatar = await mountAvatar('1');
    step(20, () => {
      expect(cuePitch(avatar.head)).toBeCloseTo(0, 6);
      expect(cueYaw(avatar.head)).toBeCloseTo(0, 6);
    });
    expect(avatar.lookAt.writes).toBe(0);
  });

  it('V5 the mouth moves the same with and without a cue, and the resting expression keeps its weight', async () => {
    const run = async (status?: CallStatusKind): Promise<number[][]> => {
      clock = 1000;
      const avatar = await mountAvatar('1', status);
      expect(doubles.speech.size, 'premise: the avatar listens for speech').toBeGreaterThan(0);
      act(() => {
        for (const listener of [...doubles.speech]) {
          listener({ type: 'start', agent_id: AGENT, utterance: { text: 'Okay, ready when you are.', rate: 1 } });
        }
      });
      const samples: number[][] = [];
      step(20, () => { samples.push([...avatar.mesh.morphTargetInfluences!]); });
      avatar.unmount();
      return samples;
    };
    const plain = await run();
    expect(plain.some((weights) => weights.slice(0, 5).some((weight) => weight > 0)), 'premise: it spoke').toBe(true);
    const cued = await run('thinking');
    expect(cued).toEqual(plain);
    expect(cued.every((weights) => weights[5] === 1)).toBe(true);
  });

  it('V6 eyes at rest leave the look to the signals, and one long frame still brings them back', async () => {
    for (const kind of [undefined, 'idle', 'speaking', 'listening'] as const) {
      const resting = await mountAvatar('1', kind, 1);
      step(5);
      expect(resting.weights.get('lookUp'), `${kind}: the load signal's look`).toBe(0.3);
      expect(resting.lookAt.writes, `${kind}: nothing is written`).toBe(0);
      resting.unmount();
    }
    const avatar = await mountAvatar('1', 'thinking', 1);
    step(20);
    expect(avatar.weights.get('lookUp'), 'the cue has the eyes while it moves them').toBeGreaterThan(0.3);
    avatar.setStatus('idle');
    step(1, undefined, 5000); // a page in the background draws no frame, so the next one is long
    expect(avatar.lookAt.yaw).toBeCloseTo(0, 5);
    expect(avatar.lookAt.pitch).toBeCloseTo(0, 5);
    step(2);
    expect(avatar.weights.get('lookUp'), 'and the signal has them back').toBe(0.3);
  });

  // AD-1364 S1b changed this case. It pinned that a clip releases the cue, because a clip was meant to own the head. A
  // clip now moves the body only, so the cue stays.
  it('V7 a body clip keeps the head and eye cue', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Response.json({ clips: [{ name: 'talking', url: '/clip.glb' }] })));
    const avatar = await mountAvatar('1', 'thinking');
    await vi.waitFor(() => {
      expect(doubles.loads, 'premise: the clip was asked for').toHaveLength(2);
    }, { timeout: 4000 });
    const source = new THREE.Group();
    const bone = new THREE.Object3D();
    bone.name = 'upperarm_l';
    source.add(bone);
    const held = new THREE.QuaternionKeyframeTrack('upperarm_l.quaternion', [0, 1], [0, 0, 0, 1, 0, 0, 0, 1]);
    await act(async () => {
      doubles.loads[1]!({ scene: source, animations: [new THREE.AnimationClip('talking', 1, [held])] });
    });
    const resting = avatar.arm.quaternion.clone();
    avatar.setStatus('thinking', 'talking');
    step(20);
    expect(avatar.arm.quaternion.angleTo(resting), 'premise: the clip has the arm').toBeGreaterThan(1);
    expect(avatar.lookAt.yaw).toBeCloseTo(45, 1);
    expect(avatar.lookAt.pitch).toBeCloseTo(-35, 1);
    expect(cueYaw(avatar.head)).toBeCloseTo(0.1, 3);
  });
});
