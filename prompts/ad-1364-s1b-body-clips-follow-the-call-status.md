# AD-1364 S1b: Body clips move the crew member's body, chosen by the call's status

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25 (revision 1, call `w23-1874-s1b-rev1`, after round 1 of the contract review: one fade that starts from the weights in view, B8, a tight B2, R1's root and finger, mutation rows 5, 11, 12 and 20 to 23, the served-UI condition, the base and its line numbers)
**Text repairs after round 2 of the contract review** (the orchestrator, 2026-12-25, as the reviewer prescribed; no block's code changed except the comment of `retargetToVRM`): T1 on the base fails at its call and does not fail to load, so Run A on the base reads 17 failed and 6 passed; the rigid-rest precondition asks for a positive scale that is equal on all axes, and a `matrix` is checked, not refused; the Captain's console check no longer claims to give every cause of a still body.
**Text correction after the built-candidate review** (`claude-architect`, 2026-12-25; no block, test or mutation row changed): the breathing code runs under a clip, but it has never been visible on the mesh; rule 3, B4's row and section 9 now say so.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25 (revision 2, after the Chromium check on the real pack: the clips turn the torso and the head went with it, so the neck now undoes that turn; VR-E12, B9, mutation rows 24 to 26, and a facing check on two axes)
**Text correction after the delta review of revision 2 and the review of that correction** (`claude-architect`, 2026-12-25; no line of code, test or mutation row changed, and the only change inside a block is VR-E12's comment): rule 3's guarantee now leaves out an avatar whose head, neck or a node above them is the destination of a node constraint; rule 3, VR-E12's comment, section 9, item 8 of section 10, section 12 and section 14 say so. Rule 3 and section 9 also say that the rows for the breathing and for this limit are filed on #2034 after the merge.

- **Status:** revision 2, ready for a delta review
- **Dependencies:** AD-1364 S1a (its `facesBack` and its test helper `vrmRig.ts`) and AD-1434. Base: `db25e24b2` (AD-1435's tracking commit) plus S1a's emitted files. S1a is built first, byte for byte equal to them; its commit id goes into the Build notes when it exists.
- **Anchored on:** #1874 (stays open)
- **Estimated tests:** 16 new cases in three files (one replaces an existing file's six), and one existing case rewritten
- **Save as:** `prompts/ad-1364-s1b-body-clips-follow-the-call-status.md`

## 0. Scope

| Key | File | Blocks |
|---|---|---|
| RT | `ui/src/canvas/animation/retarget.ts` | whole file, replaced |
| CS | `ui/src/components/profile/callStatus.ts` | CS-E1 |
| VR | `ui/src/components/profile/CrewVRM.tsx` | VR-E1 to VR-E12 |
| MV | `ui/src/components/profile/MeetingView.tsx` | MV-E1, MV-E2 |

UI only. The clip install is a main-lane slice (S1c). **Clips must not be installed on a vessel until the UI it serves contains S1a and S1b** (section 1). The merge alone is not enough: the vessel serves `ui/dist`, which the Captain rebuilds.

## 1. Problem

AD-721e gave `CrewVRM` a clip player. It cannot move a bone, and no caller asks it to.

1. **The names never match.** `retarget.ts` writes `hips.quaternion`. The mixer looks for a node of that name (`PropertyBinding.js:226`), and three-vrm calls the node it needs `Normalized_<the file's bone name>` (`three-vrm-core.module.js:1815`).
2. **The source names are wrong.** The loader strips the colon from `mixamorig:Hips` (`PropertyBinding.js:2`, `:144`), so the map never matches. The CC0 pack uses Unreal names (`pelvis`, `upperarm_l`), and Mixamo is not allowed at all.
3. **Rest rotations are ignored.** The pack's bones have turned axes; a raw copy would twist the limbs.
4. **A clip that arrives late is never played.** The effect depends on `[bodyState, vrmReady]` (`CrewVRM.tsx:515`), and clips finish loading after both.
5. **A clip that binds nothing still takes the head.** `clipActive` is then true, so the sway, the breathing and AD-1434's cues all stop.
6. **No caller passes `bodyState`.** The mounts are `MeetingView.tsx:192` and `CrewAvatarPopout.tsx:360`.

**A precondition on the pack.** The formula of section 2 needs a rigid rest: no bone of the pack, and no parent of one, may have a scale that differs between its axes. three reads a world rotation by taking a matrix apart (`Object3D.js:506`), and such a scale spoils it. A scale that is positive and equal on all axes does no harm; a zero, negative or non-finite one does, because the world rotation is then not a rotation. The Chromium table checks this before anything else.

`retarget.test.ts` pins defect 1: it expects `hips.quaternion`.

## 2. Solution

1. **Retarget.** For each rotation track of a mapped bone, the new value is `parentRest * q * inverse(boneRest)`, with rests as world rotations in the clip's own file, whose rest must be rigid (section 1). This gives the bone's turn from the T-pose. The X and Z parts change sign for a rig that faces -Z. The track is named after the real normalized node.
2. **What a clip moves:** hips (rotation only), spine, shoulders, arms, hands, legs and feet. Other tracks are dropped.
3. **The head and neck stay procedural**, so the sway and the status cues go on while a clip plays. The neck undoes the turn that the clip gives the hips and the spine, so the head keeps the direction it has without a clip, and the eyes stay on the Captain. This holds for an avatar that has a neck bone, and whose head, neck and the nodes above them are not the destination of a node constraint (section 9). With no clip the torso has no turn, and the neck stays at rest. The breathing code runs too, as it does without a clip: it scales the normalized chest bone, and a clip only turns it. That scale has never reached the mesh, because three-vrm copies only rotations and the hips' position to the raw bones, so no breathing is visible with or without a clip. This is an older defect, not repaired here; its row is filed on #2034 after this slice merges. This replaces AD-1434's rule 14, which released the cue because the clip was meant to own the head.
4. **One value.** The tile's status picks the body state:

| Status | Body state |
|---|---|
| speaking | talking |
| listening | listening |
| heard, thinking, still_thinking | thinking |
| idle, failed | idle |

5. **Which clip plays:** the state's own; else the idle clip; else none, and the resting arms return. A change is one fade of 0.3 s for all clips, and it starts from the weight each clip has at that moment. So a change during a fade goes on from the pose in view, also when a state returns while its clip is still fading out.
6. **No `bodyState`, no clip.** That is the popout, and a tile under reduced motion.
7. **A late clip** is taken up when it arrives.
8. **A clip that binds nothing** (it loaded, but no track of it moves a bone of this avatar) is not used, and one console warning names it. An absent or empty manifest, and a file without an animation, stay silent, as in AD-721e.
9. **Group tiles** follow the same rule: talking for the speaker, idle for the rest.

### Rejected

- **Keeping the Mixamo map beside the new one:** it cannot match, and that source is not permitted.
- **The clip's head movement:** it would fight the cues, and the eyes would drift off the Captain.
- **Letting the head follow the torso:** measured on the real pack, the head leans by up to 21 degrees and turns off the Captain, which is more than any status cue.
- **Another clip against the lean:** the idle clip leans as much as the talking one, and a later clip could bring the lean back.
- **The clip's hip position:** it would slide the member out of a view measured once at load.
- **Deriving the body state inside `CrewVRM`:** S4's gestures will not follow the status.
- **`@pixiv/three-vrm-animation`:** a new dependency and a second file format, for one formula.
- **Picking one animation out of the whole library file:** each tile would load 7 MB per clip.
- **Hand-written poses:** a second motion system.
- **three's `fadeIn`, `fadeOut` and `crossFadeTo`:** they start at 0 or 1 (`AnimationAction.js:157-167`), so a change during a fade jumps. Setting `.weight` first repairs only the outgoing clip: a clip that returns still starts at zero, and one that is used again stays capped.

## 3. The change

### RT

**RT (new file `ui/src/canvas/animation/retarget.ts`):** (M2; it replaces the existing file)

```ts
/** AD-1364 S1b (#1874): puts a body clip of the animation pack onto a VRM.
 *
 *  The pack is Quaternius' Universal Animation Library (CC0), the "Unreal-Godot" export: Unreal bone names, a T-pose
 *  that faces +Z, and bones with their own turned axes. A VRM's normalized bones have no rotation in the T-pose, so a
 *  bone's turn from its rest is `parentRest * q * inverse(boneRest)`, with both rests as world rotations in the clip's
 *  file (the method of three-vrm's own Mixamo example).
 *
 *  The mixer finds a node by name, so a track must carry the name of the VRM's real node, not its role. */
import * as THREE from 'three';
import type { VRMHumanBoneName } from '@pixiv/three-vrm';

/** Pack bone to VRM role. The neck and the head are left out: the call status moves them. Fingers are AD-1364 S3. */
export const PACK_TO_VRM: ReadonlyMap<string, VRMHumanBoneName> = new Map<string, VRMHumanBoneName>([
  ['pelvis', 'hips'],
  ['spine_01', 'spine'],
  ['spine_02', 'chest'],
  ['spine_03', 'upperChest'],
  ['clavicle_l', 'leftShoulder'],
  ['upperarm_l', 'leftUpperArm'],
  ['lowerarm_l', 'leftLowerArm'],
  ['hand_l', 'leftHand'],
  ['clavicle_r', 'rightShoulder'],
  ['upperarm_r', 'rightUpperArm'],
  ['lowerarm_r', 'rightLowerArm'],
  ['hand_r', 'rightHand'],
  ['thigh_l', 'leftUpperLeg'],
  ['calf_l', 'leftLowerLeg'],
  ['foot_l', 'leftFoot'],
  ['ball_l', 'leftToes'],
  ['thigh_r', 'rightUpperLeg'],
  ['calf_r', 'rightLowerLeg'],
  ['foot_r', 'rightFoot'],
  ['ball_r', 'rightToes'],
]);

interface NormalizedRig {
  getNormalizedBoneNode(name: VRMHumanBoneName): THREE.Object3D | null;
}

/** Returns a new clip for `rig`, or null when no track of `clip` moves one of its bones. `source` is the clip's own
 *  scene, still in its rest pose; no node of it may have a scale that is not positive and equal on all axes, or its
 *  world rotations are not rotations. `facesBack`: the rig faces -Z (VRM 0). */
export function retargetToVRM(
  clip: THREE.AnimationClip, source: THREE.Object3D, rig: NormalizedRig, facesBack: boolean,
): THREE.AnimationClip | null {
  const sign = facesBack ? -1 : 1;
  const tracks: THREE.KeyframeTrack[] = [];
  const q = new THREE.Quaternion();
  for (const track of clip.tracks) {
    const [boneName, property] = track.name.split('.');
    const role = property === 'quaternion' ? PACK_TO_VRM.get(boneName) : undefined;
    const target = role === undefined ? null : rig.getNormalizedBoneNode(role);
    const bone = target === null ? undefined : source.getObjectByName(boneName);
    if (target === null || bone === undefined) continue;
    const parentRest = new THREE.Quaternion();
    bone.parent?.getWorldQuaternion(parentRest);
    const undoRest = bone.getWorldQuaternion(new THREE.Quaternion()).invert();
    const out = track.clone();
    out.name = `${target.name}.quaternion`;
    for (let i = 0; i < out.values.length; i += 4) {
      q.fromArray(out.values, i).premultiply(parentRest).multiply(undoRest);
      out.values.set([sign * q.x, q.y, sign * q.z, q.w], i);
    }
    tracks.push(out);
  }
  return tracks.length === 0 ? null : new THREE.AnimationClip(clip.name, clip.duration, tracks, clip.blendMode);
}
```

### CS

**CS-E1** (M2)

```
<<<<<<< SEARCH
  | 'idle' | 'listening' | 'heard' | 'thinking' | 'still_thinking' | 'speaking' | 'failed';
=======
  | 'idle' | 'listening' | 'heard' | 'thinking' | 'still_thinking' | 'speaking' | 'failed';

/** AD-1364: the body states the avatar can have a clip for. */
export type BodyState = 'idle' | 'talking' | 'listening' | 'thinking';

const BODY_STATES: Readonly<Record<CallStatusKind, BodyState>> = {
  idle: 'idle',
  listening: 'listening',
  heard: 'thinking',
  thinking: 'thinking',
  still_thinking: 'thinking',
  speaking: 'talking',
  failed: 'idle',
};

export const bodyStateFor = (kind: CallStatusKind): BodyState => BODY_STATES[kind];
>>>>>>> REPLACE
```

### VR

**VR-E1** (M2)

```
<<<<<<< SEARCH
import type { CallStatusKind } from './callStatus';
=======
import type { BodyState, CallStatusKind } from './callStatus';
>>>>>>> REPLACE
```

**VR-E2** (M2)

```
<<<<<<< SEARCH
  // AD-721e: skeletal body state. When a matching CC0/MIT clip is
  // registered in the AnimationManifest (operator-fetched via
  // scripts/animations-fetch.ps1), CrewVRM plays it via THREE.AnimationMixer
  // with cross-fade on state change. When no clip is available, the
  // procedural breathing + sway loop runs unchanged (honest-degrade).
  // Lip-sync (morphTargetInfluences) is orthogonal to body bones and
  // continues regardless of the active body clip.
  bodyState?: 'idle' | 'talking' | 'listening' | 'thinking';
  // AD-1434: the call status the head and eye cues follow. Absent (no call, a
  // popout, reduced motion): no cue. Separate from bodyState, which picks clips.
=======
  // AD-721e / AD-1364: the body clip to play: this state's, else the idle clip, else none, and the arms rest at the
  // sides. Absent (a popout, reduced motion): no clip. A clip moves the body from the shoulders down; the head, the
  // eyes, the breathing and the mouth go on as without one.
  bodyState?: BodyState;
  // AD-1434: the call status the head and eye cues follow. Absent (no call, a
  // popout, reduced motion): no cue. Separate from bodyState, which picks clips.
>>>>>>> REPLACE
```

**VR-E3** (M2)

```
<<<<<<< SEARCH
  const currentBodyStateRef = useRef<string | null>(null);
=======
  // AD-1364: one fade for all clips: the weight each had when it began, and how far it has come (1 is done).
  const fadeFromRef = useRef<Map<THREE.AnimationAction, number>>(new Map());
  const fadeRef = useRef(1);
  // AD-1364: counts the clips as they arrive, so that one that comes after its state is still played.
  const [clipsReady, setClipsReady] = useState(0);
>>>>>>> REPLACE
```

**VR-E4** (M2)

```
<<<<<<< SEARCH
        const { retargetMixamoToVRM } = await import('../../canvas/animation/retarget');
=======
        const { retargetToVRM } = await import('../../canvas/animation/retarget');
>>>>>>> REPLACE
```

**VR-E5** (M2)

```
<<<<<<< SEARCH
                if (raw !== undefined) {
                  const retargeted = retargetMixamoToVRM(raw);
                  clipsCacheRef.current.set(meta.name, retargeted);
                }
=======
                if (raw !== undefined) {
                  const clip = retargetToVRM(raw, gltf.scene, vrmReady.humanoid, facesBack(vrmReady));
                  if (clip === null) {
                    // eslint-disable-next-line no-console
                    console.warn(`[AD-1364] clip ${meta.name} moves no bone of this avatar (unknown bone names); not used`);
                  } else {
                    clipsCacheRef.current.set(meta.name, clip);
                    setClipsReady((count) => count + 1);
                  }
                }
>>>>>>> REPLACE
```

**VR-E6** (M2)

```
<<<<<<< SEARCH
      currentActionRef.current = null;
      currentBodyStateRef.current = null;
=======
      currentActionRef.current = null;
      fadeFromRef.current.clear();
>>>>>>> REPLACE
```

**VR-E7** (M2)

```
<<<<<<< SEARCH
  // AD-721e: cross-fade body state. When the requested state has a cached
  // clip, fade from current action to the new one over ~300 ms. When no
  // clip is registered for the state, stop any current action so the
  // procedural breathing loop owns the body bones.
  useEffect(() => {
    const mixer = mixerRef.current;
    if (!mixer) return;
    const requested = bodyState ?? 'idle';
    if (currentBodyStateRef.current === requested) return;
    const clip = clipsCacheRef.current.get(requested);
    const prev = currentActionRef.current;
    if (!clip) {
      // No clip for this state -> stop any running clip; procedural loop runs.
      if (prev) {
        prev.fadeOut(0.3);
      }
      currentActionRef.current = null;
      currentBodyStateRef.current = requested;
      return;
    }
    const next = mixer.clipAction(clip);
    next.reset();
    next.setLoop(THREE.LoopRepeat, Infinity);
    next.fadeIn(0.3).play();
    if (prev && prev !== next) {
      prev.crossFadeTo(next, 0.3, false);
    }
    currentActionRef.current = next;
    currentBodyStateRef.current = requested;
  }, [bodyState, vrmReady]);
=======
  // AD-721e / AD-1364: play the clip of the body state, else the idle clip, else none. A change begins a 300 ms fade that
  // the frame loop steps. It starts from the weight each clip has now, so a change during a fade goes on from the pose in
  // view (three's own fades start at 0 or 1). What the weights leave over is the resting pose the bones had before.
  useEffect(() => {
    const mixer = mixerRef.current;
    if (!mixer) return;
    const clips = clipsCacheRef.current;
    const clip = bodyState === undefined ? undefined : clips.get(bodyState) ?? clips.get('idle');
    const next = clip === undefined ? null : mixer.clipAction(clip);
    if (next === currentActionRef.current) return;
    const from = fadeFromRef.current;
    if (next !== null && !from.has(next)) {
      from.set(next, 0);
      next.setEffectiveWeight(0).play();
    }
    for (const action of from.keys()) from.set(action, action.getEffectiveWeight());
    currentActionRef.current = next;
    fadeRef.current = 0;
  }, [bodyState, clipsReady, vrmReady]);
>>>>>>> REPLACE
```

**VR-E8** (M2)

```
<<<<<<< SEARCH
    // AD-721e: tick the AnimationMixer when present. The mixer drives bone
    // transforms; the procedural breathing/sway loop below is skipped when
    // a clip action is active to avoid double-writing bones.
    const mixer = mixerRef.current;
    if (mixer) {
      mixer.update(delta);
    }
    const clipActive = currentActionRef.current !== null;

    // Idle body animation: breathing + gentle sway. Adds life when no clip exists.
=======
    // AD-721e: tick the AnimationMixer when present. AD-1364: a clip turns the body's bones and never the neck or the
    // head, and the breathing below only scales the chest, so nothing here is written twice.
    const mixer = mixerRef.current;
    if (mixer) {
      fadeRef.current = Math.min(1, fadeRef.current + delta / 0.3);
      for (const [action, from] of fadeFromRef.current) {
        const to = action === currentActionRef.current ? 1 : 0;
        action.setEffectiveWeight(from + (to - from) * fadeRef.current);
      }
      mixer.update(delta);
    }

    // Breathing + gentle head sway, with or without a clip.
>>>>>>> REPLACE
```

**VR-E9** (M2)

```
<<<<<<< SEARCH
    // AD-1434: the call status's head and eye cue. No expression or morph is written here. A clip owns the head and
    // moves no eye, so while one plays there is no cue: the eyes ease back to the Captain, then nothing is written.
    const cueKind = clipActive ? undefined : callStatus;
=======
    // AD-1434: the call status's head and eye cue. No expression or morph is written here. It goes on while a body clip
    // plays (AD-1364).
    const cueKind = callStatus;
>>>>>>> REPLACE
```

**VR-E10** (M2)

```
<<<<<<< SEARCH
    if (head && !clipActive) {
=======
    if (head) {
>>>>>>> REPLACE
```

**VR-E11** (M2)

```
<<<<<<< SEARCH
    if (chest && !clipActive) {
=======
    if (chest) {
>>>>>>> REPLACE
```

**VR-E12** (M2)

```
<<<<<<< SEARCH
    const chest = h?.getNormalizedBoneNode(VRMHumanBoneName.Chest)
                ?? h?.getNormalizedBoneNode(VRMHumanBoneName.UpperChest)
                ?? h?.getNormalizedBoneNode(VRMHumanBoneName.Spine);
=======
    // AD-1364: a clip turns the hips and the spine. The neck undoes that turn, so the head below keeps the direction it
    // has without a clip, and eyes at rest look at the Captain. A node constraint on the head, the neck or a node
    // above them can override this: `VRM.update` applies constraints after this write.
    const neck = h?.getNormalizedBoneNode(VRMHumanBoneName.Neck);
    if (neck) {
      neck.quaternion.identity();
      for (let bone = neck.parent; bone && bone !== h.normalizedHumanBonesRoot; bone = bone.parent) {
        neck.quaternion.premultiply(bone.quaternion);
      }
      neck.quaternion.invert();
    }
    const chest = h?.getNormalizedBoneNode(VRMHumanBoneName.Chest)
                ?? h?.getNormalizedBoneNode(VRMHumanBoneName.UpperChest)
                ?? h?.getNormalizedBoneNode(VRMHumanBoneName.Spine);
>>>>>>> REPLACE
```

### MV

**MV-E1** (M2)

```
<<<<<<< SEARCH
import { CALL_IDLE, memberCallStatus, type CallStatus, type MemberCallStatus } from './callStatus';
=======
import { bodyStateFor, CALL_IDLE, memberCallStatus, type CallStatus, type MemberCallStatus } from './callStatus';
>>>>>>> REPLACE
```

**MV-E2** (M2)

```
<<<<<<< SEARCH
              callStatus={reducedMotion ? undefined : status.kind}
=======
              callStatus={reducedMotion ? undefined : status.kind}
              bodyState={reducedMotion ? undefined : bodyStateFor(status.kind)}
>>>>>>> REPLACE
```

## 4. Tests

| Key | File |
|---|---|
| TH | `ui/src/components/profile/__tests__/packRig.ts` (new helper, used by T1 and T2) |
| T1 | `ui/src/canvas/animation/__tests__/retarget.test.ts` (replaced) |
| T2 | `ui/src/components/profile/__tests__/CrewVRM.bodyClips.ad1364s1b.test.tsx` (new) |
| T3 | `ui/src/components/profile/__tests__/MeetingView.bodyState.ad1364s1b.test.tsx` (new) |
| T4 | `ui/src/components/profile/__tests__/CrewVRM.callStatus.ad1434.test.tsx` (V7 rewritten) |

- stage `tests` = TH, T1, T2, T3, T4-E1, T4-E2, T4-E3, T4-E4, T4-E5

**Two existing tests change, and why**

- **T1** pinned the defect as the contract: Mixamo names in, `hips.quaternion` out. Its six cases tested bone names the loader does not produce, and role names, which are not the names the mixer must bind to (`Normalized_<the file's bone name>`).
- **V7** pinned AD-1434's rule 14. Rule 3 replaces it, so V7 now asserts the opposite.

| Case | Proves | On the base |
|---|---|---|
| R1 | the tracks name real nodes; the head, the neck, fingers, the root and positions are left out | fails at its call: the base exports no `retargetToVRM`, and Vitest imports a missing name as `undefined` (the file loads) |
| R2 | on a VRM 1 and a VRM 0 rig the arms point where the pack's arms point | the same |
| R3 | unknown bone names give null | the same |
| R4 | the pack's clip is not changed | the same |
| B1 | a clip that arrives after its state moves the arm bones between two frames, to the same place on both kinds of model | red: the arm is still |
| B2 | a change of state is exactly half done at 0.15 s and complete at 0.3 s, and comes back | red: the two poses are the same |
| B3 | a state with no clip uses the idle clip; with no idle clip the resting arms return | red: the premise that a clip moved the arm |
| B4 | the head cue goes on and the breathing code still runs under a clip (not that the breathing shows on the mesh), and the clip's head tracks are ignored | red: the arm is still |
| B5 | a clip with unknown names is named in the console and changes nothing | red: no warning |
| B6 | without a body state no clip plays | red in its second half |
| B7 | from `MeetingView`'s status to a bone, with both components real | red: the poses are the same |
| B8 | a change during a fade goes on from the pose in view, back to the first clip and on to a third | red: the arm is still |
| B9 | the neck undoes the torso's turn in every frame, the fade too, on both kinds of model | red: the premise that the torso turned |
| M1 | each status gives its body state | red: no prop |
| M2 | reduced motion passes none (its first half shows the case can see one) | red in its first half |
| M3 | a group's speaker talks and the others are idle | red: no prop |
| V7 | a clip keeps the head and eye cue | red: the arm is still |

The pack's names in TH are its published names; no byte of the pack is in the repository. jsdom proves bone angles on a real `VRMHumanoid`. It does not show that the real clips look right.

**TH (new file `ui/src/components/profile/__tests__/packRig.ts`):** (M1)

```ts
/** AD-1364 S1b (#1874): a skeleton in the form of the animation pack: Unreal bone names, a T-pose that faces +Z, a turned
 *  armature, and bones whose own axes are turned. Its limbs are as long as `vrmRig`'s, so poses can be compared. It also
 *  has a `root` above the pelvis and one finger: a clip has tracks for both, and they must be left out. */
import { VRMHumanoid } from '@pixiv/three-vrm';
import * as THREE from 'three';
import { BONES, buildRig, type Bone } from './vrmRig';

/** VRM role to the pack's bone. */
export const PACK_NAME: ReadonlyMap<string, string> = new Map([
  ['hips', 'pelvis'], ['spine', 'spine_01'], ['chest', 'spine_02'], ['upperChest', 'spine_03'],
  ['neck', 'neck_01'], ['head', 'Head'],
  ['leftShoulder', 'clavicle_l'], ['leftUpperArm', 'upperarm_l'], ['leftLowerArm', 'lowerarm_l'], ['leftHand', 'hand_l'],
  ['rightShoulder', 'clavicle_r'], ['rightUpperArm', 'upperarm_r'], ['rightLowerArm', 'lowerarm_r'], ['rightHand', 'hand_r'],
  ['leftUpperLeg', 'thigh_l'], ['leftLowerLeg', 'calf_l'], ['leftFoot', 'foot_l'],
  ['rightUpperLeg', 'thigh_r'], ['rightLowerLeg', 'calf_r'], ['rightFoot', 'foot_r'],
]);

/** The pack's skeleton, by its own names, each bone after its parent. */
const PACK_BONES: readonly Bone[] = [
  ['root', null, [0, 0, 0]],
  ...BONES.map(([role, parent, offset]): Bone => (
    [PACK_NAME.get(role)!, parent === null ? 'root' : PACK_NAME.get(parent)!, offset]
  )),
  ['index_01_l', 'hand_l', [0.08, 0, 0]],
];

const AXIS = new THREE.Vector3(1, 2, 3).normalize();

export function buildPack() {
  const scene = new THREE.Group();
  const armature = new THREE.Object3D();
  armature.name = 'Armature';
  armature.rotation.x = -Math.PI / 2;
  scene.add(armature);
  const nodes = new Map<string, THREE.Object3D>();
  const worldRest = new Map<string, THREE.Quaternion>();
  const localRest = new Map<string, THREE.Quaternion>();
  PACK_BONES.forEach(([name, parent, [x, y, z]], order) => {
    const node = new THREE.Object3D();
    node.name = name;
    const undo = (parent === null ? armature.quaternion : worldRest.get(parent)!).clone().invert();
    const turn = order - 1; // 0 for the pelvis; every other bone, the root too, has its own turned axes
    const own = new THREE.Quaternion().setFromEuler(new THREE.Euler(0.4 * turn, -0.7 * turn, 0.3 * turn));
    node.position.set(x, y, z).applyQuaternion(undo);
    node.quaternion.copy(undo).multiply(own);
    (parent === null ? armature : nodes.get(parent)!).add(node);
    nodes.set(name, node);
    worldRest.set(name, own);
    localRest.set(name, node.quaternion.clone());
  });

  /** A one-second clip. Each bone turns about one slanted axis, from the first angle to the second, in radians. */
  function clip(name: string, turns: Record<string, readonly [number, number]>): THREE.AnimationClip {
    const tracks = Object.entries(turns).map(([bone, angles]) => {
      const values = angles.flatMap((angle) => {
        const turned = localRest.get(bone)!.clone().multiply(new THREE.Quaternion().setFromAxisAngle(AXIS, angle));
        return [turned.x, turned.y, turned.z, turned.w];
      });
      return new THREE.QuaternionKeyframeTrack(`${bone}.quaternion`, [0, 1], values);
    });
    return new THREE.AnimationClip(name, 1, tracks);
  }

  return {
    scene,
    clip,
    world: (name: string): THREE.Vector3 => nodes.get(name)!.getWorldPosition(new THREE.Vector3()),
    /** What `GLTFLoader` hands `CrewVRM` for a clip file. */
    gltf: (name: string, turns: Record<string, readonly [number, number]>) => ({ scene, animations: [clip(name, turns)] }),
  };
}

/** A real humanoid on `vrmRig`'s bones and one finger, which that rig has not. */
export function fingerHumanoid(): VRMHumanoid {
  const rig = buildRig(1);
  const finger = new THREE.Object3D();
  finger.name = 'J_Bip_leftIndexProximal';
  finger.position.set(0.08, 0, 0);
  rig.raw('leftHand').add(finger);
  return new VRMHumanoid({ ...rig.humanoid.humanBones, leftIndexProximal: { node: finger } });
}
```

**T1 (new file `ui/src/canvas/animation/__tests__/retarget.test.ts`):** (M1; it replaces the existing file)

```ts
/** AD-1364 S1b (#1874): a pack clip moves a real three-vrm humanoid.
 *
 *  These cases replace AD-721e's six, which pinned the defect: from `mixamorig:` names, which `GLTFLoader` never yields,
 *  they expected `hips.quaternion`. That is a role; the node a track must name is `Normalized_<the file's bone name>`. */
import * as THREE from 'three';
import { describe, expect, it } from 'vitest';

import { buildPack, fingerHumanoid, PACK_NAME } from '../../../components/profile/__tests__/packRig';
import { buildRig } from '../../../components/profile/__tests__/vrmRig';
import { retargetToVRM } from '../retarget';

function pose(root: THREE.Object3D, clip: THREE.AnimationClip, time: number): void {
  const mixer = new THREE.AnimationMixer(root);
  mixer.clipAction(clip).play();
  mixer.setTime(time);
}

describe('AD-1364 retargetToVRM', () => {
  it('R1 names the real nodes of the rig and leaves out what a clip must not move', () => {
    const pack = buildPack();
    const humanoid = fingerHumanoid();
    // Both ends of what must be left out exist, so that a missing bone does not decide the result.
    for (const bone of ['root', 'index_01_l', 'neck_01', 'Head']) {
      expect(pack.scene.getObjectByName(bone), `premise: the pack has ${bone}`).toBeDefined();
    }
    for (const role of ['hips', 'leftIndexProximal', 'neck', 'head'] as const) {
      expect(humanoid.getNormalizedBoneNode(role), `premise: the avatar has ${role}`).not.toBeNull();
    }
    const bones = [...PACK_NAME.values(), 'root', 'index_01_l'];
    const clip = pack.clip('idle', Object.fromEntries(bones.map((bone) => [bone, [0, 1] as const])));
    clip.tracks.push(new THREE.VectorKeyframeTrack('pelvis.position', [0, 1], [0, 1, 0, 0, 2, 0]));
    const out = retargetToVRM(clip, pack.scene, humanoid, false);
    expect(out).not.toBeNull();
    const names = out!.tracks.map((track) => track.name);
    const moved = [...PACK_NAME.keys()].filter((role) => role !== 'neck' && role !== 'head');
    expect([...names].sort()).toEqual(moved.map((role) => `Normalized_J_Bip_${role}.quaternion`).sort());
    for (const name of names) {
      const node = humanoid.normalizedHumanBonesRoot.getObjectByName(name.split('.')[0]!);
      expect(node, `${name} is a node`).toBeDefined();
    }
    expect([out!.name, out!.duration]).toEqual(['idle', 1]);
  });

  it.each([
    { model: 'VRM 1', facing: 1 as const },
    { model: 'VRM 0', facing: -1 as const },
  ])('R2 on a $model model the arms point where the arms of the pack point', ({ facing }) => {
    const pack = buildPack();
    const rig = buildRig(facing);
    const clip = pack.clip('talking', {
      pelvis: [0.1, 0.3], spine_02: [0, 0.4], clavicle_l: [0, 0.3], upperarm_l: [0, 1.2], lowerarm_l: [0, 0.9],
      upperarm_r: [0, -1], lowerarm_r: [0, 0.7],
    });
    const out = retargetToVRM(clip, pack.scene, rig.humanoid, facing === -1);
    expect(out).not.toBeNull();
    const reach = (side: 'l' | 'r') => pack.world(`hand_${side}`).sub(pack.world(`upperarm_${side}`));
    const rest = { l: reach('l'), r: reach('r') };
    pose(pack.scene, clip, 0.7);
    pose(rig.scene, out!, 0.7);
    rig.humanoid.update();
    if (facing === -1) rig.scene.rotation.y = Math.PI; // as rotateVRM0 does
    for (const [side, name] of [['l', 'left'], ['r', 'right']] as const) {
      const wanted = reach(side);
      expect(wanted.distanceTo(rest[side]), `premise: the pack's ${name} arm moved`).toBeGreaterThan(0.1);
      const got = rig.world(`${name}Hand`).sub(rig.world(`${name}UpperArm`));
      expect(got.distanceTo(wanted), `${name} arm`).toBeLessThan(1e-3);
    }
  });

  it('R3 a clip with other bone names moves nothing and says so', () => {
    const rig = buildRig(1);
    const source = new THREE.Group();
    const tracks = ['mixamorigLeftArm', 'DEF-upper_armL', 'hips', 'constructor'].map((name) => {
      const bone = new THREE.Object3D();
      bone.name = name;
      source.add(bone);
      return new THREE.QuaternionKeyframeTrack(`${name}.quaternion`, [0, 1], [0, 0, 0, 1, 0, 0, 1, 0]);
    });
    expect(retargetToVRM(new THREE.AnimationClip('idle', 1, tracks), source, rig.humanoid, false)).toBeNull();
  });

  it('R4 leaves the clip of the pack as it was', () => {
    const pack = buildPack();
    const clip = pack.clip('idle', { upperarm_l: [0, 1] });
    const before = [...clip.tracks[0]!.values];
    expect(retargetToVRM(clip, pack.scene, buildRig(1).humanoid, false)).not.toBeNull();
    expect(clip.tracks[0]!.name).toBe('upperarm_l.quaternion');
    expect([...clip.tracks[0]!.values]).toEqual(before);
  });
});
```

R2 has two instances, so T1 runs five tests.

**T2 (new file `ui/src/components/profile/__tests__/CrewVRM.bodyClips.ad1364s1b.test.tsx`):** (M1)

```tsx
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
```

**T3 (new file `ui/src/components/profile/__tests__/MeetingView.bodyState.ad1364s1b.test.tsx`):** (M1)

```tsx
/** AD-1364 S1b (#1874): a tile gives its avatar the body state that belongs to its status. */
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useStore } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

vi.mock('@react-three/fiber', () => ({
  Canvas: ({ children }: any) => <div>{children}</div>,
  useFrame: () => {},
  useThree: (select: any) => select({
    camera: { position: { set: () => {} }, lookAt: () => {}, updateProjectionMatrix: () => {} },
  }),
}));
vi.mock('../../../avatars/useFleetAvatarTelemetry', () => ({ useFleetAvatarTelemetry: () => {} }));
vi.mock('../CrewVRM', () => ({
  CrewVRM: (props: any) => <div data-testid={`crew-vrm-${props.agentId}`} data-body={props.bodyState ?? 'none'} />,
}));

import type { CallStatusKind } from '../callStatus';
import { MeetingView } from '../MeetingView';

const HOST = 'a1';
const PEER = 'a2';

const status = (kind: CallStatusKind) => ({ agentId: HOST, status: { kind, text: '', announcement: '' } });
const body = (id = HOST): string | null => screen.getByTestId(`crew-vrm-${id}`).getAttribute('data-body');

function seed(participants: string[]): void {
  const agent = (id: string): Agent => ({
    id, agentType: 'crew', callsign: id, displayName: '', pool: 'bridge', state: 'active', confidence: 1, trust: 0.5,
    tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as unknown as Agent);
  useStore.setState({
    agents: new Map([[HOST, agent(HOST)], [PEER, agent(PEER)]]),
    chatThreads: new Map([['t1', {
      id: 't1', title: 'Call', participants, created_at: 0, last_active_at: 0, metadata: {},
    }]]),
  });
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(async () => ({
    ok: true, status: 200, json: async () => ({ appearance: { vrm_url: 'Host.vrm' } }),
  })));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState({ agents: new Map(), chatThreads: new Map() });
});

describe('AD-1364 S1b the body state of a tile', () => {
  it('M1 each status has its body state', async () => {
    seed(['captain', HOST]);
    const view = render(<MeetingView threadId="t1" callStatus={status('idle')} />);
    await screen.findByTestId(`crew-vrm-${HOST}`);
    for (const [kind, state] of [
      ['idle', 'idle'], ['listening', 'listening'], ['heard', 'thinking'], ['thinking', 'thinking'],
      ['still_thinking', 'thinking'], ['speaking', 'talking'], ['failed', 'idle'],
    ] as const) {
      view.rerender(<MeetingView threadId="t1" callStatus={status(kind)} />);
      expect(body(), kind).toBe(state);
    }
  });

  it('M2 reduced motion gives none', async () => {
    seed(['captain', HOST]);
    const moving = render(<MeetingView threadId="t1" callStatus={status('speaking')} />);
    await screen.findByTestId(`crew-vrm-${HOST}`);
    expect(body(), 'premise: with motion there is one').toBe('talking');
    moving.unmount();
    vi.stubGlobal('matchMedia', () => ({
      matches: true, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {},
    }));
    render(<MeetingView threadId="t1" callStatus={status('speaking')} />);
    await screen.findByTestId(`crew-vrm-${HOST}`);
    expect(body()).toBe('none');
  });

  it('M3 in a group the speaker talks and the others are idle', async () => {
    seed(['captain', HOST, PEER]);
    render(<MeetingView threadId="t1" speakingAgentId={PEER} />);
    await screen.findByTestId(`crew-vrm-${HOST}`);
    await screen.findByTestId(`crew-vrm-${PEER}`);
    expect(body(HOST)).toBe('idle');
    expect(body(PEER)).toBe('talking');
  });
});
```

**T4-E1** (M1), in `CrewVRM.callStatus.ad1434.test.tsx`

```
<<<<<<< SEARCH
  scene.add(mesh);
=======
  scene.add(mesh);
  const arm = new THREE.Object3D(); // AD-1364: a bone a clip can move
  arm.name = 'Normalized_arm';
  scene.add(arm);
>>>>>>> REPLACE
```

**T4-E2** (M1)

```
<<<<<<< SEARCH
    humanoid: { getNormalizedBoneNode: (name: string) => (name === 'head' ? head : null) },
=======
    humanoid: {
      getNormalizedBoneNode: (name: string) => (name === 'head' ? head : name === 'leftUpperArm' ? arm : null),
    },
>>>>>>> REPLACE
```

**T4-E3** (M1)

```
<<<<<<< SEARCH
    ...view, head, lookAt, mesh, weights,
=======
    ...view, head, arm, lookAt, mesh, weights,
>>>>>>> REPLACE
```

**T4-E4** (M1)

```
<<<<<<< SEARCH
  it('V7 a clip that starts releases the cue, and the cue comes back when it ends', async () => {
=======
  // AD-1364 S1b changed this case. It pinned that a clip releases the cue, because a clip was meant to own the head. A
  // clip now moves the body only, so the cue stays.
  it('V7 a body clip keeps the head and eye cue', async () => {
>>>>>>> REPLACE
```

**T4-E5** (M1)

```
<<<<<<< SEARCH
    await act(async () => { doubles.loads[1]!({ animations: [new THREE.AnimationClip('talking', 1, [])] }); });
    step(20);
    expect(avatar.lookAt.yaw).toBeCloseTo(45, 1);
    avatar.setStatus('thinking', 'talking');
    const held = avatar.head.rotation.y;
    step(30, () => { expect(avatar.head.rotation.y, 'premise: the clip has the head').toBe(held); });
    expect(avatar.lookAt.yaw).toBeCloseTo(0, 1);
    expect(avatar.lookAt.pitch).toBeCloseTo(0, 1);
    const writes = avatar.lookAt.writes;
    step(5);
    expect(avatar.lookAt.writes, 'nothing is written while the clip plays on').toBe(writes);
    avatar.setStatus('thinking');
    step(20);
    expect(avatar.lookAt.yaw).toBeCloseTo(45, 1);
    expect(cueYaw(avatar.head)).toBeCloseTo(0.1, 3);
=======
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
>>>>>>> REPLACE
```

## 5. Enumeration

| What | Search | Result |
|---|---|---|
| Users of the old retarget | Grep `retargetMixamoToVRM\|MIXAMO_TO_VRM` in `ui/src` | `retarget.ts`, its test, `CrewVRM.tsx:436`, `:447` |
| Users of `clipActive` | Grep in `CrewVRM.tsx` | `:578`, `:586`, `:607`, `:615`; all removed |
| Users of `currentBodyStateRef` | the same | `:244`, `:475`, `:494`, `:503`, `:514`; all removed |
| Mounts of `CrewVRM` | Grep `<CrewVRM` in `ui/src`, outside tests | `MeetingView.tsx:192` (gets the prop), `CrewAvatarPopout.tsx:360` (does not) |
| Consumer of the clip files | `CrewVRM.tsx:445` | the first animation of each file |
| Producer of the clip list | `routers/avatars.py:557-578` | `name`, `url`, `duration_s`, `license`; unchanged |

## 6. Mutation table

26 rows. Each `old` is one line and occurs once in its file at stage `final`. The cases named must go red; others may too.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | RT | `    const role = property === 'quaternion' ? PACK_TO_VRM.get(boneName) : undefined;` | `    const role = PACK_TO_VRM.get(boneName);` | R1 |
| 2 | RT | `      q.fromArray(out.values, i).premultiply(parentRest).multiply(undoRest);` | `      q.fromArray(out.values, i);` | R2 |
| 3 | RT | `      q.fromArray(out.values, i).premultiply(parentRest).multiply(undoRest);` | `      q.fromArray(out.values, i).multiply(undoRest);` | R2 |
| 4 | RT | `  const sign = facesBack ? -1 : 1;` | `  const sign = 1;` | R2 (VRM 0), B1 |
| 5 | RT | ``    out.name = `${target.name}.quaternion`;`` | ``    out.name = `${role}.quaternion`;`` | R1, R2, B1 |
| 6 | RT | `  ['upperarm_l', 'leftUpperArm'],` | (none) | R1, R2, B1 |
| 7 | RT | `  return tracks.length === 0 ? null : new THREE.AnimationClip(clip.name, clip.duration, tracks, clip.blendMode);` | `  return new THREE.AnimationClip(clip.name, clip.duration, tracks, clip.blendMode);` | R3, B5 |
| 8 | VR | `  }, [bodyState, clipsReady, vrmReady]);` | `  }, [bodyState, vrmReady]);` | B1 |
| 9 | VR | `    const clip = bodyState === undefined ? undefined : clips.get(bodyState) ?? clips.get('idle');` | `    const clip = bodyState === undefined ? undefined : clips.get(bodyState);` | B3 |
| 10 | VR | `    const clip = bodyState === undefined ? undefined : clips.get(bodyState) ?? clips.get('idle');` | `    const clip = clips.get(bodyState ?? 'idle') ?? clips.get('idle');` | B6 |
| 11 | VR | `        const to = action === currentActionRef.current ? 1 : 0;` | `        const to = 1;` | B2, B3, B8 |
| 12 | VR | `      next.setEffectiveWeight(0).play();` | `      next.play();` | B2, B8 |
| 13 | VR | `                  const clip = retargetToVRM(raw, gltf.scene, vrmReady.humanoid, facesBack(vrmReady));` | `                  const clip = retargetToVRM(raw, gltf.scene, vrmReady.humanoid, false);` | B1 |
| 14 | VR | `    const cueKind = callStatus;` | `    const cueKind = currentActionRef.current ? undefined : callStatus;` | B4, V7 |
| 15 | VR | `    if (head) {` | `    if (head && !currentActionRef.current) {` | B4, V7 |
| 16 | VR | `    if (chest) {` | `    if (chest && !currentActionRef.current) {` | B4 |
| 17 | CS | `  heard: 'thinking',` | `  heard: 'listening',` | M1 |
| 18 | CS | `  speaking: 'talking',` | `  speaking: 'idle',` | M1, M2, M3, B7 |
| 19 | MV | `              bodyState={reducedMotion ? undefined : bodyStateFor(status.kind)}` | `              bodyState={bodyStateFor(status.kind)}` | M2 |
| 20 | VR | `    for (const action of from.keys()) from.set(action, action.getEffectiveWeight());` | `    for (const action of from.keys()) from.set(action, action === currentActionRef.current ? 1 : 0);` | B8 |
| 21 | VR | `      fadeRef.current = Math.min(1, fadeRef.current + delta / 0.3);` | `      fadeRef.current = Math.min(1, fadeRef.current + delta / 0.4);` | B2, B8 |
| 22 | RT | `  ['ball_r', 'rightToes'],` | `  ['ball_r', 'rightToes'], ['root', 'hips'],` | R1 |
| 23 | RT | `  ['ball_r', 'rightToes'],` | `  ['ball_r', 'rightToes'], ['index_01_l', 'leftIndexProximal'],` | R1 |
| 24 | VR | `      neck.quaternion.invert();` | (none) | B9 |
| 25 | VR | `        neck.quaternion.premultiply(bone.quaternion);` | `        neck.quaternion.multiply(bone.quaternion);` | B9 |
| 26 | VR | `      for (let bone = neck.parent; bone && bone !== h.normalizedHumanBonesRoot; bone = bone.parent) {` | `      for (let bone = neck.parent; bone; bone = bone.parent) {` | B9 (VRM 0) |

Revision 2 changes only `CrewVRM.tsx` and T2. Run rows 8 to 16, 20, 21 and 24 to 26 again (14 rows); the results of the other 12 stand.

Rows 2 and 3, rows 9 and 10, and rows 22 and 23 change the same line in two ways. Row 20 is a fade that starts from full weight, as three's own does. If a row survives, report it to the Architect; do not weaken a test.

AD-1434's campaign row 42 no longer applies: its line is gone.

## 7. Milestones

One Builder delegation for M1 and M2, on S1a's commit: 25 blocks in nine files, and two runs at each step. If M1 ends with more than 90 tool calls used, stop there and report; M2 is then a second delegation. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

| Run | Files |
|---|---|
| A | T1, T2, T3, T4 (four files, 24 tests at the end) |
| B | twelve files: the ten of S1a's Run B other than `CrewVRM.callStatus.ad1434` (T4, in Run A), and S1a's T1 and T2 |

T2 mounts the real mixer and humanoid: measure Run A's memory first, and run its files one at a time if it nears the cap.

| Step | Do | Oracle |
|---|---|---|
| M1 | Run B and T4 on the base; write the tests; Run A | B's twelve files and T4's 7 tests pass, and counts are recorded. Then A: **18 fail and 6 pass** (17 and 6 before revision 2 added B9). T1's 5 tests run and fail at the call of `retargetToVRM`, which the base does not export (Vitest imports a missing name as `undefined`, so the file loads and no collection error appears); T2's 9, T3's 3 and V7 fail; the other six of T4 pass |
| M2 | apply RT, CS, VR, MV; Runs A and B; `tsc -b` | A: 24 pass (T1 5, T2 9, T3 3, T4 7); B as before; no type error |
| Revision 2 | on the built candidate: add B9 and run T2; then apply VR-E12; Runs A and B; `tsc -b` | T2 first: only B9 fails, at the neck and not at its premise. Then the M2 oracle |
| Campaign | the orchestrator, section 6 | 26 rows killed |
| M3 | tracking | ledger check exits 0 |

No `not wrapped in act` line is expected in Run A. Report any.

**Every measurement names its tree** in the Build notes. If main is merged after a check, say which checks are of the earlier tree.

## 8. What does not change

- With no clips installed: the resting arms, the sway, the breathing, the cues and the lips.
- `CrewAvatarPopout.tsx`: no `bodyState`, so no clip.
- The clip request, its route and the manifest's format.
- Lip sync and expressions: a clip moves bones, not the face.
- The framing of S1a.

## 9. Follow-ups (not here)

- **S1c, the main lane:** `scripts/animations-fetch.ps1` (pinned downloads, SHA-256, one small file per state), `src/probos/routers/avatars.py:515` (the clip directory follows the working directory, not the platform data directory), and `docs/research/skeletal-animations-license.md` (the pack, its URL and its bone names). **S1c installs no clip on a vessel until the UI that vessel serves contains S1a and S1b.** The merge is not enough: the Captain rebuilds `ui/dist` first.
- The free packs have no listening clip. Listening uses the idle clip with AD-1434's tilt and nods.
- **A limit:** on a rig without `chest` or `upperChest`, the clip's turn of that bone is lost, and nothing makes up for it. Everything above it, the arms too, misses that motion, however large it is. three-vrm's own example has the same limit.
- **Breathing that shows** (#2034): the chest scale is written on the normalized bone and never reaches the mesh. The repair changes B4's chest assertion and mutation row 16, and decides again whether to breathe under a clip.
- **A limit:** VRM 1 does not require a neck bone. An avatar without one keeps the clip's lean in its head.
- **A limit:** `VRM.update` runs the file's node constraints (`VRMC_node_constraint`: roll, aim or rotation) after it has copied the pose to the raw bones. If one of them has the head, the neck or a node above them as its destination, it replaces that rotation, and the head can lean or turn with the clip. No avatar on hand has one: the vessel's avatar files use no node constraint, and the sample's 14 all move helper nodes. Its row is filed on #2034 after this slice merges.
- S2 (faces), S3 (fingers) and S4 (gestures the crew member chooses). For S3: with the arms folded, a small skin-coloured patch shows through the left sleeve of the sample model, probably a straight finger or thumb of the other hand.

## 10. Review brief

Verify these properties, and class each finding as ordinary reach or injected-only.

1. Each track that is kept names a node in the avatar's scene, and moves that bone by the pack bone's turn from its rest.
2. A clip writes no neck, head or eye, and no position, scale or expression.
3. The clip played depends only on `bodyState` and the clips that have arrived, in any order of arrival.
4. The text, the ring, the cues and the body of a tile come from one `CallStatus`.
5. Without clips, without a body state, or with a clip that binds nothing, the avatar behaves as it does without this slice.
6. Unmounting still stops and uncaches the mixer before the scene is disposed of.
7. No change of state and no arriving clip makes the pose jump: a fade starts from the weights last drawn. Once one clip has reached full weight, the weights add up to 1 through every later change to another clip.
8. On an avatar with a neck, and with no node constraint whose destination is the head, the neck or a node above them (a recorded limit, section 9), the head's direction in the scene is the same with and without a clip, in every frame of a fade, for VRM 0 and VRM 1. With no clip the neck has no turn.

## 11. Tracking

- **Build notes:** append to this prompt.
- **PROGRESS.md:** a top entry for AD-1364 S1b. Its heading must not hold the word `open` in its first 120 characters.
- **DECISIONS.md**, under `## Era V`, ASCII: `### AD-1364 S1b -- body clips move the body and follow the call status; the head stays with the status cues (<date>, #1874)`. It says that it replaces AD-1434's rule 14 and AD-721e's Mixamo names, and why listening has no clip of its own.
- `gen_ad_ledger.py` without `--online`, then `--check` exits 0.
- A comment on #1874 with S1c's list for the main lane. It repeats the condition: no clip is installed until the UI the vessel serves contains S1a and S1b, after the Captain has rebuilt `ui/dist`; the merge is not enough.

## 12. PR text and checks

- UI only: the Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- One pull request and one gate with S1a: two slices of one AD. Title: `HXI: a call shows head and shoulders, and the body moves with the call's status`. The body says that S1c installs clips only once the UI the vessel serves contains both slices, not at the merge. It also states the limit on node constraints (section 9). It ends with `Refs #1874`, with no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.

**Orchestrator, in Chromium, before the pull request**

*The files.* Download the Universal Animation Library Standard and Universal Animation Library 2 Standard zips into a new empty scratch directory outside the repository. Record each SHA-256. From the `Unreal-Godot` folder take `UAL1_Standard.glb` and `UAL2_Standard.glb`. A small Node script, kept in another directory, writes three copies whose JSON chunk keeps one animation each:

| File | Animation |
|---|---|
| `idle.glb` | `Idle_Loop` |
| `talking.glb` | `Idle_Talking_Loop` |
| `thinking.glb` | `Idle_FoldArms_Loop` |

Serve them by routes: the list at `/api/avatars/animations`, and the files at `/clips/<name>`. Use `VRM1_Constraint_Twist_Sample.vrm` and S1a's `window.__probeVrm` hook. Nothing is committed, and the live vessel's data directory is not touched. These copies keep the whole binary chunk, so their size says nothing about the size S1c can reach.

| Check | Must hold | A failure reads like |
|---|---|---|
| Premise: the pack | each file's node names include all 20 names of `PACK_TO_VRM` | the pack is not the one described: stop and report the names |
| Premise: a rigid rest | in each file's JSON chunk, every node from the scene's root down to one of those 20 bones has a rigid transform with at most one uniform scale: its `scale`, or the lengths of the three columns of its `matrix`, are finite, strictly positive and equal within 0.1 % (100 or 0.01 is allowed), and the columns of a `matrix` are at right angles within 0.1 % and its determinant is positive | the formula does not hold for this pack: stop and report the nodes |
| Control: no clips | over 3 s of Speaking, the left upper arm bone's rotation changes by less than 0.01 rad | the probe reads the wrong bone |
| Speaking moves the arms | over 3 s, an upper or lower arm bone turns by more than 0.05 rad between two frames 0.5 s apart | nothing bound: read the console warning |
| Thinking is a different pose | the left hand is at least 0.15 m from where Idle holds it, and both hands are in front of the chest bone | the arms are twisted, or the clip did not play |
| She still faces the Captain | in all three clips, the largest of each window: the head bone's up axis is within 6 degrees of vertical, and its forward axis is within 6 degrees of +Z in Idle and Speaking and within 10 in Thinking, whose cue turns it. Before VR-E12, the up axis measured 19.6 / 20.2 / 16.6 degrees at scale 1 and 19.9 / 21.1 / 16.9 at scale 2 (Idle / Speaking / Thinking), and the frames showed the head turned aside | the neck does not undo the torso's turn: report both angles |
| The cues go on | with a clip playing, Thinking's head yaw differs from Speaking's by more than 0.05 rad | a clip has the head |
| It can be seen | at scales 1 and 2, Speaking and Thinking frames measure at least twice the idle spread | the movement is outside the frame |
| Reduced motion | the control's limit holds with clips served | a clip plays |

Keep frames of each status at scales 1 and 2. **If an arm passes through the body, or a pose looks wrong, report it with the frames:** the choice of clip is the Architect's to change.

**The Captain:** first without clips: a 1:1 call looks as it did, with S1a's wider view. After S1c installs the clips and the vessel is restarted: choose Hide chat; speak, wait for the reply and listen. The body is at ease while she listens, the arms fold while she thinks, and she gestures while she speaks. Look at her face too: at ease and while she speaks it points at you and her eyes meet yours; while she thinks they go up and to the side. Drag the tile larger to see her hands. Turn animation effects off: the body is still. If nothing moves, open the browser console (F12): a clip that loaded but has no bone this avatar knows is named there. A console without such a line does not say why. Check that animation effects are not turned off, and open `/api/avatars/animations` to see whether the vessel serves any clip, and which.

## 13. Acceptance criteria

- [ ] The 16 new cases and the rewritten V7 pass; Run B passes with no other existing test edited.
- [ ] All 26 campaign rows are killed.
- [ ] `tsc -b` and the whole UI suite pass; the broad gate is green with a receipt.
- [ ] The Chromium table is recorded with its numbers, the hashes of the downloads and the frames.
- [ ] No byte of the pack is in the repository.
- [ ] No file outside sections 0 and 4 and the trackers changed.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** AD-721e (the player), AD-721i-1 (the licence whitelist), AD-1434 (the status and the cues), AD-721d (each member's own look).

**External** (web pages and one public diff, read 2026-12-24)

| Source | Decision |
|---|---|
| [three-vrm's `loadMixamoAnimation.js`](https://github.com/pixiv/three-vrm/blob/dev/packages/three-vrm/examples/humanoidAnimation/loadMixamoAnimation.js): `parentRest * q * inverse(rest)`, tracks named after the normalized node, X and Z negated for VRM 0 | Adopted, without its hip positions |
| [mercy-protocol pull request 7](https://github.com/guayu12/mercy-protocol/pull/7): converts `Idle_Loop` and `Idle_Talking_Loop` of `UAL1_Standard.glb` for a VRM; lists the bone names; says the rest is a T-pose facing +Z | Names and clips adopted. Its offline conversion is rejected: the formula is short and runs once per clip |
| [ae3d issue 854](https://github.com/aether-lang-dev/ae3d/issues/854): bone and clip lists and hashes of the Standard files; the `Godot` export uses other names | Used to choose the export; the hashes are to be confirmed |
| [A clip list for both libraries](https://tyrbo.ai/free-game-assets/quaternius-universal-animation-library) | Gave `Idle_FoldArms_Loop`; no listening or thinking clip |

`docs/research/reference-projects.md` lists no avatar or body-animation project, so no row changes.

**Blind spots**

- The pack's facts come from other projects, not from a file I opened. The Chromium table checks them first.
- A game idle may lean the torso. It does: on the real pack the head leaned by up to 21 degrees and turned aside. The neck now undoes the torso's turn (rule 3). The first check measured only the up axis and could not see the turn.
- The neck is written before `vrm.update`, and node constraints run inside it, after the pose is copied. `vrmRig.ts` runs only the humanoid's update, and no constraint of the sample model has the head, the neck or a node above them as its destination. So neither B9 nor the Chromium check covers such an avatar (section 9).
- Between a reply and its voice the status is idle for up to 2 s, so folded arms open before she speaks.
- Every tile loads its own clips. S1c keeps each under 1 MB.
- Considered, deferred: a different idle clip per crew member (S4).

## 15. Verified Against Codebase (2026-12-25, base `db25e24b2` plus S1a's emitted files)

```
retarget.ts:26-49      MIXAMO_TO_VRM ('mixamorig:Hips': 'hips', ...)
retarget.ts:62         if (!boneName.startsWith('mixamorig:')) return null;
CrewVRM.tsx:436,447    retargetMixamoToVRM
CrewVRM.tsx:494        if (currentBodyStateRef.current === requested) return;
CrewVRM.tsx:515        }, [bodyState, vrmReady]);
CrewVRM.tsx:578        const clipActive = currentActionRef.current !== null;
MeetingView.tsx:23     import { CALL_IDLE, memberCallStatus, ... } from './callStatus';
MeetingView.tsx:192    <CrewVRM
MeetingView.tsx:200    callStatus={reducedMotion ? undefined : status.kind}
retarget.test.ts:67    expect(retargeted.tracks[0].name).toBe('hips.quaternion');
three-vrm-core.module.js:1815        rigBoneNode.name = "Normalized_" + boneNode.name;
three-vrm-core.module.js:2206,2256   gltf.scene.add(humanoid.normalizedHumanBonesRoot);
three (0.172.0) PropertyBinding.js:144   name.replace( /\s/g, '_' ).replace( _reservedRe, '' );
three PropertyBinding.js:226         if ( childNode.name === nodeName || childNode.uuid === nodeName ) {
three GLTFLoader.js:3677             PropertyBinding.sanitizeNodeName( originalName || '' );
three KeyframeTrack.js:443-444       this.times.slice(); this.values.slice();
three PropertyMixer.js:149-158       original * ( 1 - cumulativeWeight )
three PropertyMixer.js:105-107       mix = weight / currentWeight, then a slerp: the weighted mean for poses about one axis
three AnimationAction.js:43,60       this.loop = LoopRepeat; this.repetitions = Infinity;
three AnimationAction.js:58          this._effectiveWeight = 1;   (so a new action is given 0 before it plays)
three AnimationAction.js:139-148     setEffectiveWeight: .weight = weight, and any scheduled fade stops
three AnimationAction.js:157-167     fadeIn: 0 to 1; fadeOut: 1 to 0
three AnimationMixer.js:542-548      clipAction returns the action it already has for a clip
three Object3D.js:506                this.matrixWorld.decompose( _position, target, _scale );
```

### Absence Verified

```
CLAIM: no production caller passes bodyState
RUN:   Grep 'bodyState' over the ts, tsx, py and script files of the tree
FOUND: CrewVRM.tsx and CrewVRM.callStatus.ad1434.test.tsx only
CLAIM: no Python test reads CrewVRM, MeetingView or canvas/animation
RUN:   Grep 'CrewVRM|MeetingView|canvas/animation' in tests/
FOUND: No matches found
```

## Build notes

Drafted on 2026-12-25 (the clock times below are UTC) from the branch `feat/ad-1364-s1-call-body-language-20261225` (work tree `D:\ProbOS-worktrees\speech-hxi-f145`): the code of S1b is `57354717b` (M2) and, for revision 2, `f071c4dbe` (M3: the neck block and its test case), over its tests `b5398ecca` (M1) and its contract (`2e3326985`, revision 1, with the text repairs of the delta round; `79dffcdc8`, revision 2; `72fd7d465`, the text correction that records the node-constraint limit), all over S1a (code `069b60c9b`, tests `d3389b692`, contract `d475a48ee`) and the base `db25e24b2` (wave 9's last commit; main's `ui/` tree `6e24214a31e813b8b47325ec5fc97a904169c1ab`). S1a and S1b are two slices of AD-1364 S1 (#1874): one branch, one pull request, and no new AD number (the AD ceiling is AD-1436). Counts are those of the contract's revision 2: 25 blocks in nine files (15 edits of production files, 5 edits of an existing test file and 5 whole files, two of them replaced and three new), 16 new test cases in three files and a helper (one file replaces an existing file's six tests), one existing case rewritten, and 26 mutation rows (the first 23, then the rows 24 to 26 that revision 2 added). Nothing was pushed when these notes were drafted.

### What was built

- `2e3326985` the contract, revision 1 (`prompts/ad-1364-s1b-body-clips-follow-the-call-status.md`)
- `b5398ecca` M1: the tests (below), with five edits of `CrewVRM.callStatus.ad1434.test.tsx`
- `57354717b` M2: `retarget.ts` replaced, `callStatus.ts`, `CrewVRM.tsx` and `MeetingView.tsx`
- `66e55aa9b` a merge of `origin/main` (`3f860171c`, the main lane's #2268): 26 files, none under `ui/`, so the `ui/` tree stays `d20591e10cb91882193846d32fc05fd94ef049df` through it
- `0cf1a0fba` the contract's text corrected after the built-candidate review (Review): no block, test or mutation row changed
- `79dffcdc8` the contract, revision 2: the neck counter-turn (block `VR-E12`), the test case B9, mutation rows 24 to 26 and a facing check on two axes (71 insertions, 16 deletions)
- `f071c4dbe` M3, revision 2: B9 in `CrewVRM.bodyClips.ad1364s1b.test.tsx` and the block `VR-E12` in `CrewVRM.tsx`, with the comment on the block that names the node-constraint limit
- `72fd7d465` the contract's text correction that records the node-constraint limit (rule 3, section 9, item 8 of section 10, section 12, section 14 and the provenance line; the one change inside a block is VR-E12's comment)

**The problem.** AD-721e gave `CrewVRM` a clip player that could never move a bone, and no caller asked it to: the retarget wrote `hips.quaternion`, a role name, where the mixer needs the real normalized node (`Normalized_<the file's bone name>`, `three-vrm-core.module.js:1815`); `GLTFLoader` strips the colon of `mixamorig:` names (`PropertyBinding.js:2,144`), so the old map never matched, and the CC0 pack uses Unreal names (Mixamo is not allowed); rest rotations were ignored; a clip that arrived after its state was never played; a clip that bound nothing still took the head, so the sway and AD-1434's cues stopped; and no caller passed `bodyState`. The old `retarget.test.ts` pinned the first defect.

**The change.**
- `retarget.ts`, replaced. For each rotation track of a mapped bone the new value is `parentRest * q * inverse(boneRest)`, with the rests as world rotations in the clip's own file; it needs a rigid rest (a positive scale, equal on all axes). X and Z change sign for a rig that faces -Z, and the track is named after the real normalized node. Hips (rotation only), spine, shoulders, arms, hands, legs and feet move; the head, neck, root, fingers and all positions are dropped. `retargetToVRM` returns null when no track binds.
- `callStatus.ts`: speaking to talking; listening to listening; heard, thinking and still_thinking to thinking; idle and failed to idle.
- `CrewVRM.tsx`: plays the state's clip, else the idle clip, else none (the resting arms return); takes up a clip that arrives late; does not use a clip that binds nothing, and names it once in the console. One 0.3 s fade serves all clips, stepped in the frame loop with `setEffectiveWeight` from the weight each clip has at that moment (a new action is given weight 0 before `play()`; `reset()` and `setLoop` are gone); three's own `fadeIn`, `fadeOut` and `crossFadeTo` start at 0 or 1, so a change during a fade jumped (three 0.172.0, `AnimationAction.js:157-167` and `:673-693`). The head and eye cue go on while a clip plays: this replaces AD-1434's rule 14 and its test V7. The neck undoes the clip's torso turn (revision 2, below). The older breathing code also runs under a clip, as it does without one; it has never been visible on the mesh (Review).
- `MeetingView.tsx` passes the tile's body state, none under reduced motion. A group tile is talking for the speaker and idle for the rest. Listening has no clip of its own: the free packs have none, so it uses the idle clip with AD-1434's tilt and nods.

**Revision 2: the neck undoes the torso's turn.** The first check on the real pack (Real browser (Chromium), below) measured the head's up axis at 16.6 to 21.1 degrees from vertical in the three clips (limit 20), and the frames showed the head bowed and turned aside in all three. A clip turns the hips and the spine, and the neck stayed straight, so the head went with the torso; AD-1434's cue sets the eyes straight ahead of the head, so they were no longer on the Captain. The Architect decided (Review): a counter-turn on the neck, now (rule 3 of the contract's section 2). `CrewVRM.tsx`, block `VR-E12`: each frame, before `vrm.update(delta)`, the neck's rotation is set to the inverse of the product of its ancestors' rotations up to, but not including, `normalizedHumanBonesRoot`, so the head keeps the direction it has without a clip. With no clip the product is the identity and the neck stays at rest, as before; the head code does not change, and a clip still writes no neck. B9 pins it on a VRM 1 and a VRM 0 rig, through the fade too. The contract's text was corrected once more after the delta review of revision 2 (six patches; no block, test or mutation row changed; after the third review round the comment on `VR-E12` also gained the limit, the one change inside a block and no code line): the guarantee holds for an avatar that has a neck bone and whose head, neck and the nodes above them are not the destination of a node constraint (Limits, below).

**Tests.** 16 new cases in three files and a helper, and one existing case rewritten: T1 `retarget.test.ts` (R1 to R4, 5 tests, with R2 on a VRM 1 and a VRM 0 rig), T2 `CrewVRM.bodyClips.ad1364s1b.test.tsx` (B1 to B9, on a real mixer and a real `VRMHumanoid`; B9 is the neck's: it undoes the torso's turn in every frame, the fade too, on both kinds of model), T3 `MeetingView.bodyState.ad1364s1b.test.tsx` (M1 to M3), and V7 of T4 `CrewVRM.callStatus.ad1434.test.tsx` rewritten (a body clip keeps the head and eye cue). The helper `packRig.ts` is a skeleton in the pack's form: Unreal names, a turned armature, a root, one finger.

**Reach.** Ordinary, once clips are installed: `ProfileChatTab.tsx:2989` to `MeetingView` to `CrewVRM`. The avatar popout passes no body state, so it plays no clip, and with no clip installed nothing changes. **No clip may be installed on a vessel until the UI it serves contains S1a and S1b**: the merge alone is not enough, because the vessel serves `ui/dist`, which the Captain rebuilds.

**Limits (the contract's section 9).** A VRM 1 avatar need not have a neck bone, and one without it keeps the clip's lean in its head. And `VRM.update` runs the file's node constraints (`VRMC_node_constraint`: roll, aim or rotation) after it has copied the pose to the raw bones, so an avatar whose file puts a node constraint on the head, the neck or a node above them keeps the constraint's result, and its head can lean or turn with the clip. No avatar on hand has one: the vessel's avatar files, enumerated with the orchestrator's `list_vrm_constraints.py`, are three VRM 1.0 files (its two avatar files and the one under `data/attachments`) with 54 humanoid bones, a neck and 0 node constraints, and the sample model's 14 constraints are all aim or roll with helper nodes as destinations, none on the neck or the head. Neither B9 nor the Chromium checks reach such an avatar: `vrmRig.ts` runs only the humanoid's update. Its follow-up row will be filed on #2034 after this slice merges (Findings recorded), and the contract's section 12 has the pull request body state it.

### Red first (M1) and the focused set (M2)

Run A is T1 to T4: 23 tests at M1 (5, 8, 3 and 7), and 24 at the end, because revision 2 added B9 to T2 (5, 9, 3 and 7). Run B is twelve files: the ten of S1a's Run B other than `CrewVRM.callStatus.ad1434` (which is now T4), plus S1a's two new test files.

**Run A on the base's production files, at M1 (before B9 existed): 17 failed, 6 passed** (the Builder's runs `s1b-a-t2-base` and `s1b-a-rest-base`; T2's peak 333 MB). The first failing assertion of each case:

| Case | First failing assertion |
|---|---|
| T1, R1 to R4 (5 tests) | `TypeError: retargetToVRM is not a function` |
| T2 B1 | `facing 1: turned between two frames: expected 0 to be greater than 0.15` |
| T2 B2 | `complete at 0.3 s: expected +0 to be close to 1.4` |
| T2 B3 | `premise: the idle clip moved the arm: expected 0 to be greater than 0.5` |
| T2 B4 | `premise: the clip plays` |
| T2 B5 | `expected '' to contain 'clip talking moves no bone'` |
| T2 B6 | `the clip was there to play` |
| T2 B7 | `expected 0 to be greater than 1` |
| T2 B8 | `idle 1/2, talking 1/2: expected +0 to be close to 0.7` |
| T3 M1 | `idle: expected 'none' to be 'idle'` |
| T3 M2 | `premise: with motion there is one: expected 'none' to be 'talking'` |
| T3 M3 | `expected 'none' to be 'idle'` |
| T4 V7 | `premise: the clip has the arm: expected 0 to be greater than 1` |

T1 fails at its call, not at loading: the base exports no `retargetToVRM`, and Vitest 4.1.12 imports a missing name as `undefined`, so the file loads (the orchestrator probed this in the lab tree). V1 to V6 pass on the base. **Run B on the base: 84 passed**, with 3 `not wrapped in act` lines (`CrewVRM.mouthClock.bf931`).

**Green (M2, before revision 2).** Run A 23 passed (T1 5, T2 8, T3 3, T4 7) and Run B 84 passed with the same 3 act lines, in the Builder's runs (`s1b-a-final`, `s1b-b1-final`, `s1b-b2-final`; agent `40a35312`, 72 tool calls, 661 s) and in the orchestrator's consolidated check on the frozen candidate (`s1b-cand-a`, 16.2 s, peak 398 MB; `s1b-cand-b1`, peak 424 MB; `s1b-cand-b2`, peak 402 MB; all `exit=0 killed=no`).

**Revision 2 (M3): red, then green** (a Builder delegation of its own, `ad1364-s1b-m3`, agent `06595152`, `claude-sonnet-5.5`, 820 s, about 60 tool calls; brief `builder-ad1364s1b-m3-brief.md`). B9 was added to T2 on the built candidate, before its block, and T2 alone read 8 passed and 1 failed: B9 failed at the neck (the neck's world angle 0.776 rad, about 44.5 degrees, against 0.01) and not at its premise that the torso turned (peak 341 MB). After `VR-E12`: **Run A 24 passed** (T1 5, T2 9, T3 3, T4 7) and **Run B 84 passed** (B1 16, B2 68), with the three `not wrapped in act` lines of `CrewVRM.mouthClock.bf931` as before; peaks 385 to 426 MB. Both edited files equal the checker's emitted files (`oracle-s1b-r4`: `CrewVRM.tsx` sha256 beginning `A61E8B75`, T2 beginning `E71909C7`). The Builder noted that `h.normalizedHumanBonesRoot` is read where the neighbouring lines use `h?.`, so `tsc -b` would decide the typing; it did (below). The campaign's BASE run, the orchestrator's, passed 24 of 24 on the same files.

### Campaign of record

The orchestrator's runner `run_rows_w9.py` (a row counts as killed only when each case its cell names fails), spec `hxi\rows-ad1364s1b.json`, labels `s1b-r*`. **The first campaign** (before revision 2): the BASE passed 23, then 23 rows, 24 runs in all, 0 restore failures, peak 430 MB; every one of the 23 rows was killed by each case its cell names. **Revision 2** added rows 24 to 26 and changed only `CrewVRM.tsx` and T2, so the orchestrator re-ran 14 rows (8 to 16, 20, 21 and 24 to 26; `hxi\campaign-s1b-r2.json` and its log; 10:34:36Z to 10:37:44Z): the BASE passed 24 of 24, all 14 rows were killed by the cases the contract names (3.8 to 5.7 s each; peaks 337 to 409 MB), 15 runs, 0 restore failures, 0 runs not as expected. The 12 rows not re-run (1 to 7, 17 to 19, 22 and 23) do not touch `CrewVRM.tsx` or T2, and their results from the first campaign stand. The contract's 26 rows:

| Rows | What they change | Killed by |
|---|---|---|
| 1 to 7 | the retarget: the role filter, the rest correction, the parent rest, the facing sign, the node naming, an arm bone, the empty clip | R1, R2 (both instances), R2 on VRM 0, R3, B1 and B5 |
| 8 to 13 | `CrewVRM.tsx`: the effect's dependency on `clipsReady`, the idle fallback, `bodyState` undefined, the fade's destination, a new action's zero start, the facing passed by the caller | B1, B2, B3, B6 and B8 |
| 14 to 16 | the cue, the head and the chest released under a clip | B4 and V7 |
| 17 to 19 | the status map (heard, speaking) and reduced motion | M1, M2, M3 and B7 |
| 20 | the snapshot of weights taken as 0 or 1: a fade that starts from full weight | B8 alone |
| 21 | a 0.4 s fade | B2 and B8 |
| 22, 23 | `root` or a finger mapped | R1 |
| 24 to 26 | `CrewVRM.tsx`, the neck block `VR-E12`: the inversion removed, the ancestors' rotations multiplied in the other order, and the loop run on above the humanoid's root (row 26, which only a VRM 0 rig sees) | B9 (row 26: its VRM 0 half) |

B4 and row 16 read the normalized chest scale, which never reaches the mesh (Review): they pin the code, not a visible motion.

### Type check, the whole UI suite and the browser

These ran once, for both slices together, on S1b's code before revision 2; what ran on revision 2 is stated in the bullets below.

- `npx tsc -b`: exit 0 in 28 s (the orchestrator's own chain, on HEAD `57354717b`, which is S1b's M2). The merge of `origin/main` that followed left the `ui/` tree as it was, so a measurement of that tree stands for the tree after the merge. **Again on the revision-2 candidate, before VR-E12's later comment-only edit** (guarded, label `tsc-s1b-rev2`, 10:48:52Z): exit 0 in 23.1 s, peak 1,403 MB, which also settles the typing of `h.normalizedHumanBonesRoot` that the Builder had flagged.
- **The whole UI suite, in two shards:** both passed. Shard 1 of 2 (the chain, in a window with no gate running, `run_suite_bf1089.ps1 -Workers 1`): 296 files and 3,695 tests passed in 748.75 s, `LIVE UNCHANGED: True` (the live archive file). Shard 2 of 2: 295 files and 3,478 tests passed and 1 skipped in 628.58 s, `RESULT: exit=0 killed=no seconds=637.7 peakTreeMB=1,491`, `LIVE UNCHANGED: True`. **Shard 2 ran beside a nightly gate, under a watcher.** The nightly gate `nightly-20261225-010004` (3 workers, started 08:00:04Z by the nightly worktree) was running and stopped the chain's own run of shard 2, because the runner refuses a whole-suite run while a gate runs. So the orchestrator ran shard 2 through `suite_beside.ps1` beside the gate, under its 90% commit-charge watcher, with the main lane's yes of 2026-12-25 08:09Z (comment `8060597430`); a first try at 08:17:16Z ended after two seconds on a wall-limit argument that the capped runner refuses. The watcher never warned.
- **The whole suite:** 591 files and 7,173 tests passed and 1 skipped (wave 9's whole suite had 587 files and 7,154 tests passed and 1 skipped: +4 files and +19 tests, which are S1a's 9 tests in 2 files and S1b's T2 8 and T3 3 in 2 files, minus 1 for T1's six tests replaced by five; these are the totals before revision 2, which added B9, so T2 has 9 tests now).
- **The whole UI suite was not rerun after revision 2.** It ran on `57354717b`, before revision 2's block `VR-E12` and B9 (one test case more), and the totals above are those measurements; the tree has changed in two files since. The focused set of revision 2 is Run A (24 tests), Run B (84), the 14 re-run campaign rows and `tsc -b` before the later comment-only edit; the pull request's CI runs the whole UI suite.
- The orchestrator's consolidated check on the final candidate (HEAD `59891f77b`, whose `ui/` tree is that of `f071c4dbe`; guarded, one worker; labels `s1f-a-t2`, `s1f-a-rest`, `s1f-b1` and `s1f-b2`, all `exit=0 killed=no`, 11.3, 6.6, 6.2 and 18.9 s, peaks 337, 420, 432 and 398 MB): Run A 24 passed (T1 5, T2 9, T3 3, T4 7) and Run B 84 passed (B1 16, B2 68) with the same 3 `not wrapped in act` lines as the base. The broad gate (one, for both slices) and the pull request had not run when these notes were drafted.

### Real browser (Chromium)

- **What ran.** The orchestrator's Chromium runs of the contract's section 12 ("Orchestrator, in Chromium"), on the candidate, with the real animation pack and the real VRM 1.0 sample model (`VRM1_Constraint_Twist_Sample.vrm`, 10,776,032 bytes; a scratch copy outside the repository, served by a route for the avatar URL and never committed), through the orchestrator's lab probe `ad1364-probe.spec.ts` (not part of the change) in its `w1280` project (1280x800; the probe skips the clip checks in its 390 px project). The clips are served by routes (the list at `/api/avatars/animations` and the files at `/clips/<name>`); the live vessel's data directory was not touched. Chromium 148.0.7778.96, WebGL 2.0 through ANGLE on an NVIDIA GeForce RTX 5090 (Direct3D 11). Times are UTC, 2026-12-25.
- **The lab tree, isolation and host.** The lab tree is `speech-hxi-lab1312s3`, made equal to the tree under test by `sync_lab_s4.ps1`, which proves every file by SHA-1: 1,039 files for `ui/src` plus `ui/e2e`, first the candidate before the neck block (its `ui/` tree is `d20591e10cb91882193846d32fc05fd94ef049df`), then the candidate with revision 2's neck block (the tree of the commit `f071c4dbe`, except for one comment on that block that the Architect added after this browser run and that changes no code). The application's API responses were answered inside the browser (stubs and routes), the VRM model and the clips by routes, and the allowlisted page assets and modules by the local lab server (Vite); the hygiene records of both runs list no denied or escaped request or socket and no browser error (the isolation blocks, as expected, the avatar telemetry socket `ws://127.0.0.1:5234/api/agent/avatar-telemetry/stream` and `serviceWorker.register`, and counts them apart). One Playwright process ran at a time, through the orchestrator's wrapper, beside the nightly gate `nightly-20261225-010004` (started 08:00:04Z), under the orchestrator's 90% commit-charge watcher. For the first run that was the first watcher, whose log shows a highest charge of 81.9% and no warning line, with the main lane's yes `8060597430`. For the rerun it was the watcher restarted at 10:42:17Z (the first, of 150 minutes, had ended at 10:42:01Z), with the main lane's note `8063856576` (10:46Z), which agreed to both runs of that window, and the orchestrator's notes on #2173: `8063746955` (pre-start), `8063925386` (START) and `8063974550` (END).
- **The pack.** Quaternius' Universal Animation Library and Universal Animation Library 2 (CC0): the free "Standard" zips from itch.io, downloaded by Chromium in 18 s with no login or payment, sha256 `cc73fc4e495b82958207316596317a3f40b9fa38065bde1027937452da537724` for 15,904,933 bytes and `4008ea208a604773a2b2177d965f0f5d3195498b5bf838c3f5785d68e95f2a68` for 18,735,003 bytes; inside them `UAL1_Standard.glb` (7,618,436 bytes, 43 animations) and `UAL2_Standard.glb` (8,091,444 bytes, 43 animations). A small Node script wrote three copies with one animation each, kept in a scratch directory outside the repository and never committed: `idle.glb` = `Idle_Loop` (6,733,900 bytes, 2.5 s), `talking.glb` = `Idle_Talking_Loop` (6,734,112 bytes, 2.93 s) and `thinking.glb` = `Idle_FoldArms_Loop` (7,208,076 bytes, 2.5 s). Each is 6.7 to 7.2 MB because each keeps the whole binary chunk, so a one-animation file under 1 MB needs real chunk pruning: that is for S1c. No byte of the pack is in the repository.
- **The premise and the control.** The premise passed: all 20 names of `PACK_TO_VRM` are in each file (67 nodes per file) and the rest pose is rigid (22 nodes checked per file, no problem). The control passed in both runs; in the rerun, with no clip served, over 3 s of Speaking (181 frames) the left upper arm bone's rotation changed by 0 rad against a limit of 0.01, with 0 clip requests. The reduced-motion test passed in both runs; in the rerun, with the clips served and animation effects off, the same bone changed by 0 rad over 3 s of Speaking, and the test's premise, that the page moves the arm when motion is allowed, held.
- **First run** (label `s1-cand`, the candidate before the neck block): one run of the probe's 14 tests, 08:57:35Z to 09:00:47Z by its csv (3.2 min by Playwright; peak 2,583 MB; the end and the peak are computed from the csv): the setup checks and the framing test at both widths (S1a's, in S1a's notes) and the five clip tests at 1280 px (the five at 390 px are skipped); 7 passed and 2 failed. The clip tests at scale 1 and at scale 2 held 8 of 9 checks each, and the one that failed was the facing check, which then measured only the head's up axis: 19.60, 20.18 and 16.59 degrees at scale 1 and 19.93, 21.12 and 16.91 at scale 2 (Idle, Speaking, Thinking) against a limit of 20. The orchestrator's first reading of the frames was that the lean was natural; that was wrong: the head was bowed and turned aside in all three clips (the Architect's reading and the orchestrator's second look agree). The Architect decided on the lean (option B, a counter-turn on the neck: the frames fail the row, the check was too weak, the lean defeats AD-1434's eye cue, which looks straight ahead of the head, and the fix is small; the reasons are in the Review section), and the facing check became two axes: the head's up axis within 6 degrees of vertical in all three clips, and its forward axis within 6 degrees of +Z in Idle and Speaking and within 10 in Thinking, whose cue turns the head.
- **Rerun after revision 2** (label `s1r2-cand`; the candidate with the neck block, the lab tree verified by SHA-1; `--project=w1280 -g "clips"`; 10:49:36Z to 10:51:32Z, 116 s, peak of the process tree 2,694 MB, exit 0): 5 tests passed, and **9 of 9 checks hold at scale 1 and at scale 2**:
  - the clips took effect: an arm bone turned from its rest pose by 0.555 rad at scale 1 and 0.540 at scale 2 (limit 0.005), settled 394 and 373 ms after the clips arrived;
  - Speaking moves the arms: over 3 s an arm bone turns by up to 0.591 rad, and by up to 0.418 rad (scale 1) and 0.426 (scale 2) between two frames 0.5 s apart (limit 0.05);
  - Thinking is a different pose: the left hand is 0.496 m (scale 1) and 0.497 m (scale 2) from where Idle holds it (limit 0.15 m), and both hands are in front of the chest bone, 0.113 to 0.157 m (the left 0.119 and the right 0.157 on the mean);
  - she still faces the Captain, on two axes, the largest of each window: the head's up axis from vertical is 0.86 degrees in Idle, 3.14 in Speaking and 4.61 in Thinking (limit 6 in all three; before the neck block 19.60, 20.18 and 16.59 at scale 1, and 19.93, 21.12 and 16.91 at scale 2), and its forward axis from +Z is 1.92, 3.49 and 8.50 degrees (limits 6, 6 and 10); scale 2 gives the same within 0.01 degree;
  - the cues go on: Thinking's head yaw differs from Speaking's by 0.100 rad (limit 0.05);
  - it can be seen: the median frame's RMS against the closest idle frame is 24.8 for Speaking and 31.1 for Thinking against a threshold of 16.9 (twice the idle p90, 8.456) at scale 1, and 28.7 and 32.6 against 19.5 at scale 2;
  - no console warning that a clip moves no bone, failed to load, or that the animation list failed, at either scale.
- **What was seen.** The orchestrator opened the rerun's frames `s1r2-cand-w1280-clips-idle-scale2.png`, `-speaking-c-scale2.png` and `-thinking-c-scale2.png`: in all three the head is level and faces the viewer, the arms still gesture (Speaking) and fold across the chest (Thinking, with the dashed outline), and no crease shows at the neck. In the first run's frames the head was bowed and turned aside in all three. The Architect saw, in the first run's frames with the arms folded, a small skin-coloured patch through the left sleeve, probably a straight finger or thumb of the other hand; it is recorded for S3.
- **The type check.** `npx tsc -b` on the candidate with the neck block (guarded, label `tsc-s1b-rev2`, 10:48:52Z): exit 0, 23.1 s, peak 1,403 MB.
- **Not run:** a real VRM 0 model in a browser; a vessel with the clips installed (S1c installs them, and not before the UI the vessel serves contains both slices); real audio (the harness has none); the clip checks at 390 px wide.

### Review

The reviews are by the `Diff Reviewer` agent on `gpt-6.1-sol` (not the Architect's model family), read-only.

- **The contract** (drafted by `claude-architect`, 2026-12-24). Round 1 (agent `d8af8da5`, 2,173 s): NOT READY. P2: the stage list lacked T4-E5. P2: mutation row 5 was inert (escaped backticks). P2: an interrupted fade jumps (three's `fadeOut` restarts from weight 1, and a fresh action's `_effectiveWeight` is 1). P2: R1's finger and root exclusions had no premise. P2: B2 did not pin the 0.3 s. P3: the served-UI prerequisite was missing from the handoff. P3: the base attribution and anchors. P3: three claims beyond the evidence. Injected-only: a non-uniform source scale.
- **The Architect's revision 1** (call `w23-1874-s1b-rev1`, 06:23 to 06:29Z, 54 patches) adopted all of them and replaced the fade by one stepped in the frame loop.
- **The delta round** (the same agent, 5,125 s in all): NOT READY. P2: an inherited oracle error (T1 fails at its call, so Run A on the base reads 17 failed and 6 passed, not a collection failure; the orchestrator's probe confirmed it). P3: the Captain's console paragraph claimed every cause of a still body. Injected-only P3: a matrix was refused though a rigid one is valid. Injected-only P3: a zero scale passed the check. And one size finding (below). The orchestrator repaired the text as prescribed and committed the contract (`2e3326985`).
- **The Builder** (one delegation for M1 and M2, agent `40a35312`): 72 tool calls (39 by the end of M1), no findings, no departures; every file equal to the oracle (the checker's emitted files) on the first try. Revision 2 (M3) was a delegation of its own (agent `06595152`; Red first and the focused set): no departures, both edited files equal to the oracle.
- **The built candidate** (agent `ddc639a4`, 590 s, report `review-ad1364-s1b-candidate-report.md`): **NOT READY, `Size findings: 0`**, one P2 (ordinary reach, not a regression): the procedural breathing never reaches the mesh. It scales the normalized chest bone, and three-vrm copies only rotations and the hips' position to the raw bones (`three-vrm.module.js:1772-1789`); the block dates from `b6f35e04d` (2026-05-09), S1b only removed its `!clipActive` guard, and B4 and mutation row 16 read the same normalized scale. The orchestrator verified the evidence. **The Architect decided** (a read-only consult, `architect-1874-breathing.out.txt`, session `cc76a2a0`, 08:27 to 08:29Z, exit 0), option A: file it on #2034 as a P3, existing, ordinary reach; keep S1b's code and tests as built; and correct the contract's text (section 2 rule 3, B4's row, section 9 and the header), committed as `0cf1a0fba` with no block, test or row changed. The reasons: the defect is seven months old and S1b neither caused nor worsened it; making it visible scales the head and arms on every avatar and was never seen; and P2 is too high for a missing subtle motion. The wording for it, here and in the other trackers: the breathing code runs under a clip as it does without one, and it is not visible on the mesh.
- **Revision 2: the Architect's decision on the lean** (a read-only consult, `architect-1874-lean2`, session `8b7eaf06`, Opus 5.6, effort high, 09:31:39Z to 09:35:04Z, exit 0; a first attempt at 09:30:56Z failed in 3 s on a relative path for the task file, with no model call). **Option B, a counter-turn on the neck, now; not A (accept the lean as measured) and not C (another clip, or a higher threshold).** The reasons: the frames fail the row (with no clip the head is level and the member looks at the viewer; in all three clip frames at scale 2 the head is bowed and turned to one side, and in Idle and Speaking she looks down past the camera); the check was too weak (it measured only the head's up axis, so a turn to the side never showed, and "the cues go on" reads only the head's local yaw); the lean defeats AD-1434 (for idle, listening and speaking that slice sets the eye angles to 0, straight ahead of the head, `callStatusCues.ts:32-50`, and a 20 degree lean is 0.35 rad against head cues of 0.04 to 0.2 rad; the contract rejects the clip's own head movement because the eyes would drift off the Captain, and a straight neck on a leaning torso does the same); the fix is small (nothing in `ui/src` writes the neck, the head code does not change, and with no clip the neck stays at rest); and not C, because idle leans as much as speaking (19.9 against 21.1 degrees), so changing one clip does not help, S4's gestures could bring the lean back, and a higher threshold would only hide it. The cost the Architect named: one block, one test case, a delta review, 14 mutation rows and a rerun of the Chromium clip checks; no gate repeated. It also asked for a facing check on two axes and for a line for the Captain (look at the face), judged the arm ranges right, and recorded the skin-coloured patch through the left sleeve for S3. The contract: 24 patches (the answer numbered seven of them `13a` to `15b`, which `apply_patches.py` would have skipped silently; `renumber_patches.py` made the headers sequential), each OLD once; the checker reads 25 blocks and 26 rows; committed as `79dffcdc8` (71 insertions, 16 deletions).
- **The delta review of revision 2** (round 2 of the reviews of S1b's candidate: round 1 was the built candidate; a fresh `Diff Reviewer` on `gpt-6.1-sol`, agent `5b316bb5`, dispatched 10:41:19Z, 754 s; brief `review-ad1364-s1b-rev2-brief.md`, report `review-ad1364-s1b-rev2-report.md`): **NOT READY, `Size findings: 0`**, one P2 (ordinary reach, not a regression): `VR-E12` writes the normalized neck before `vrm.update(delta)`, and three-vrm's `VRM.update` runs the node constraints after the humanoid transfer, so an avatar whose neck is the destination of a rotation constraint sourced from a clip-driven bone loses the correction; and no test reaches the constraint phase (`vrmRig.ts:45-46` stubs `VRM.update` with `humanoid.update()`). Everything else held: the ancestor product and its inverse through the fades, the root boundary for VRM 0, no other neck writer, the typing (`VRMCore.humanoid` is non-optional), the two mounts (`MeetingView:192`, `CrewAvatarPopout:360`), B9's power for both facings (rows 24, 25 and 26 fail at 1.5525, 0.1539 and about pi rad), the counts (25 blocks, 26 rows, 16 cases, 24 tests) and the scope. The orchestrator verified the mechanism in `three-vrm.module.js` (lines 3183 to 3190, 4614 to 4631 and 4719 to 4727) and, on the real VRM 1.0 sample (`list_vrm_constraints.py`), found 14 constraints, all aim or roll with non-humanoid helper nodes as destinations: the neck (node 24) and the head are not destinations.
- **The Architect's decision on that P2** (a read-only consult, `architect-1874-constraint`, session `4a8c413c`, Opus 5.6 with a Haiku 5.5 helper, effort high, 10:56:52Z to 10:59:06Z, exit 4 = answered; 9 tool calls were denied, shell `grep` and `ls` reads on the three-vrm file and the vessel's data directory, so the answer rests on its allowed searches): **option A, with a wider limit than proposed; `VR-E12` and B9 stay as built**, with no rebuild, campaign or Chromium rerun. The reasons: the reviewer's mechanism is right (`VRM.update` runs the constraints after the humanoid transfer, `three-vrm.module.js:3184-3187`); no avatar on hand has such a constraint (the vessel's avatar files and the one `.vrm` under `data/attachments`: 0 node constraints, enumerated by the orchestrator; the sample model's 14 move helper nodes); it is not a regression (such an avatar's head turned with the clip before revision 2 as well); it is the same kind of limit as "no neck bone", which the contract already accepts; and the defect was a guarantee that claimed too much, so narrowing it fixes the finding and was the reviewer's own second repair. Not B (a code repair): it would override a rule the avatar's author wrote, for a file nobody has, at the price of a build, a campaign, a review round and a Chromium rerun, and a write after `vrm.update` would be wrong for the hair too. Not C (a load-time check with a console warning): new code for the same absent file. What would change this: a real avatar with a constraint on its head, its neck or a node above them. **The Architect corrected the orchestrator's evidence:** the limit must say "the head, the neck or a node above them" (a constraint on the raw hips, spine or chest also breaks the correction); aim and roll constraints write `destination.quaternion` too (`:4528`, `:4671`); a constraint on the head replaces AD-1434's head cue even without a clip, which is older than this slice; and the hair would not see the correction a frame late, it would never see it (the spring bones recompute their ancestors from the raw neck, `:5551-5553`). **The label:** P2 was fair for a contract that claimed too much; once the text is corrected, what remains is a P3 (reach ordinary in kind, because a valid file can do it; no known avatar does). **The text repair:** six patches, each OLD once, on the provenance line, rule 3, a limit in section 9, item 8 of section 10, the pull request sentence in section 12 and a blind spot in section 14; no block, test or mutation row changed, the checker still reads 25 blocks and 26 rows, and its emitted files equal `oracle-s1b-r4`. The Architect found no rule that exempts a text-only repair from review and asked for a short delta review with the code frozen: that is round 3.
- **Round 3** (a fresh `Diff Reviewer`, agent `99790abe`, 11:01:03Z, 478.527 s (the subagent's recorded duration); brief `review-ad1364-s1b-r3-brief.md`, report `review-ad1364-s1b-r3-report.md`; the text repair only, with the code frozen): **NOT READY, `Size findings: 0`**, two findings, both of ordinary reach and neither a regression: (P2) the code comment on block `VR-E12` still said that the head keeps its direction, without the limit, in the prompt and in `CrewVRM.tsx`; (P3) section 9 said that a follow-up on #2034 records the limit, while no such row existed yet (123 comments, none mentions a constraint). Everything else held: the six patches are exactly the Architect's, the counts are unchanged, and the mechanism, the widening to "a node above them", the three vessel avatars (zero constraints) and the sample's 14 helper-node destinations were each confirmed by the reviewer's own parses.
- **The round-three brake** (the lane's rule; a read-only consult, `architect-1874-brake`, session `f57cfae1`, Opus 5.6, 11:10:38Z to 11:12:02Z, exit 4 = answered, 2 shell reads denied; request `architect-1874-brake.req.md`): **continue, with a round four limited to the text repair**; the files are the build prompt and `CrewVRM.tsx`, with one comment-only exception to the code freeze, in `VR-E12`. The reasons: the P2 has ordinary reach, so convergence says to fix it, and the comment sits at the write itself and promises what section 9 denies; rescope would ship a known false statement to save one comment edit; split has nothing to separate. The Architect found a sibling of the P3: rule 3 said that the breathing defect was "recorded on #2034", which it is not yet. Four patches, each OLD once: VR-E12's comment gains "A node constraint on the head, the neck or a node above them can override this: `VRM.update` applies constraints after this write."; rule 3 and section 9 say that the breathing row and the constraint row are filed on #2034 after this slice merges; the provenance line says that only VR-E12's comment changed inside a block. A Builder (agent `a39f9f0a`, 175 s, brief `builder-ad1364s1b-comment-brief.md`) made the one comment edit in `CrewVRM.tsx` (sha256 `47660C50AB75961CA9B5DFB8170CF36701A8FD2A7825646783FE75A911B13562`, equal to the checker's oracle; one comment line removed and two added; the UI insertions since `79dffcdc8` went from 29 to 30); `tsc -b` and the Chromium run were not repeated for a comment.
- **Round 4** (a fresh `Diff Reviewer`, agent `1ae1a085`, 337 s; brief `review-ad1364-s1b-r4-brief.md`; the delta only): **READY, no finding, `Size findings: 0`**: the delta is exactly the four patches and the one comment edit, the block's comment is the same in the prompt and in `CrewVRM.tsx`, no code line changed, the comment agrees with rule 3 and section 9, and no sentence claims a filing that does not exist (the live issue has 123 comments and no row for the breathing or for the constraint case; both rows are filed after the merge).
- **`Size findings: 1`:** the delta round's `fingerHumanoid()`, an exported fixture factory with one caller. It was recorded for the follow-up under the round-two rule, not deleted (Findings recorded). The built-candidate review's count was 0, and so was the delta review of revision 2's.

### Departures

None from the contract's blocks: the Builders took none. The slips and other departures of the process:

- The built candidates of both slices were committed locally (nothing is pushed) before the Diff Reviewer read them; the reviews ran before anything is pushed, and the S1b review's finding was repaired in the contract text only (`0cf1a0fba`, with the checker's emitted files byte for byte the same).
- The orchestrator's first reading of the real-pack frames (head tilted forward and turned aside, in all three clips) was "natural", and it told the Architect so in the consult request. The Architect read the same frames as bowed and turned aside, a second look by the orchestrator agreed, and the check was changed (revision 2). The probe's first facing check measured only the up axis, which could not see a sideways turn (the Architect's own wording: "my check was too weak").
- The first consult attempt on the lean (09:30:56Z) failed in 3 seconds on a relative path for the task file (the runner changes into the work tree first); a second attempt with absolute paths ran at 09:31:39Z. The first made no model call.
- The Architect's answer numbered seven patches `13a` to `15b`; `apply_patches.py` skips such headers silently (a dry run printed 17 of 24 patches), so `renumber_patches.py` made the headers sequential before the patches were applied, and every OLD matched once.
- The merge commit of `origin/main` ran the AD-734 wire-shape pytest from the pre-commit hook (a few seconds) beside the nightly gate.
- The #2034 progress comment of 07:21Z was 13 minutes late.
- Four untracked files (`AGENTS.md`, `.codex/agents/*.toml`) appeared in the work tree at 07:31:34Z from outside this lane; they are never staged.
- Two result JSON files vanished at 09:25:04Z (the candidate cue probe's `s1-cand-w1280-statuses-scale1.json` and a wave-9 `...-w390-statuses-scale1.json`); the cause is unknown (Windows Defender's operational log holds no removal event between 07:36Z and 09:26Z). Nothing was lost that these notes need: the numbers are in the run logs and in wave 9's merged Build notes.
- The clock: the orchestrator's own reading of the time ran 10 to 13 minutes behind the host clock once more (the window file and the first form of a handoff entry carried 09:52Z and 09:57Z for 10:05Z and 10:08Z; both were corrected from the host clock).
- The orchestrator's commit-charge watcher (150 minutes) ended at 10:42:01Z while a run was about to need it; it was restarted at 10:42:17Z before any run (the old log, kept, shows a highest charge of 81.9% and no warning).

### Findings recorded

To be filed on #2034 after the merge (none is filed yet; the numbers are assigned when the rows are filed):

- **The breathing never reaches the mesh** (P3, existing, ordinary reach; the Architect's ruling, Review). The repair changes B4's chest assertion and mutation row 16, and decides again whether to breathe under a clip.
- **`fingerHumanoid()`** (a size finding): an exported fixture factory with one caller.
- **A node constraint on the head, the neck or a node above them** (P3; the Architect's ruling and row text, `architect-1874-constraint.out.txt`). On an avatar whose file gives one of them a node constraint (`VRMC_node_constraint`: roll, aim or rotation), the head can lean or turn with a body clip: `VRM.update` runs constraints after the humanoid transfer, so they replace the rotation that `CrewVRM` wrote (AD-1364 S1b, `VR-E12`). Reach: ordinary in kind (a valid file can do it), but no known avatar does (checked 2026-12-25: the vessel's avatar files use no node constraint, and the 14 in the VRM 1 sample all move helper nodes). Not a regression. To fix: correct the raw neck after the constraints and before the spring bones, which means running the phases of `VRM.update` separately, or decide which constraints to drop at load; add a test rig that runs a real `VRMNodeConstraintManager`. Take it up when such an avatar appears.
- **Stale comments** (S1a's, still in this tree): four existing tests mention the removed name `FaceFraming` in comments only (`MeetingView.reducedMotion.test.tsx:15`, `MeetingView.captain.test.tsx:27`, `MeetingView.test.tsx:26` and `MeetingView.speaking.test.tsx:16`).

Recorded, not built (the contract's section 9). **S1c, the main lane's slice:** `scripts/animations-fetch.ps1` (pinned downloads, SHA-256, one small file per state), `src/probos/routers/avatars.py:515` (the clip directory follows the working directory, not the platform data directory) and `docs/research/skeletal-animations-license.md`. The pack's own pages hold no file link: the files are on the itch.io pages of Universal Animation Library and Universal Animation Library 2 (checked by GET, nothing downloaded: comment `8059569888` on #1874), and no byte of the pack is in the repository. **S1c installs no clip on a vessel until the UI it serves contains S1a and S1b.** The free packs have no listening clip. On a rig without `chest` or `upperChest` the clip's turn of that bone is lost (three-vrm's own example has the same limit). A VRM 1 avatar need not have a neck bone, and one without it keeps the clip's lean in its head; an avatar whose file puts a node constraint on the head, the neck or a node above them keeps the constraint's result (Limits). S2 (faces), S3 (fingers) and S4 (gestures the crew member chooses) follow; for S3, with the arms folded a small skin-coloured patch shows through the left sleeve of the sample model, probably a straight finger or thumb of the other hand (the Architect accepted it for this slice).

Open for the Captain: #1874 stays open for his live check, so the pull request says `Refs #1874` and carries no closing line. His check, after S1c installs the clips and the vessel is restarted: choose Hide chat, speak, wait for the reply and listen (the body is at ease while the member listens, the arms fold while the member thinks, and the member gestures while speaking), and look at the member's face too: at ease and while speaking it points at him and the eyes meet his; while thinking they go up and to the side.
