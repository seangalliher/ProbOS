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
