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
