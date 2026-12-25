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
