/** AD-721 D5: VRM loader + viewer with expression-channel mapping
 *  and TTS-driven mouth animation.
 *
 *  Subscribes to AD-718's `onSpeechEvent` and drives the `aa` blend shape
 *  from a Web Audio analyser (or a synthetic amplitude curve when real-audio
 *  capture is unavailable — see AD-721 D5 / `speechAmplitude.ts`).
 */

import { useEffect, useLayoutEffect, useRef, useState, type ReactElement } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils, VRMHumanBoneName, type VRM } from '@pixiv/three-vrm';
import { onSpeechEvent, getActiveAudioTimeMs } from '../../audio/voice';
import { _attachAnalyserOrSchedule, type FakeAnalyser } from '../../audio/speechAmplitude';
import {
  buildHeuristicTrack,
  mouthClockMs,
  type LipSyncTrack,
  type VowelKey,
  type VisemeKey,
  _VISEME_TARGETS,
} from '../../audio/lipSyncTrack';
import { useLipSyncCapture } from '../../audio/useLipSyncCapture';
import type { LipSyncFrame } from '../../audio/lipSyncCapture';
import type { AgentSignals } from './avatarSignals';
import type { BodyState, CallStatusKind } from './callStatus';
import { easeCue, headCueTarget, restCue, type HeadCue } from './callStatusCues';

/** AD-721b: collect every mesh whose ``morphTargetDictionary`` contains any
 *  of the candidate names. Refactor of the inline traverse block previously
 *  used for the legacy single-vowel ``aa`` set; now also called once per
 *  vowel for the new viseme-weighted driver. Behaviourally identical to the
 *  old block when called with the legacy candidate list (same first-match
 *  semantics, same iteration order). */
export function _collectMorphMeshes(
  scene: any,
  candidates: readonly string[],
): { mesh: any; index: number }[] {
  const out: { mesh: any; index: number }[] = [];
  scene.traverse((o: any) => {
    if (!o.isMesh || !o.morphTargetDictionary) return;
    for (const key of candidates) {
      if (key in o.morphTargetDictionary) {
        out.push({ mesh: o, index: o.morphTargetDictionary[key] });
        break;
      }
    }
  });
  return out;
}

/** AD-721b: per-vowel morph candidate names. Mirrors VRM 1.0 preset names
 *  (``aa/ih/ou/ee/oh``) + VRoid 0.x ``Fcl_MTH_*`` + lowercase aliases. */
export const VOWEL_CANDIDATES: Record<VowelKey, readonly string[]> = {
  aa: ['Fcl_MTH_A', 'A', 'a', 'mouth_a', 'M_A', 'aa'],
  ih: ['Fcl_MTH_I', 'I', 'i', 'mouth_i', 'M_I', 'ih'],
  ou: ['Fcl_MTH_U', 'U', 'u', 'mouth_u', 'M_U', 'ou'],
  ee: ['Fcl_MTH_E', 'E', 'e', 'mouth_e', 'M_E', 'ee'],
  oh: ['Fcl_MTH_O', 'O', 'o', 'mouth_o', 'M_O', 'oh'],
};

interface Props {
  vrmUrl: string;
  agentId: string;
  expressionOverrides: Record<string, number>;
  signals: AgentSignals;
  onLoadError: () => void;
  // AD-721d: agent-authored DSL resting expression. When set, the resting
  // morph is driven across EVERY face mesh that carries the corresponding
  // ``Fcl_*`` morph target — direct mitigation of AD-721 BF de4107b
  // (multi-material face splits where the VRM expression manager binding
  // only points at the first face mesh).
  restingExpression?: string | null;
  // AD-721e / AD-1364: the body clip to play: this state's, else the idle clip, else none, and the arms rest at the
  // sides. Absent (a popout, reduced motion): no clip. A clip moves the body from the shoulders down; the head, the
  // eyes, the breathing and the mouth go on as without one.
  bodyState?: BodyState;
  // AD-1434: the call status the head and eye cues follow. Absent (no call, a
  // popout, reduced motion): no cue. Separate from bodyState, which picks clips.
  callStatus?: CallStatusKind;
  // AD-964: report the measured crown (top-of-head) world-Y once the VRM has
  // loaded, so a gallery slot can aim its camera relative to THIS avatar's
  // head height instead of a fixed face height (crew have different heights).
  // Called at most once per load; absent => no measurement (prior behavior).
  onHeadY?: (crownY: number) => void;
}

// AD-721d: DSL resting-expression names → ordered list of VRM morph candidates.
// First matching morph in a mesh's morphTargetDictionary wins for that mesh.
const RESTING_EXPRESSION_MORPHS: Record<string, readonly string[]> = {
  neutral: [],
  gentle_smile: ['Fcl_MTH_A', 'Fcl_ALL_Joy', 'Joy', 'happy'],
  focused: ['Fcl_ALL_Sorrow', 'Fcl_BRW_Angry', 'angry'],
  alert: ['Fcl_ALL_Surprised', 'Fcl_EYE_Surprised', 'surprised'],
};

/** AD-721d: Drive the DSL-specified resting expression across every face mesh
 * carrying a matching morph target. Direct regression mitigation for the
 * AD-721 BF de4107b multi-material face-split issue: the expression manager
 * binding only updates the first face mesh, so we iterate all meshes whose
 * morphTargetDictionary advertises one of the candidate morph names and write
 * morphTargetInfluences directly.
 *
 * Exported for unit testing — the D9 Vitest fixture invokes this with a
 * 3-face-mesh scene and asserts all 3 indices update.
 */
export function applyRestingExpressionMultiMesh(
  scene: any,
  restingExpression: string,
  weight: number = 1.0,
): number {
  const candidates = RESTING_EXPRESSION_MORPHS[restingExpression];
  if (!candidates || candidates.length === 0) return 0;
  let updated = 0;
  scene.traverse((o: any) => {
    if (!o.isMesh || !o.morphTargetDictionary || !o.morphTargetInfluences) return;
    for (const key of candidates) {
      if (key in o.morphTargetDictionary) {
        const idx = o.morphTargetDictionary[key];
        o.morphTargetInfluences[idx] = weight;
        updated++;
        break;
      }
    }
  });
  return updated;
}

/** AD-1364: whether the rig faces away from the camera before `rotateVRM0` turns it (VRM 0). In the T-pose its left
 *  arm then lies along -X, and rotations about X and Z change sign. Read from the rig, not from the file's version. */
function facesBack(vrm: VRM): boolean {
  const elbow = vrm.humanoid?.getNormalizedBoneNode(VRMHumanBoneName.LeftLowerArm);
  return elbow ? elbow.position.x < 0 : false;
}

/** Set a relaxed A-pose so VRMs without an animation clip don't ship as
 *  T-pose ("arms straight out"). Most VRMs default arms ~90° outward; this
 *  rotates upper arms ~60° down at the shoulder and adds a small elbow bend. */
function applyAPose(vrm: VRM): void {
  const h = vrm.humanoid;
  if (!h) return;
  const set = (name: VRMHumanBoneName, x: number, y: number, z: number) => {
    const node = h.getNormalizedBoneNode(name);
    if (node) node.rotation.set(x, y, z);
  };
  // A left arm along +X comes down with a negative Z rotation, one along -X with a positive one.
  const side = facesBack(vrm) ? -1 : 1;
  set(VRMHumanBoneName.LeftUpperArm, 0, 0, -1.2 * side);
  set(VRMHumanBoneName.RightUpperArm, 0, 0, 1.2 * side);
  set(VRMHumanBoneName.LeftLowerArm, 0, -0.15, -0.1 * side);
  set(VRMHumanBoneName.RightLowerArm, 0, 0.15, 0.1 * side);
  // Slight shoulder relax.
  set(VRMHumanBoneName.LeftShoulder, 0, 0, -0.05 * side);
  set(VRMHumanBoneName.RightShoulder, 0, 0, 0.05 * side);
}

function applyExpressionsFromSignals(vrm: VRM, signals: AgentSignals, overrides: Record<string, number>): void {
  const em = vrm.expressionManager;
  if (!em) return;

  // Reset known channels first to avoid drift.
  for (const name of ['happy', 'sad', 'angry', 'surprised', 'lookUp', 'oh', 'relaxed']) {
    em.setValue(name, 0);
  }

  if (signals.trust_delta > 0) {
    em.setValue('happy', Math.min(1, signals.trust_delta * 2));
  } else if (signals.trust_delta < 0) {
    em.setValue('sad', Math.min(1, -signals.trust_delta * 2));
  }
  if (signals.load > 0.5) {
    em.setValue('lookUp', 0.3);
    em.setValue('oh', 0.3);
  }
  if (signals.working_state === 'blocked') {
    em.setValue('angry', 0.4);
  }
  if (signals.tier3_alert) {
    em.setValue('surprised', 0.6);
  }

  // Overrides bias the baseline AFTER signal-driven weights.
  for (const [name, weight] of Object.entries(overrides)) {
    try {
      em.setValue(name, weight);
    } catch (_err) {
      // Unknown blend-shape names degrade silently — the VRM might not implement them.
    }
  }
}

/** AD-721b-2: sample a rhubarb-derived viseme schedule at ``elapsedMs`` and
 *  return per-vowel weights. Linear scan — schedules are short (typical ~50
 *  frames for a 5s utterance). Reuses ``_VISEME_TARGETS`` so the AD-721b v1
 *  vowel-weighting stays consistent. */
function _sampleRhubarbFrames(
  frames: LipSyncFrame[],
  elapsedMs: number,
): { aa: number; ih: number; ou: number; ee: number; oh: number } {
  const zero = { aa: 0, ih: 0, ou: 0, ee: 0, oh: 0 };
  const t = elapsedMs / 1000;
  let active: LipSyncFrame | null = null;
  for (const f of frames) {
    if (t >= f.time && t < f.time + f.duration) { active = f; break; }
  }
  if (!active) return zero;
  const target = _VISEME_TARGETS[active.viseme as VisemeKey] ?? zero;
  return {
    aa: target.aa,
    ih: target.ih,
    ou: target.ou,
    ee: target.ee,
    oh: target.oh,
  };
}

export function CrewVRM(props: Props): ReactElement {
  return <ParticipantVRM key={JSON.stringify([props.agentId, props.vrmUrl])} {...props} />;
}

function ParticipantVRM({ vrmUrl, agentId, expressionOverrides, signals, onLoadError, restingExpression, bodyState, callStatus, onHeadY }: Props) {
  const vrmRef = useRef<VRM | null>(null);
  const loadCallbacks = useRef({ onLoadError, onHeadY, restingExpression });
  useLayoutEffect(() => {
    loadCallbacks.current = { onLoadError, onHeadY, restingExpression };
  }, [onLoadError, onHeadY, restingExpression]);
  // BF: also keep VRM in state so React mounts <primitive> after load.
  // Updating a ref alone does not trigger a re-render, which previously
  // meant the avatar scene was loaded but never inserted into the R3F tree
  // until some unrelated event (e.g. dragging the window) re-rendered.
  const [vrmReady, setVrmReady] = useState<VRM | null>(null);
  // AD-721e: AnimationMixer + cached clips. The clips cache is populated by
  // a one-shot effect after the VRM mounts; cross-fade transitions on
  // ``bodyState`` change. When no clip is available for the requested
  // state, the procedural breathing loop in useFrame is the fallback.
  const mixerRef = useRef<THREE.AnimationMixer | null>(null);
  const clipsCacheRef = useRef<Map<string, THREE.AnimationClip>>(new Map());
  const currentActionRef = useRef<THREE.AnimationAction | null>(null);
  // AD-1364: one fade for all clips: the weight each had when it began, and how far it has come (1 is done).
  const fadeFromRef = useRef<Map<THREE.AnimationAction, number>>(new Map());
  const fadeRef = useRef(1);
  // AD-1364: counts the clips as they arrive, so that one that comes after its state is still played.
  const [clipsReady, setClipsReady] = useState(0);
  const analyserRef = useRef<AnalyserNode | FakeAnalyser | null>(null);
  const speakingRef = useRef(false);
  // Cache which mouth blendshape names this VRM actually exposes — different
  // exporters use different names (preset 'aa', VRoid 'A', VRM0 'Fcl_MTH_A', etc.)
  const mouthShapesRef = useRef<string[]>([]);
  // Direct morph-target driver: many VRoid 0.x exports split the face into
  // multiple meshes (one per material) and the VRM expression bindings only
  // point at the first one. We collect ALL meshes that have Fcl_MTH_A and
  // drive their morphTargetInfluences directly so the entire face animates.
  const directMouthMeshesRef = useRef<{ mesh: any; index: number }[]>([]);
  // Low-pass smoothed mouth value so the motion feels natural rather than
  // raw analyser noise. Adjusted with exponential smoothing in useFrame.
  const smoothedMouthRef = useRef(0);
  // AD-721b: per-vowel expression-name candidates (subset of VOWEL_CANDIDATES
  // that the loaded VRM actually exposes via expressionManager). Cached at
  // load time alongside mouthShapesRef.
  const vowelShapesRef = useRef<Record<VowelKey, string[]>>(
    { aa: [], ih: [], ou: [], ee: [], oh: [] }
  );
  // AD-721b: per-vowel direct-mesh sets. BF de4107b multi-mesh fix
  // generalised from the single ``aa`` axis to all five vowels. Each entry
  // is the morphTargetInfluences index for that vowel on that mesh.
  const directVowelMeshesRef = useRef<Record<VowelKey, { mesh: any; index: number }[]>>(
    { aa: [], ih: [], ou: [], ee: [], oh: [] }
  );
  // AD-721b: per-vowel smoothed weight, exponential-blended in useFrame.
  const smoothedVowelsRef = useRef<Record<VowelKey, number>>(
    { aa: 0, ih: 0, ou: 0, ee: 0, oh: 0 }
  );
  // AD-721b: active viseme track (null = fallback to amplitude path).
  const currentTrackRef = useRef<LipSyncTrack | null>(null);
  const startedAtMsRef = useRef<number>(0);
  // AD-1434: the eased cue, the pose it moves to (both made at the first frame), and the status that pose is for with
  // the time it began.
  const cueRef = useRef<HeadCue | null>(null);
  const cueTargetRef = useRef<HeadCue | null>(null);
  const cueKindRef = useRef<CallStatusKind | undefined>(undefined);
  const cueSinceRef = useRef(0);

  // AD-721b-2: real-audio capture path. Always-on — honest-degrade chains
  // end-to-end on the server (capture-fail → 0-byte short-circuit, server-fail
  // → backend: "heuristic" → empty frames). When the server returns a non-empty
  // rhubarb schedule, prefer it. When empty, fall through to the existing
  // heuristic path (currentTrackRef from buildHeuristicTrack).
  const lipsync = useLipSyncCapture({ enabled: true, agentId });
  const realFramesRef = useRef<LipSyncFrame[]>([]);
  useEffect(() => { realFramesRef.current = lipsync.frames; }, [lipsync.frames]);

  // Load the VRM once per URL change.
  useEffect(() => {
    if (!vrmUrl) return;
    let mounted = true;
    // Resolve bare filenames (e.g. "Ezri.vrm") against the avatar-serving API.
    // Absolute / root-relative URLs are passed through.
    const resolvedUrl =
      /^(https?:|\/|blob:|data:)/.test(vrmUrl) ? vrmUrl : `/api/system/avatars/${vrmUrl}`;
    const loader = new GLTFLoader();
    loader.register((parser) => new VRMLoaderPlugin(parser));
    loader.load(
      resolvedUrl,
      (gltf: any) => {
        const vrm = gltf.userData?.vrm as VRM | undefined;
        if (!mounted) {
          VRMUtils.deepDispose(vrm?.scene ?? gltf.scene);
          return;
        }
        if (!vrm) {
          VRMUtils.deepDispose(gltf.scene);
          loadCallbacks.current.onLoadError();
          return;
        }
        // VRM 0.x models face -Z; rotate so they face the camera (+Z).
        // No-op for VRM 1.0 models, which already face +Z.
        try { VRMUtils.rotateVRM0(vrm); } catch (_e) { /* older lib versions */ }
        // Disable frustum culling — tight camera + skinned meshes can clip otherwise.
        vrm.scene.traverse((obj: any) => { obj.frustumCulled = false; });
        // Lower the arms — VRMs ship in T-pose by default.
        applyAPose(vrm);
        // AD-721 diagnostics: log material + texture status to console so we
        // can tell whether a "white blob" is a lighting issue vs a texture
        // decode / MToon-default-color issue.
        const matSummary: { name: string; type: string; map: boolean; color?: string }[] = [];
        vrm.scene.traverse((obj: any) => {
          if (obj.isMesh && obj.material) {
            const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
            for (const m of mats) {
              matSummary.push({
                name: obj.name,
                type: m.type || m.constructor?.name,
                map: !!m.map,
                color: m.color?.getHexString?.(),
              });
            }
          }
        });
        // eslint-disable-next-line no-console
        console.log('[AD-721 VRM loaded]', { url: vrmUrl, meta: vrm.meta, materials: matSummary });
        const em: any = vrm.expressionManager;
        const candidates = ['aa', 'a', 'A', 'Fcl_MTH_A', 'mouth_a', 'M_A'];
        const found: string[] = [];
        if (em) {
          // VRM 1.0: em.expressions is a list with name strings.
          // VRM 0.x: em.blendShapeGroups; @pixiv/three-vrm normalises to expressions.
          const known = new Set<string>();
          (em.expressions ?? []).forEach((x: any) => { if (x?.expressionName) known.add(x.expressionName); });
          (em._expressionMap ? Object.keys(em._expressionMap) : []).forEach((n: string) => known.add(n));
          for (const name of candidates) {
            if (known.has(name)) found.push(name);
          }
        }
        mouthShapesRef.current = found;
        // Collect every mesh with a recognised mouth-open morph target so
        // we can drive them all directly (works around incomplete VRM
        // expression bindings on multi-material face meshes).
        // AD-721 BF de4107b: legacy single-vowel ``aa`` set — kept for the
        // fallback amplitude path when buildHeuristicTrack returns null.
        const morphCandidates = ['Fcl_MTH_A', 'A', 'a', 'mouth_a', 'M_A', 'aa'];
        directMouthMeshesRef.current = _collectMorphMeshes(vrm.scene, morphCandidates);

        // AD-721b: per-vowel mesh sets for the viseme-weighted driver. Each
        // vowel gets its own collection across ALL face meshes — the
        // BF de4107b multi-mesh guarantee generalised to all five vowels.
        const vowelKeys: VowelKey[] = ['aa', 'ih', 'ou', 'ee', 'oh'];
        const known = new Set<string>();
        if (em) {
          (em.expressions ?? []).forEach((x: any) => {
            if (x?.expressionName) known.add(x.expressionName);
          });
          (em._expressionMap ? Object.keys(em._expressionMap) : [])
            .forEach((n: string) => known.add(n));
        }
        for (const v of vowelKeys) {
          directVowelMeshesRef.current[v] = _collectMorphMeshes(
            vrm.scene, VOWEL_CANDIDATES[v]
          );
          vowelShapesRef.current[v] = (VOWEL_CANDIDATES[v] as readonly string[])
            .filter((n) => known.has(n));
        }
        // AD-721d: apply DSL resting expression across every face mesh
        // carrying a matching morph target (multi-mesh face-split fix).
        const resting = loadCallbacks.current.restingExpression;
        if (resting && resting !== 'neutral') {
          applyRestingExpressionMultiMesh(vrm.scene, resting, 1.0);
        }
        vrmRef.current = vrm;
        setVrmReady(vrm);
        // AD-964: measure the crown (top-of-head) height once, AFTER the
        // A-pose + VRM0 rotation are applied, so a gallery slot can center the
        // head per-avatar regardless of stature. The bounding box of the posed
        // scene gives the true top-of-head (hair included); each slot renders
        // the avatar at the origin, so local-Y == world-Y. Tier-2: any failure
        // simply skips the callback and the slot keeps its default framing.
        const measureHead = loadCallbacks.current.onHeadY;
        if (measureHead) {
          try {
            const box = new THREE.Box3().setFromObject(vrm.scene);
            if (Number.isFinite(box.max.y) && box.max.y > 0) measureHead(box.max.y);
          } catch {
            /* skip — slot falls back to its default face height */
          }
        }
      },
      undefined,
      (err: unknown) => {
        if (!mounted) return;
        // eslint-disable-next-line no-console
        console.warn('[AD-721 VRM load failed]', { url: resolvedUrl, err });
        loadCallbacks.current.onLoadError();
      },
    );
    return () => { mounted = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [vrmUrl]);

  // AD-721e: load skeletal animation clips after the VRM mounts. Honest-
  // degrades to procedural-only when the server returns an empty manifest
  // (operator hasn't run scripts/animations-fetch.ps1). The cache is keyed
  // by clip name; the cross-fade effect below consumes it.
  useEffect(() => {
    if (!vrmReady) return;
    let cancelled = false;
    mixerRef.current = new THREE.AnimationMixer(vrmReady.scene);
    (async () => {
      try {
        const r = await fetch('/api/avatars/animations');
        if (!r.ok) return;
        const payload = await r.json();
        const clipList: Array<{ name: string; url: string }> = Array.isArray(payload?.clips)
          ? payload.clips
          : [];
        if (clipList.length === 0) return;
        const { retargetToVRM } = await import('../../canvas/animation/retarget');
        const clipLoader = new GLTFLoader();
        for (const meta of clipList) {
          if (cancelled) return;
          await new Promise<void>((resolve) => {
            clipLoader.load(
              meta.url,
              (gltf: any) => {
                if (cancelled) { resolve(); return; }
                const raw = (gltf.animations ?? [])[0] as THREE.AnimationClip | undefined;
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
                resolve();
              },
              undefined,
              (_err) => {
                // eslint-disable-next-line no-console
                console.warn(`[AD-721e] failed to load clip ${meta.name}; skipping`);
                resolve();
              },
            );
          });
        }
      } catch (e) {
        // eslint-disable-next-line no-console
        console.warn('[AD-721e] animations manifest fetch failed; procedural fallback active', e);
      }
    })();
    return () => {
      cancelled = true;
      const mixer = mixerRef.current;
      if (mixer) {
        mixer.stopAllAction();
        mixer.uncacheRoot(vrmReady.scene);
      }
      mixerRef.current = null;
      currentActionRef.current = null;
      fadeFromRef.current.clear();
      clipsCacheRef.current.clear();
    };
  }, [vrmReady]);

  useEffect(() => () => {
    const vrm = vrmRef.current;
    vrmRef.current = null;
    if (vrm) VRMUtils.deepDispose(vrm.scene);
  }, []);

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

  // Subscribe to TTS events for mouth animation.
  useEffect(() => {
    let active = true;
    const off = onSpeechEvent((e) => {
      if (!active || e.agent_id !== agentId) return;
      if (e.type === 'start') {
        // AD-721b: try the heuristic viseme track first; fall back to the
        // AD-721 D5 amplitude analyser path when the track is null/empty.
        const text = e.utterance.text ?? '';
        const rate = e.utterance.rate || 1.0;
        currentTrackRef.current = buildHeuristicTrack(text, { rate });
        startedAtMsRef.current = (typeof performance !== 'undefined'
          ? performance.now() : Date.now());
        // Always wire the analyser too — fallback path needs it AND it costs
        // nothing when the viseme track is active (we just don't read it).
        analyserRef.current = _attachAnalyserOrSchedule(e.utterance);
        speakingRef.current = true;
      } else if (e.type === 'end') {
        speakingRef.current = false;
        analyserRef.current = null;
        currentTrackRef.current = null;
        lipsync.reset();   // AD-721b-2: clear stale rhubarb frames
        // Close all detected mouth shapes (legacy single-vowel set).
        const em = vrmRef.current?.expressionManager;
        if (em) for (const n of mouthShapesRef.current) em.setValue(n, 0);
        for (const { mesh, index } of directMouthMeshesRef.current) {
          if (mesh.morphTargetInfluences) mesh.morphTargetInfluences[index] = 0;
        }
        // AD-721b: zero ALL 5 vowels across ALL meshes (generalises the
        // single-vowel zero above to the new per-vowel sets).
        const vowelKeys: VowelKey[] = ['aa', 'ih', 'ou', 'ee', 'oh'];
        for (const v of vowelKeys) {
          if (em) for (const n of vowelShapesRef.current[v]) em.setValue(n, 0);
          for (const { mesh, index } of directVowelMeshesRef.current[v]) {
            if (mesh.morphTargetInfluences) mesh.morphTargetInfluences[index] = 0;
          }
          smoothedVowelsRef.current[v] = 0;
        }
      }
    });
    return () => {
      active = false;
      off();
      speakingRef.current = false;
      analyserRef.current = null;
      currentTrackRef.current = null;
    };
  }, [agentId]);

  useFrame((_state, delta) => {
    const vrm = vrmRef.current;
    if (!vrm) return;
    applyExpressionsFromSignals(vrm, signals, expressionOverrides);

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
    const t = (typeof performance !== 'undefined' ? performance.now() : Date.now()) / 1000;
    const h = vrm.humanoid;
    const head = h?.getNormalizedBoneNode(VRMHumanBoneName.Head);
    // AD-1434: the call status's head and eye cue. No expression or morph is written here. It goes on while a body clip
    // plays (AD-1364).
    const cueKind = callStatus;
    if (cueKindRef.current !== cueKind) {
      cueKindRef.current = cueKind;
      cueSinceRef.current = t;
    }
    const cue = (cueRef.current ??= restCue());
    const cueTarget = (cueTargetRef.current ??= restCue());
    easeCue(cue, headCueTarget(cueKind, t - cueSinceRef.current, cueTarget), delta);
    // A VRM 0 model's normalized bones face the other way, which reverses pitch and roll but not yaw.
    const facing = (vrm.meta as { metaVersion?: string } | undefined)?.metaVersion === '0' ? -1 : 1;
    // The eyes are written only while the cue or the last written angle is away from rest: each write makes three-vrm
    // apply the look again, which on a rig whose eyes are expressions replaces the lookUp the signals set above.
    const cueAway = Math.abs(cue.eyeYaw) + Math.abs(cue.eyePitch) > 0.01;
    const eyesAway = vrm.lookAt ? Math.abs(vrm.lookAt.yaw) + Math.abs(vrm.lookAt.pitch) > 0.01 : false;
    if (vrm.lookAt && (cueAway || eyesAway)) {
      vrm.lookAt.yaw = cue.eyeYaw;
      vrm.lookAt.pitch = cue.eyePitch;
    }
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
    if (head) {
      const sway = Math.sin(t * 0.6) * 0.03;
      const bob = Math.sin(t * 1.4) * 0.015;
      const speakBob = speakingRef.current ? Math.sin(t * 5) * 0.04 : 0;
      head.rotation.y = sway + cue.yaw;
      head.rotation.x = bob + speakBob + facing * cue.pitch;
      head.rotation.z = facing * cue.roll;
    }
    if (chest) {
      // Subtle breathing — 0.25 Hz, ±1.5%.
      const breathe = 1 + Math.sin(t * 2 * Math.PI * 0.25) * 0.015;
      chest.scale.set(breathe, breathe, breathe);
    }

    if (speakingRef.current) {
      const em = vrm.expressionManager;
      const rhubarbFrames = realFramesRef.current;
      const track = currentTrackRef.current;
      if (rhubarbFrames.length > 0) {
        // AD-721b-2: prefer the real-audio rhubarb schedule when present.
        // BF-283 (2026-05-13): anchor to audio.currentTime when an <audio>
        // element is playing (Piper TTS path) — playbackRate scales it
        // automatically so AD-735 volume + AD-737 emotion rate modulation
        // never drift visemes from audio. Fall back to wall-clock when the
        // audio element is null (e.g. SpeechSynthesisUtterance fallback —
        // rhubarbFrames is empty in that case so this branch isn't hit,
        // but the fallback keeps the contract sound).
        const audioMs = getActiveAudioTimeMs();
        const elapsed = audioMs !== null
          ? audioMs
          : ((typeof performance !== 'undefined'
              ? performance.now() : Date.now()) - startedAtMsRef.current);
        const w = _sampleRhubarbFrames(rhubarbFrames, elapsed);
        const vowelKeys: VowelKey[] = ['aa', 'ih', 'ou', 'ee', 'oh'];
        for (const v of vowelKeys) {
          const target = w[v];
          const k = target > smoothedVowelsRef.current[v] ? 0.30 : 0.18;
          smoothedVowelsRef.current[v] +=
            (target - smoothedVowelsRef.current[v]) * k;
          const value = smoothedVowelsRef.current[v];
          if (em) for (const n of vowelShapesRef.current[v]) em.setValue(n, value);
        }
      } else if (track) {
        // AD-721b viseme-weighted path: sample the track at the current
        // elapsed time, smooth per-vowel (faster attack than release), and
        // write each vowel's smoothed weight to its expression name AND to
        // every direct mesh in directVowelMeshesRef.
        const now = (typeof performance !== 'undefined'
          ? performance.now() : Date.now());
        // BF-931 (#1669): the 'start' event fires when play() is requested, not when the voice is audible, so
        // the wall clock runs ahead of the sound by however long the audio takes to start. Sample on the voice's
        // own clock: closed until it plays, then its time (the rhubarb branch above does the same).
        const elapsed = mouthClockMs(getActiveAudioTimeMs(), now - startedAtMsRef.current);
        const w = track.sample(elapsed);
        const vowelKeys: VowelKey[] = ['aa', 'ih', 'ou', 'ee', 'oh'];
        for (const v of vowelKeys) {
          const target = w[v];
          // 60-fps coefficients pinned per dispatch §3 (HXI Principle #4):
          // attack ~50 ms (k≈0.30), release ~100 ms (k≈0.18).
          const k = target > smoothedVowelsRef.current[v] ? 0.30 : 0.18;
          smoothedVowelsRef.current[v] +=
            (target - smoothedVowelsRef.current[v]) * k;
          const value = smoothedVowelsRef.current[v];
          if (em) for (const n of vowelShapesRef.current[v]) em.setValue(n, value);
        }
      } else {
        // Tier-2 fallback: AD-721 D5 amplitude path verbatim.
        let amp = 0;
        if (analyserRef.current) {
          const buf = new Uint8Array(analyserRef.current.frequencyBinCount);
          analyserRef.current.getByteFrequencyData(buf);
          let sum = 0;
          for (let i = 0; i < buf.length; i++) sum += buf[i];
          amp = sum / buf.length / 255;
        }
        const target = Math.min(1.0, amp * 1.6);
        const k = target > smoothedMouthRef.current ? 0.30 : 0.18;
        smoothedMouthRef.current += (target - smoothedMouthRef.current) * k;
        const value = smoothedMouthRef.current;
        if (em) {
          const targets = mouthShapesRef.current.length > 0
            ? mouthShapesRef.current : ['aa', 'a', 'A'];
          for (const n of targets) em.setValue(n, value);
        }
      }
    } else if (smoothedMouthRef.current > 0.01) {
      smoothedMouthRef.current *= 0.6;
    }
    // Run expression manager + bone update first.
    vrm.update(delta);
    // Direct-write morph influences AFTER vrm.update() so the expression
    // manager doesn't clobber them on multi-mesh face splits.
    if (currentTrackRef.current) {
      // AD-721b: per-vowel direct write across ALL meshes per vowel.
      const vowelKeys: VowelKey[] = ['aa', 'ih', 'ou', 'ee', 'oh'];
      for (const v of vowelKeys) {
        const value = smoothedVowelsRef.current[v];
        for (const { mesh, index } of directVowelMeshesRef.current[v]) {
          if (mesh.morphTargetInfluences) mesh.morphTargetInfluences[index] = value;
        }
      }
    } else {
      // Fallback: AD-721 BF de4107b legacy single-vowel direct write.
      const v = smoothedMouthRef.current;
      for (const { mesh, index } of directMouthMeshesRef.current) {
        if (mesh.morphTargetInfluences) mesh.morphTargetInfluences[index] = v;
      }
    }
  });

  return vrmReady ? <primitive object={vrmReady.scene} /> : null;
}

export { applyExpressionsFromSignals as _applyExpressionsFromSignals };
