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
