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
