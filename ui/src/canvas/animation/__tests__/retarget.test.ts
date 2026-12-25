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
