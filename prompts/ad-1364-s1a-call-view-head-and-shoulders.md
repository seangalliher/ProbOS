# AD-1364 S1a: The call shows the crew member's head and shoulders, and to the waist on a larger tile

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25 (revision 1, call `w23-1874-s1a-rev1`, after round 1 of the contract review: section 2's spans are nominal, F1 gains scale 1.5, F4's premises, Run B's eleventh file, row 9; no production block changed)

- **Status:** ready for contract review
- **Dependencies:** AD-1434. Base: `refs/review/w10-base` `db25e24b2`.
- **Anchored on:** #1874 (stays open)
- **Estimated tests:** 9 new cases in two new files; no existing test edited
- **Save as:** `prompts/ad-1364-s1a-call-view-head-and-shoulders.md`

## 0. Scope

| Key | File | Blocks |
|---|---|---|
| MV | `ui/src/components/profile/MeetingView.tsx` | MV-E1, MV-E2 |
| VR | `ui/src/components/profile/CrewVRM.tsx` | VR-E1, VR-E2 |

UI only. Nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/`.

## 1. Problem

The call camera stands 0.85 m away with a 28 degree view (`MeetingView.tsx:66`, `:183`). It shows 0.424 m: the face. Arms and hands are out of frame, so a body pose could not be seen.

A wider view also shows the resting arms. `applyAPose` (`CrewVRM.tsx:137-154`) lowers them with one fixed sign. That is right when the left arm lies along +X. A rig that faces -Z (VRM 0) has its left arm along -X, and the same sign raises it.

## 2. Solution

1. **The view.** Its nominal height is 0.55 m at scale 1 and 0.72 m from scale 2 on, linear between. Nominal means what a level camera would show at the same distance. The tilt of rule 3 makes the real height slightly larger (the table below).
2. **The crown** (the measured top of the head, AD-964) sits about 0.035 m below the top of the tile. The constant is 0.04 m, and the tilt takes about 5 mm of it. Until the crown is measured, 1.54 m is used, which is the old default face height plus the head drop.
3. **Eye height.** The camera stands level with the face (crown minus 0.12 m) and tilts down, so the member's eyes meet the viewer's.
4. **Every crew tile** uses this view, in 1:1 and group calls.
5. **Arms.** The side the left arm lies on in the T-pose decides the sign. It is read from the rig, not from the file's version.

Face height is the projected distance from the head bone to the crown. For 0.22 m, computed by projection through the tilted camera (the contract's reviewer computed the same pixels independently):

| Scale | Before | After | Ratio | Real height shown at the avatar | Real space above the crown |
|---|---|---|---|---|---|
| 1 | 68 px | about 53 px | 0.78 | 0.556 m | 0.036 m |
| 1.5 | 103 px | about 70 px | 0.68 | 0.645 m | 0.035 m |
| 2 | 137 px | about 82 px | 0.60 | 0.735 m | 0.035 m |
| 3 | 205 px | about 124 px | 0.60 | 0.735 m | 0.035 m |

### Rejected

- **One waist view at every scale:** the face falls to about 40 px at scale 1.
- **A taller 1:1 tile:** pushes more of it below the fold.
- **A change to the call view's layout:** a separate problem (section 9).
- **A wider lens:** the same view with more distortion near the edges.
- **A camera level with the chest:** the member would look over the viewer's head.
- **Solving the tilted view for an exact height:** more arithmetic to move the crown by about 5 mm.
- **The sign from `metaVersion`:** commit `516437e2a` shows that naming the version misled once already; the rig says it directly.

## 3. The change

### MV

**MV-E1** (M2)

```
<<<<<<< SEARCH
// avatar's head. AD-964: the target is now PER-AVATAR — ``targetY`` is the
// face-center height (the measured crown minus a fixed head-center drop), so a
// tall and a short crew member each show a centered head instead of a fixed
// 1.42 crop. Until the crown is measured it defaults to ~1.42 (prior framing).
// The camera is moved level with the target (preserving the original gentle
// downward tilt and viewing distance) AND aimed at it. Pure side-effect.
const _HEAD_CENTER_DROP = 0.12; // crown → head/face center (≈ half a head)
const _DEFAULT_FACE_Y = 1.42;   // fallback face height before measurement (AD-947)

function FaceFraming({ targetY }: { targetY: number }) {
  const camera = useThree((s) => s.camera);
  useEffect(() => {
    camera.position.set(0, targetY + 0.03, 0.85);
    camera.lookAt(0, targetY, 0);
    camera.updateProjectionMatrix();
  }, [camera, targetY]);
  return null;
}
=======
// avatar's head. AD-964: the framing is PER-AVATAR, from the measured crown,
// so a tall and a short crew member are framed alike.
// AD-1364 S1a: the view takes in the body: head and shoulders on the smallest
// tile, to the waist from twice that size. The camera stays level with the
// face, so the member's eyes meet the viewer's, and tilts down.
const _HEAD_CENTER_DROP = 0.12; // crown → head/face center (≈ half a head)
const _DEFAULT_CROWN_Y = 1.54;  // crown height before measurement
const _CALL_FOV = 28;
const _VIEW_SMALL_M = 0.55;
const _VIEW_LARGE_M = 0.72;
const _HEADROOM_M = 0.04;

function CallFraming({ crownY, scale }: { crownY: number; scale: number }) {
  const camera = useThree((s) => s.camera);
  useEffect(() => {
    const view = _VIEW_SMALL_M + (_VIEW_LARGE_M - _VIEW_SMALL_M) * Math.min(1, scale - 1);
    const distance = view / (2 * Math.tan((_CALL_FOV * Math.PI) / 360));
    camera.position.set(0, crownY - _HEAD_CENTER_DROP, distance);
    camera.lookAt(0, crownY + _HEADROOM_M - view / 2, 0);
    camera.updateProjectionMatrix();
  }, [camera, crownY, scale]);
  return null;
}
>>>>>>> REPLACE
```

**MV-E2** (M2)

```
<<<<<<< SEARCH
          <Canvas camera={{ position: [0, 1.45, 0.85], fov: 28 }} flat frameloop="always">
            <FaceFraming targetY={headTopY != null ? headTopY - _HEAD_CENTER_DROP : _DEFAULT_FACE_Y} />
=======
          <Canvas camera={{ position: [0, 1.42, 1.1], fov: _CALL_FOV }} flat frameloop="always">
            <CallFraming crownY={headTopY ?? _DEFAULT_CROWN_Y} scale={scale} />
>>>>>>> REPLACE
```

### VR

**VR-E1** (M2)

```
<<<<<<< SEARCH
/** Set a relaxed A-pose so VRMs without an animation clip don't ship as
=======
/** AD-1364: whether the rig faces away from the camera before `rotateVRM0` turns it (VRM 0). In the T-pose its left
 *  arm then lies along -X, and rotations about X and Z change sign. Read from the rig, not from the file's version. */
function facesBack(vrm: VRM): boolean {
  const elbow = vrm.humanoid?.getNormalizedBoneNode(VRMHumanBoneName.LeftLowerArm);
  return elbow ? elbow.position.x < 0 : false;
}

/** Set a relaxed A-pose so VRMs without an animation clip don't ship as
>>>>>>> REPLACE
```

**VR-E2** (M2)

```
<<<<<<< SEARCH
  // Z-rotation on shoulders pulls arms down. Sign convention varies by VRM
  // exporter — for VRoid/most VRM 0.x the LEFT upper arm needs negative Z and
  // the RIGHT needs positive Z (the opposite of T-pose intuition).
  set(VRMHumanBoneName.LeftUpperArm, 0, 0, -1.2);
  set(VRMHumanBoneName.RightUpperArm, 0, 0, 1.2);
  set(VRMHumanBoneName.LeftLowerArm, 0, -0.15, -0.1);
  set(VRMHumanBoneName.RightLowerArm, 0, 0.15, 0.1);
  // Slight shoulder relax.
  set(VRMHumanBoneName.LeftShoulder, 0, 0, -0.05);
  set(VRMHumanBoneName.RightShoulder, 0, 0, 0.05);
=======
  // A left arm along +X comes down with a negative Z rotation, one along -X with a positive one.
  const side = facesBack(vrm) ? -1 : 1;
  set(VRMHumanBoneName.LeftUpperArm, 0, 0, -1.2 * side);
  set(VRMHumanBoneName.RightUpperArm, 0, 0, 1.2 * side);
  set(VRMHumanBoneName.LeftLowerArm, 0, -0.15, -0.1 * side);
  set(VRMHumanBoneName.RightLowerArm, 0, 0.15, 0.1 * side);
  // Slight shoulder relax.
  set(VRMHumanBoneName.LeftShoulder, 0, 0, -0.05 * side);
  set(VRMHumanBoneName.RightShoulder, 0, 0, 0.05 * side);
>>>>>>> REPLACE
```

## 4. Tests

| Key | File |
|---|---|
| TH | `ui/src/components/profile/__tests__/vrmRig.ts` (new helper; S1b's tests use it too) |
| T1 | `ui/src/components/profile/__tests__/MeetingView.framing.ad1364s1a.test.tsx` (new) |
| T2 | `ui/src/components/profile/__tests__/CrewVRM.arms.ad1364s1a.test.tsx` (new) |

- stage `tests` = TH, T1, T2

| Case | Proves | On the base |
|---|---|---|
| F1 (scales 1, 1.5, 2, 3) | the face's height in pixels; the crown near the top; the chest (scale 1), the midriff (1.5) or the waist (2 and 3) in frame. Scale 1.5 shows that the view grows evenly, not in a step | red: 68, 103, 137 and 205 px |
| F2 | a short and a tall member are framed alike, from eye height | red: the camera is 0.09 m below the crown, not 0.12 m |
| F3 | the framing before the crown is measured | red: the crown is 22% down the tile |
| F4 | dragging the tile larger widens the view at once | red: 137 px at scale 2, on the case's last line; its premises and the drag pass |
| A1 (VRM 1, VRM 0) | the hands hang below the shoulders | VRM 0 red: the hands are above. VRM 1 is a green guard |

T1 projects points through a real `PerspectiveCamera`, so its pixels are the browser's for a model at the origin. T2 uses three-vrm's own `VRMHumanoid`. Neither sees a rendered picture.

**TH (new file `ui/src/components/profile/__tests__/vrmRig.ts`):** (M1)

```ts
/** AD-1364 (#1874): a small humanoid on three-vrm's own `VRMHumanoid`. A T-pose skeleton whose bones are named as an
 *  exporter names them, not by their VRM role, so a track must name the real node to move anything. */
import { VRMHumanoid } from '@pixiv/three-vrm';
import * as THREE from 'three';

/** Name, parent, and offset from the parent in metres, for a body that faces +Z. */
export type Bone = readonly [name: string, parent: string | null, offset: readonly [number, number, number]];

const limbs = (side: 'left' | 'right', x: 1 | -1): Bone[] => [
  [`${side}Shoulder`, 'upperChest', [0.03 * x, 0.08, 0]],
  [`${side}UpperArm`, `${side}Shoulder`, [0.09 * x, 0, 0]],
  [`${side}LowerArm`, `${side}UpperArm`, [0.25 * x, 0, 0]],
  [`${side}Hand`, `${side}LowerArm`, [0.22 * x, 0, 0]],
  [`${side}UpperLeg`, 'hips', [0.09 * x, -0.05, 0]],
  [`${side}LowerLeg`, `${side}UpperLeg`, [0, -0.42, 0]],
  [`${side}Foot`, `${side}LowerLeg`, [0, -0.42, 0]],
];

export const BONES: readonly Bone[] = [
  ['hips', null, [0, 0.95, 0]],
  ['spine', 'hips', [0, 0.1, 0]],
  ['chest', 'spine', [0, 0.12, 0]],
  ['upperChest', 'chest', [0, 0.12, 0]],
  ['neck', 'upperChest', [0, 0.12, 0]],
  ['head', 'neck', [0, 0.08, 0]],
  ...limbs('left', 1),
  ...limbs('right', -1),
];

/** `facing` 1 is a VRM 1 model (it faces +Z), -1 a VRM 0 model (it faces -Z until `rotateVRM0` turns it). */
export function buildRig(facing: 1 | -1) {
  const nodes = new Map<string, THREE.Object3D>();
  const scene = new THREE.Group();
  for (const [name, parent, [x, y, z]] of BONES) {
    const node = new THREE.Object3D();
    node.name = `J_Bip_${name}`;
    node.position.set(facing * x, y, facing * z);
    (parent === null ? scene : nodes.get(parent)!).add(node);
    nodes.set(name, node);
  }
  const bones = Object.fromEntries([...nodes].map(([name, node]) => [name, { node }]));
  const humanoid = new VRMHumanoid(bones as unknown as ConstructorParameters<typeof VRMHumanoid>[0]);
  scene.add(humanoid.normalizedHumanBonesRoot);
  const vrm = {
    scene, humanoid, meta: { metaVersion: facing === 1 ? '1' : '0' }, expressionManager: null,
    update: () => { humanoid.update(); },
  };
  return {
    scene,
    humanoid,
    raw: (name: string): THREE.Object3D => nodes.get(name)!,
    world: (name: string): THREE.Vector3 => nodes.get(name)!.getWorldPosition(new THREE.Vector3()),
    /** What `GLTFLoader` hands `CrewVRM` for an avatar file. */
    gltf: { scene, userData: { vrm } },
  };
}
```

**T1 (new file `ui/src/components/profile/__tests__/MeetingView.framing.ad1364s1a.test.tsx`):** (M1)

```tsx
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
```

**T2 (new file `ui/src/components/profile/__tests__/CrewVRM.arms.ad1364s1a.test.tsx`):** (M1)

```tsx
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
```

## 5. Enumeration

| What | Search | Result |
|---|---|---|
| Users of `FaceFraming` | Grep in `ui/src` | `MeetingView.tsx:63`, `:184`; the other hits are comments in test doubles |
| Tests that use the real `MeetingView` or `CrewVRM` module: they render it, directly or through `ProfileChatTab`, or import its helpers (`lipSyncTrack.crewVRM` and `CrewVRM.expressionResting` only import) | AD-1434's section 5, plus its own three; Grep `meeting_active: true` in the test files | eleven: `lipSyncTrack.crewVRM`, `MeetingView.captain`, `.reducedMotion`, `.speaking`, `MeetingView`, `CrewVRM.expressionResting`, `CrewVRM.mouthClock.bf931`, `CrewVRM.realAudioFallback`, `MeetingView.callStatus.ad1434`, `CrewVRM.callStatus.ad1434`, `ProfileChatTab.callStatus.ad1434` |
| Camera doubles those tests supply | read | `position.set`, `lookAt`, `updateProjectionMatrix`, or badges only; the new effect calls no other method |
| Python tests that read these files | Grep `CrewVRM\|MeetingView\|canvas/animation` in `tests/` | none |

## 6. Mutation table

Each `old` is one line and occurs once in its file at stage `final`. In the last column, a case with brackets names one instance; a case without them means every instance.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | MV | `const _VIEW_SMALL_M = 0.55;` | `const _VIEW_SMALL_M = 0.42;` | F1 (scale 1), F1 (scale 1.5) |
| 2 | MV | `const _VIEW_LARGE_M = 0.72;` | `const _VIEW_LARGE_M = 0.55;` | F1 (scale 1.5), F1 (scale 2), F1 (scale 3), F4 |
| 3 | MV | `const _HEADROOM_M = 0.04;` | `const _HEADROOM_M = 0.2;` | F1, F3 |
| 4 | MV | `const _DEFAULT_CROWN_Y = 1.54;  // crown height before measurement` | `const _DEFAULT_CROWN_Y = 1.2;` | F3 |
| 5 | MV | `    camera.position.set(0, crownY - _HEAD_CENTER_DROP, distance);` | `    camera.position.set(0, crownY - view / 2, distance);` | F2 |
| 6 | MV | `  }, [camera, crownY, scale]);` | `  }, [camera, crownY]);` | F4 |
| 7 | MV | `            <CallFraming crownY={headTopY ?? _DEFAULT_CROWN_Y} scale={scale} />` | `            <CallFraming crownY={_DEFAULT_CROWN_Y} scale={scale} />` | F1, F2 |
| 8 | VR | `  const side = facesBack(vrm) ? -1 : 1;` | `  const side = 1;` | A1 (VRM 0) |
| 9 | MV | `    const view = _VIEW_SMALL_M + (_VIEW_LARGE_M - _VIEW_SMALL_M) * Math.min(1, scale - 1);` | `    const view = scale >= 2 ? _VIEW_LARGE_M : _VIEW_SMALL_M;` | F1 (scale 1.5) |

No row covers the camera's first position in the `Canvas` prop: the framing effect replaces it. If a row survives, report it to the Architect.

## 7. Milestones

One Builder delegation. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

| Run | Files |
|---|---|
| A | T1, T2 |
| B | the eleven files of section 5's second row |

| Step | Do | Oracle |
|---|---|---|
| M1 | Run B on the base; write TH, T1, T2; Run A | B passes, with each file's `not wrapped in act` count recorded. A: 8 red, 1 green (A1 on VRM 1). F4 fails on its last line, at about 137 px, not on a premise |
| M2 | apply MV and VR; Runs A and B; `tsc -b` | A: 9 pass; B as before; no type error |
| Campaign | the orchestrator, section 6 | 9 rows killed |
| M3 | tracking | ledger check exits 0 |

No `not wrapped in act` line is expected in Run A, and no change in Run B.

**Every measurement names its tree** in the Build notes. If main is merged after a check, say which checks are of the earlier tree.

## 8. What does not change

- The tile's size, its text, its ring, and the call view's layout.
- `CrewAvatarPopout.tsx`: it has its own camera, and scrolling zooms it out to 3 m.
- `bodyState`, clips, the head and eye cues, lip sync, and expressions.

## 9. Follow-ups (not here)

- With the chat shown at its default height, the call view is 59 px tall at 390x844 and 93 px at 1280x800 (AD-1434's Build notes), so most of a tile is below the fold. The fix belongs to `ProfileChatTab`'s layout.
- S1b plays the body clips.

## 10. Review brief

Verify these properties, and class each finding as ordinary reach or injected-only.

1. The framing depends only on the measured crown and the tile's scale, and follows a change of either.
2. The camera's height gives eye contact: it equals the face's height, not the view's centre.
3. The arm sign is read from the rig, and a model whose left arm lies along +X gets the same angles as before.
4. A model without a left lower arm, or a double without a humanoid, behaves as before.

## 11. Tracking

- **Build notes:** append to this prompt.
- **PROGRESS.md:** a top entry for AD-1364 S1a. Its heading must not hold the word `open` in its first 120 characters.
- **DECISIONS.md**, under `## Era V`, ASCII: `### AD-1364 S1a -- the call shows head and shoulders, and to the waist on a larger tile (<date>, #1874)`.
- `gen_ad_ledger.py` without `--online`, then `--check` exits 0.
- A comment on #1874.

## 12. PR text and checks

- UI only: the Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- S1a and S1b may share one pull request and one gate. Title if they do: `HXI: a call shows head and shoulders, and the body moves with the call's status`. Title for S1a alone: `HXI: a call shows the crew member's head and shoulders`.
- The body ends with `Refs #1874`, with no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.

**Orchestrator, in Chromium** (lab tree with a real `node_modules`; `VRM1_Constraint_Twist_Sample.vrm` served by a route; never the live data directory). To read the model, serve `CrewVRM.tsx` with `vrmRef.current = vrm;` followed by `window.__probeVrm = vrm;`, as wave 9's probe did for the voice module.

| Check | Must hold | A failure reads like |
|---|---|---|
| Premise | on the base the face (head bone to crown) is 60 px or more at scale 1 | the probe measures the wrong points |
| Face at scales 1, 2, 3 | after divided by before is 0.73 to 0.83, then 0.55 to 0.65 twice | the crown was not measured, or the scale is ignored |
| Body | the upper chest bone is on the tile at scale 1, the spine bone at scale 2 | the view is too narrow |
| Arms | each hand bone is at least 0.3 m below its upper arm bone | the arms are up |
| Wave 9's cue probe, scale 1 | Thinking and Listening still measure twice the idle spread | the cues no longer read; report the frames, and the Architect changes the constants |
| `ui/e2e/meeting-avatars.spec.ts` | the same results as on the base | a regression |

If a VRM 0 file is at hand, repeat the arms check with it. If none is, say so in the Build notes.

**The Captain:** in a 1:1 call, choose Hide chat. On the smallest tile, see head and shoulders with the arms down. Drag the handle down and see the view reach the waist.

## 13. Acceptance criteria

- [ ] The 9 new cases pass; Run B passes with no existing test edited.
- [ ] All 9 campaign rows are killed.
- [ ] `tsc -b` and the whole UI suite pass; the broad gate is green with a receipt.
- [ ] The Chromium table is recorded with its numbers.
- [ ] No file outside sections 0 and 4 and the trackers changed.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** AD-947 and AD-964 (the camera follows the head), AD-974 (the scale), and AD-1434 (cues measured at the old framing).

**External.** None searched for the framing: it is geometry on this application's own tile.

**Blind spots**

- Smaller faces make the cues smaller. The Chromium table measures that.
- The crown includes hair, so a tall hairstyle lowers the face in the frame, as today.
- The face is a few centimetres nearer than the plane the numbers use, so it draws slightly larger.

## 15. Verified Against Codebase (2026-12-24, base `db25e24b2`)

```
MeetingView.tsx:63    function FaceFraming({ targetY }: { targetY: number }) {
MeetingView.tsx:183   <Canvas camera={{ position: [0, 1.45, 0.85], fov: 28 }} flat frameloop="always">
MeetingView.tsx:184   <FaceFraming targetY={headTopY != null ? headTopY - _HEAD_CENTER_DROP : _DEFAULT_FACE_Y} />
MeetingView.tsx:145   const innerH = Math.round(132 * scale);
MeetingView.tsx:181   <div data-dim={dim ? 'true' : 'false'} style={innerStyle}>
MeetingView.tsx:33    const _GALLERY_SCALE_PX_PER_UNIT = 220;
ProfileChatTab.callStatus.ad1434.test.tsx:59   import { ProfileChatTab } from '../ProfileChatTab';   (it mocks CrewVRM, not MeetingView)
CrewVRM.tsx:147       set(VRMHumanBoneName.LeftUpperArm, 0, 0, -1.2);
CrewAvatarPopout.tsx:349  camera={{ position: [0, 1.45, 0.85], fov: 28 }}
three-vrm-core.module.js:1818-1821   rigBoneNode.position.copy(boneWorldPosition); ... .sub(parentBoneWorldPosition);
three-vrm.module.js:6695-6696   metaVersion === "0" -> vrm.scene.rotation.y = Math.PI;
three-vrm types/index.d.ts:6    export * from '@pixiv/three-vrm-core';   (VRMHumanoid)
```

The pixel figures are computed from the camera's geometry, not measured.

### Absence Verified

```
CLAIM: no Python test reads these files
RUN:   Grep 'CrewVRM|MeetingView|canvas/animation' in tests/
FOUND: No matches found

CLAIM: no test outside Run B draws the real MeetingView
RUN:   Grep "meeting_active['\"]?: ?(true|active)" in ui/src, *.test.tsx; then Grep each file's vi.mock of MeetingView
FOUND: every other file that starts a meeting mocks MeetingView, except CognitiveCanvas.pointerMissed (draws only the canvas) and the GroupChatHeader tests (draw only the header)
```

## Build notes

Drafted on 2026-12-25 (the clock times below are UTC) from the branch `feat/ad-1364-s1-call-body-language-20261225` (work tree `D:\ProbOS-worktrees\speech-hxi-f145`): the code of S1a is `069b60c9b` (M2), over its tests `d3389b692` (M1) and its contract `d475a48ee` (revision 1), all over the base `db25e24b2` (wave 9's last commit; main's `ui/` tree `6e24214a31e813b8b47325ec5fc97a904169c1ab`). S1a and S1b are two slices of AD-1364 S1 (#1874): one branch, one pull request, and no new AD number (the AD ceiling is AD-1436). Counts are section 4's and section 6's of the contract: 9 new test cases in 2 new test files and a helper, no existing test edited, and 9 mutation rows. Nothing was pushed when these notes were drafted.

### What was built

- `d475a48ee` the contract, revision 1 (`prompts/ad-1364-s1a-call-view-head-and-shoulders.md`)
- `d3389b692` M1: the three new test files (the helper `vrmRig.ts`, `MeetingView.framing.ad1364s1a.test.tsx` and `CrewVRM.arms.ad1364s1a.test.tsx`)
- `069b60c9b` M2: `MeetingView.tsx` and `CrewVRM.tsx`

S1b's commits follow on the same branch, then a merge of `origin/main` (`66e55aa9b`; main's `3f860171c`, the main lane's #2268): 26 files, none under `ui/`, so the `ui/` tree stays `d20591e10cb91882193846d32fc05fd94ef049df` through it.

**The problem.** The call camera stood 0.85 m away with a 28 degree view (`MeetingView.tsx`, `FaceFraming`) and showed 0.424 m: the face. Arms and hands were out of frame, so a body pose could not be seen. A wider view also shows the resting arms, and `applyAPose` lowered them with one fixed sign: right for a left arm along +X, wrong for a VRM 0 rig that faces -Z, whose left arm lies along -X, where the same sign raises it.

**The change.**
- `MeetingView.tsx`: `CallFraming` replaces `FaceFraming`, for every crew tile, 1:1 and group. The view is 0.55 m high at tile scale 1 and 0.72 m from scale 2, linear between (nominal: what a level camera would show at that distance; the tilt makes the real height 0.556 m at scale 1, 0.645 m at 1.5 and 0.735 m at 2 and 3). The camera stands level with the face (the crown minus 0.12 m) and tilts down, so the eyes meet the viewer's. The crown is the measured `headTopY`, or 1.54 m before it is measured.
- `CrewVRM.tsx`: `facesBack(vrm)` reads the rig (the left lower arm's normalized bone, `position.x < 0`), and `applyAPose` multiplies its angles by that sign.

**Face height** (the projected distance from the head bone to the crown, for 0.22 m), before then after:

| Tile scale | Tile (px) | Before (px) | After (px) | Ratio |
|---|---|---|---|---|
| 1 | 132 | 68.5 | 53.5 | 0.78 |
| 1.5 | 198 | 102.7 | 69.8 | 0.68 |
| 2 | 264 | 137.0 | 82.4 | 0.60 |
| 3 | 396 | 205.5 | 123.6 | 0.60 |

**Reach.** Ordinary: the production mounts are `ProfileChatTab.tsx:2989` to `MeetingView` to `CrewVRM`, so every crew tile of a call gets the view and the arm sign. The avatar popout (`CrewAvatarPopout.tsx`) keeps its own camera and gets the shared arm correction. The tile's size, text and ring, the call view's layout, `bodyState`, the head and eye cues, lip sync and expressions do not change.

### Red first (M1) and the focused set (M2)

Run A is the two new files: T1 `MeetingView.framing.ad1364s1a.test.tsx` (7 tests: F1 the face height at scales 1, 1.5, 2 and 3; F2 the camera's height for a short and a tall member; F3 the framing before the crown is measured; F4 a drag that widens the view at once) and T2 `CrewVRM.arms.ad1364s1a.test.tsx` (2 tests: A1 on a VRM 1 and a VRM 0 model; the VRM 0 one is a synthetic rig from `vrmRig.ts`, a small humanoid on three-vrm's own `VRMHumanoid`). Run B is the eleven existing files that draw `MeetingView` or `CrewVRM`. The orchestrator made the red-first runs through `vitest_guarded.ps1` against the base's production files (labels `s1a-b1-base`, `s1a-b2-base`, `s1a-a-base`).

**Run A on the base: 8 failed, 1 passed** (`RESULT: exit=1 killed=no seconds=5.0 peakTreeMB=410`). The first failing assertion of each case:

| Case | First failing assertion |
|---|---|
| F1, scale 1 | `expected 68.4865533365648 to be less than 57` |
| F1, scale 1.5 | `102.72983000484717 ... 73` |
| F1, scale 2 | `136.9731066731296 ... 87` |
| F1, scale 3 | `205.45966000969435 ... 130` |
| F2 | `expected 1.16 to be close to 1.13` (the camera is 0.09 m below the crown, not 0.12) |
| F3 | `0.21582407945216964 ... 0.1` (the crown 22% down the tile) |
| F4 | `136.9731066731296 ... 87`, at its last assertion, after its premises passed |
| A1, VRM 0 | `left hand below its shoulder, in metres: expected -0.4495726691249722 to be greater than 0.35` |
| A1, VRM 1 | passes: the guard for a model whose left arm lies along +X |

**Run B on the base: 82 passed**, by file: `ProfileChatTab.callStatus.ad1434` 16, `CrewVRM.expressionResting` 4, `CrewVRM.mouthClock.bf931` 3 (with 3 `not wrapped in act` lines), `CrewVRM.realAudioFallback` 12, `lipSyncTrack.crewVRM` 3, `CrewVRM.callStatus.ad1434` 7, `MeetingView.callStatus.ad1434` 5, `MeetingView.captain` 10, `MeetingView.reducedMotion` 2, `MeetingView.speaking` 6 and `MeetingView` 14.

**Green (M2).** Run A 9 passed and Run B 82 passed, each file's passed count and `not wrapped in act` count equal to the base's, in the Builder's runs (`s1a-a-m2`, `s1a-b1-m2`, `s1a-b2-m2`) and in the orchestrator's consolidated check on the frozen candidate (`s1a-cand-a`, `s1a-cand-b1`, `s1a-cand-b2`; all `exit=0 killed=no`; peaks 396, 408 and 416 MB). No existing test was edited.

### Campaign of record

The orchestrator's runner `run_rows_w9.py` (a row counts as killed only when each case its cell names fails), spec `hxi\rows-ad1364s1a.json`, labels `s1a-r*`: the BASE passed 9, then 9 rows, 10 runs in all, 0 restore failures, peaks 337 to 358 MB. Every row was killed by each case its cell names (T1 has 7 tests and T2 has 2):

| Row | One-line edit | Failed |
|---|---|---|
| 1 | `_VIEW_SMALL_M = 0.42` | F1 at scales 1 and 1.5 (2 of 7) |
| 2 | `_VIEW_LARGE_M = 0.55` | F1 at 1.5, 2 and 3, and F4 (4 of 7) |
| 3 | `_HEADROOM_M = 0.2` | all four F1 and F3 (5 of 7) |
| 4 | `_DEFAULT_CROWN_Y = 1.2` | F3 (1 of 7) |
| 5 | the camera at the view's centre | F2, with F1 at 2 and 3 (3 of 7) |
| 6 | the framing effect without `scale` | F4 (1 of 7) |
| 7 | `CallFraming` ignores the measured crown | all four F1 and F2, with F3 (6 of 7) |
| 8 | `side = 1` | A1 on VRM 0 (1 of 2) |
| 9 | a step at scale 2 instead of the linear view | F1 at 1.5 (1 of 7) |

No row covers the camera's first position in the `Canvas` prop: the framing effect replaces it (the contract's section 6).

### Type check, the whole UI suite and the browser

These ran once, for both slices together, after S1b's code was in (its revision 1, `57354717b`). S1b's revision 2, one block and one test case, came after them; S1b's notes say what ran on it.

- `npx tsc -b`: exit 0 in 28 s (the orchestrator's own chain, on HEAD `57354717b`, which is S1b's M2 and holds both slices). The merge of `origin/main` that followed left the `ui/` tree as it was, so a measurement of that tree stands for the tree after the merge.
- **The whole UI suite, in two shards:** both passed. Shard 1 of 2 (the chain, in a window with no gate running, `run_suite_bf1089.ps1 -Workers 1`): 296 files and 3,695 tests passed in 748.75 s, `LIVE UNCHANGED: True` (the live archive file). Shard 2 of 2: 295 files and 3,478 tests passed and 1 skipped in 628.58 s, `RESULT: exit=0 killed=no seconds=637.7 peakTreeMB=1,491`, `LIVE UNCHANGED: True`. **Shard 2 ran beside a nightly gate, under a watcher.** The nightly gate `nightly-20261225-010004` (3 workers, started 08:00:04Z by the nightly worktree) was running and stopped the chain's own run of shard 2, because the runner refuses a whole-suite run while a gate runs. So the orchestrator ran shard 2 through `suite_beside.ps1` beside the gate, under its 90% commit-charge watcher, with the main lane's yes of 2026-12-25 08:09Z (comment `8060597430`); a first try at 08:17:16Z ended after two seconds on a wall-limit argument that the capped runner refuses. The watcher never warned.
- **The whole suite:** 591 files and 7,173 tests passed and 1 skipped (wave 9's whole suite had 587 files and 7,154 tests passed and 1 skipped: +4 files and +19 tests, which are S1a's 9 tests in 2 files and S1b's T2 8 and T3 3 in 2 files, minus 1 for T1's six tests replaced by five). These totals are as measured, on `57354717b`, before S1b's revision 2, which added one test case later (B9, in S1b's T2, which has 9 tests now); the whole suite was not rerun after it (S1b's notes say so).
- The broad gate (one, for both slices) and the pull request had not run when these notes were drafted.

### Real browser (Chromium)

- **What ran.** The orchestrator's Chromium runs of the contract's section 12 ("Orchestrator, in Chromium"), with the real VRM 1.0 sample model, on the base and on the candidate: the framing test at tile scales 1, 1.5, 2 and 3, at 1280 px and at 390 px wide; the two existing specs `ui/e2e/meeting-avatars.spec.ts` and `ui/e2e/audio-output-control.spec.ts`; and the AD-1434 cue probe at 1280 px and tile scale 1, on the candidate and, as a control, on the base. The framing test and the cue probe are lab specs of the orchestrator's (`ad1364-probe.spec.ts` and `ad1434-probe.spec.ts`), not part of the change. Times are UTC, 2026-12-25. Where the orchestrator's record has no seconds or peak for a run, they are computed from the csv beside the run's log (`utc,processes,private_mb,peak_mb`): the start is its first row, the end its last (a few seconds before the wrapper's own), the peak its largest `peak_mb` of the process tree.
- **The lab tree and the model.** The lab tree is `speech-hxi-lab1312s3`, made equal to the tree under test by `sync_lab_s4.ps1`, which proves every file by SHA-1: the candidate with 1,039 files for `ui/src` plus `ui/e2e` (its `ui/` tree is `d20591e10cb91882193846d32fc05fd94ef049df`: S1a and S1b's M2, before S1b's revision 2) and the base with 1,033 (main's `ui/` tree `6e24214a31e813b8b47325ec5fc97a904169c1ab`). The model is the VRM 1.0 sample `VRM1_Constraint_Twist_Sample.vrm` (10,776,032 bytes), a scratch copy outside the repository, served by a route for the avatar URL and never committed. Chromium 148.0.7778.96, WebGL 2.0 through ANGLE on an NVIDIA GeForce RTX 5090 (Direct3D 11).
- **Isolation and the host.** The application's API responses were answered inside the browser (stubs and routes), the VRM model and the clips by routes, and the allowlisted page assets and modules by the local lab server (Vite). The hygiene records of the framing runs (the base's two and the candidate's two) and of the two cue-probe runs list no denied or escaped request or socket and no browser error; the isolation blocks, as expected, the avatar telemetry socket (`ws://127.0.0.1:5234/api/agent/avatar-telemetry/stream`, 8 attempts per page load) and `serviceWorker.register`, and counts them apart. One Playwright process ran at a time, through the orchestrator's wrapper, beside the nightly gate `nightly-20261225-010004` (started 08:00:04Z), under the orchestrator's 90% commit-charge watcher, whose log shows a highest charge of 81.9% and no warning line; the main lane's yes is comment `8060597430`.
- **1, the two existing specs**, on port 5173 under the lab config `playwright.w9avatars.config.ts`. On the candidate 7 passed and 2 failed (run `s1-avatars-cand`, 09:29:46Z, 108 s, peak 1,761 MB); on the base the same 7 passed and the same 2 failed (run `s1-avatars-base`, 09:32:28Z, 108 s, peak 1,749 MB). The two failures are `bounds telemetry and recovers asset errors` at 1440px and at 430px, each expecting the title `Loading STT model: 25%` and receiving `Loading STT model Xenova/whisper-tiny.en` followed by one ellipsis character, which is F232 on #2034 and failed the same way on the base in wave 9; so no case differs from the base.
- **2, the framing test** (`ad1364-probe.spec.ts`, projects `w1280` (1280x800) and `w390` (390x844); labels `s1-base` and `s1-cand`; the transcript is hidden so that the tile is in view, as in wave 9). Runs, with each start and peak from the csv and the seconds Playwright's own: the base's setup check at 1280 px, 08:45:09Z, 16.1 s, peak 2,530 MB, 1 passed; the base's framing test at both widths, 08:55:39Z, 51.4 s, peak 2,493 MB, 2 passed; the candidate's setup check and framing test at both widths, in the first run of S1b's clip checks (08:57:35Z to 09:00:47Z by its csv, 3.2 min, peak 2,583 MB; 7 passed, 2 failed and 5 skipped: the two failures are S1b's and are in S1b's notes).
- **What the framing test found.** Every check held on both trees. The camera stands where the measured crown (1.61542 m, by the model's bounding box as the product measures it) puts it, at every scale: its height is 1.52542 on the base and 1.49542 on the candidate (the crown minus 0.12 m); its distance from the model, from the candidate's JSON, is 1.10296, 1.27342, 1.44388 and 1.44388 m at scales 1, 1.5, 2 and 3 (the base's is 0.85 m at all four). The portrait boxes are 112x132, 168x198, 224x264 and 336x396 px at the four scales. The face height in pixels as the probe measures it, before then after, with the ratio: at 1280 px, scale 1 69.18 then 53.51 (0.774), 1.5 103.64 then 71.19 (0.687), 2 138.54 then 83.87 (0.605), 3 206.79 then 126.37 (0.611); at 390 px, scale 1 67.93 then 53.43 (0.786), 1.5 103.90 then 71.28 (0.686), 2 138.00 then 83.85 (0.608), 3 206.67 then 125.77 (0.609). The probe's bands hold (0.73 to 0.83 at scale 1, 0.55 to 0.65 at scales 2 and 3); scale 1.5 has no band and is recorded; the unit tests' geometry gives 0.78, 0.68, 0.60 and 0.60. The upper chest bone is on the tile at every scale (its screen height at 1280 px is 112.5, 146.9, 173.0 and 259.7 px for tiles 132, 198, 264 and 396 px high) and the spine bone from scale 2 (251.0 and 376.5 px; at scales 1 and 1.5 it is below the tile, at 163.7 px in 132 and 212.9 in 198). The probe asserts the upper chest at scale 1 and the spine at scale 2, on both widths; the other scales are read from the same JSON. The hands hang 0.4156 to 0.4215 m below the upper arms at every scale and both widths (the arms rule asks for at least 0.3 m).
- **3, the AD-1434 cue probe** (`ad1434-probe.spec.ts`, 1280 px, tile scale 1, the real VRM; the harness has no audio, so the statuses are reached through the fakes that AD-1434's notes describe). On the candidate (label `s1-cand`, 09:22:51Z, the test 49.0 s, peak 2,510 MB; no-cue distance p90 5.498, threshold 10.996) the movement checks pass: Listening 22.2 and its nod 21.3 to 23.1, Thinking 22.7, Still thinking 24.3 and back at 3.9, Failed 3.0, and the Heard nod peaking at 16.2 against the bound of 10.996. The two lip checks fail: the mouth-band rms of the eight Speaking frames is 2.7 to 4.5 against a needed 10.03 (the idle p90 being 4.011), and the mouth steps are up to 6.1 against idle steps up to 4.997. On the base as a control (label `s1-ctl-cand`, 09:35:22Z, the test 48.0 s, peak 2,521 MB; p90 5.219, threshold 10.438): Listening 14.4 and its nod 14.0 to 15.4, Thinking 14.5, Still thinking 15.2, and the Heard nod peaking at 20.3; the lip checks fail there too: rms up to 12.9 against 16.49 needed (the idle p90 being 6.595), steps up to 11.9 against idle steps up to 7.028. So the two lip checks are inconclusive on both trees in this harness (no audio), as in wave 9 (peak 11.5 against 18.2 at 390 px). The candidate's mouth-band signal is about 3 times smaller than the base's (4.5 against 12.9): the orchestrator's reading is that the face is 53 px high against 69 px, and the probe's mouth band (x 0.35 to 0.85 and y 0.62 to 0.9 of the crop) was fitted to the base's framing in wave 9. The product's lip code is unchanged by S1a (S1a changes the camera's view and the arms' sign). The candidate's result JSON of this probe vanished at 09:25:04Z (cause unknown; one of wave 9's vanished with it), so its numbers here are the run log's.
- **What was seen.** The orchestrator opened the candidate's framing frames at scales 1 to 3 and the base's: the head and shoulders are in view, level with the viewer, and the head is smaller at scale 1.
- **Not run:** a real VRM 0 model in a browser, real audio-driven lips, a group call, and the call window's default layout with the transcript shown (the probe hides the transcript so that the tile is in view, as in wave 9).

### Review

The reviews are by the `Diff Reviewer` agent, read-only, by reading and searches; the model is named where the record gives it.

- **The contract** (drafted by `claude-architect`, Opus 5.6, 2026-12-24). Round 1 (agent `1da66c3b`, `gpt-6.1-sol`, 785 s): NOT READY, four findings. P2: F4's `< 57` premise failed on the base before the drag. P3: the geometry statement was not exact (nominal against real height). P3: Run B omitted `ProfileChatTab.callStatus.ad1434`. P3, injected-only: nothing told a linear view from a step (scale 1.5 added). The Architect's revision 1 (call `w23-1874-s1a-rev1`, 06:12 to 06:15Z, 18 patches) adopted all four and changed no production block. The delta review: READY, `Size findings: 0`.
- **The Builders** (fresh agents, one delegation per milestone). M1 (agent `6fb20cb7`, 171 s): 0 findings; its files' hashes equal the oracle (the checker's emitted files) on the first try. M2 (agent `8065d6ce`, 288 s): findings, none blocking: four existing tests mention the removed name `FaceFraming` in comments only (below), and the contract is silent for a scale below 1 (`_GALLERY_SCALE_MIN` is 1 and `clampGalleryScale` clamps to [1, 3]). No departures.
- **The built candidate** (agent `17c2f7c7`, `gpt-6.1-sol`, 745 s, report `review-ad1364-s1a-candidate-report.md`): **READY, `Size findings: 0`**, no finding. Verified by reading and arithmetic: the stored and dragged scales reach the framing effect clamped to [1, 3]; the crown callback reaches the camera with no stale closure; the camera height is the crown minus 0.12 m at every scale; the projected face matches the contract's pixels (53.48, 69.79, 82.38 and 123.57); on a real VRM 0 model `facesBack` reads a local coordinate that `rotateVRM0` (a Y rotation of the scene only) does not change, so reading it after the rotation and before the pose is valid; the missing-object guards hold; the popout keeps its own camera and receives the shared arm correction. Not checked: the whole-scene bounding box crown for models with props, and real rendered assets.
- **`Size findings: 0`:** the delta review and the built-candidate review each end with it.

### Departures

None from the contract's blocks: the Builders took none. One slip of the process: the built candidate was committed locally (`d3389b692` and `069b60c9b`; nothing is pushed) before the Diff Reviewer read it. The review ran before anything is pushed, and it found nothing to repair.

### Findings recorded

To be filed on #2034 after the merge (none is filed yet; the numbers are assigned when the rows are filed):

- **Stale comments.** Four existing tests mention the removed name `FaceFraming` in comments only: `MeetingView.reducedMotion.test.tsx:15`, `MeetingView.captain.test.tsx:27`, `MeetingView.test.tsx:26` and `MeetingView.speaking.test.tsx:16`. The contract edits no existing test, so they were left as they are.
- **An unmeasured real VRM 0 model.** No real VRM 0 model was at hand for the arms check in a browser: the unit case A1 uses a synthetic VRM 0 rig. The built-candidate review read `rotateVRM0` and found the reading of `facesBack` valid on a real VRM 0 model by reading, not by a run.

Recorded, not built (the contract's section 9): with the chat shown at its default height the call view is 59 px tall at 390x844 and 93 px at 1280x800 (AD-1434's Build notes), so most of a tile is below the fold; the fix belongs to `ProfileChatTab`'s layout, which this change does not touch. S1b plays the body clips, and S1c, the main lane's slice, installs the animation pack.

Open for the Captain: #1874 stays open for his live check (in a 1:1 call, choose Hide chat; on the smallest tile see head and shoulders with the arms down; drag the handle down and see the view reach the waist), so the pull request says `Refs #1874` and carries no closing line.
