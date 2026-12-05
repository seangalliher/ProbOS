/* Cognitive Canvas — Three.js WebGL canvas wrapper (Fix 4,7,10) */

import { useCallback, useEffect, useMemo, useRef } from 'react';
import { Canvas, ThreeEvent } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import * as THREE from 'three';
import { AgentNodes } from '../canvas/agents';
import { Connections } from '../canvas/connections';
import { TeamClusters } from '../canvas/clusters';
import { Effects } from '../canvas/effects';
import {
  HeartbeatPulse, ConsensusFlash, SelfModBloom, RoutingPulse, BackgroundParticles, FeedbackPulse,
} from '../canvas/animations';
import { useStore } from '../store/useStore';
import { modeGrading } from '../canvas/scene';
import type { Agent } from '../store/types';
import { useFleetAvatarTelemetry } from '../avatars/useFleetAvatarTelemetry';
import { crewRefForInstance } from '../navigation/destinations';
import { closeRoomOnCanvasMiss, createCanvasGesture } from '../navigation/canvasMiss';
import { navigate } from '../navigation/navigate';

// Raycaster helper — resolve instanceId to agent (Fix 10). Exported for the AD-1308 S1 path test.
export function AgentRaycastLayer() {
  const agents = useStore((s) => s.agents);
  const agentListRef = useRef<Agent[]>([]);

  // Keep a reference-stable ordered agent list
  agentListRef.current = Array.from(agents.values());

  const handlePointerMove = useCallback((e: ThreeEvent<PointerEvent>) => {
    if (e.instanceId !== undefined && e.instanceId < agentListRef.current.length) {
      const agent = agentListRef.current[e.instanceId];
      useStore.getState().setHoveredAgent(agent, { x: e.nativeEvent.clientX, y: e.nativeEvent.clientY });
    }
    e.stopPropagation();
  }, []);

  const handlePointerOut = useCallback(() => {
    useStore.getState().setHoveredAgent(null);
  }, []);

  const handleClick = useCallback((e: ThreeEvent<MouseEvent>) => {
    // AD-1308 S1: the instance index becomes an identity here, once; the destination never sees an index.
    const ref = crewRefForInstance(agentListRef.current, e.instanceId);
    // AD-1308 S2c: the empty-space close belongs to the Canvas's onPointerMissed; a hit with no agent for its index does nothing.
    if (ref) {
      navigate(ref);
    }
    e.stopPropagation();
  }, []);

  return (
    <AgentNodes
      onPointerMove={handlePointerMove}
      onPointerOut={handlePointerOut}
      onClick={handleClick}
    />
  );
}

export function CognitiveCanvas() {
  const systemMode = useStore((s) => s.systemMode);
  const connected = useStore((s) => s.connected);
  const grading = modeGrading(systemMode);
  // AD-1308 S2c: what the pointer did since it went down inside the wrapper, so onPointerMissed can tell a click from a drag that came back.
  const gesture = useMemo(createCanvasGesture, []);
  const wrapperRef = useRef<HTMLDivElement>(null);
  // OrbitControls follows the pointer on the document, so over the room, the Bridge or the band a drag still orbits the camera: the guard must follow it there too.
  useEffect(() => {
    const doc = wrapperRef.current?.ownerDocument;
    if (!doc) return undefined;
    const move = (e: PointerEvent) => gesture.move(e);
    const up = (e: PointerEvent) => gesture.up(e);
    const cancel = (e: PointerEvent) => gesture.cancel(e);
    doc.addEventListener('pointermove', move, { capture: true });
    doc.addEventListener('pointerup', up, { capture: true });
    doc.addEventListener('pointercancel', cancel, { capture: true });
    return () => {
      doc.removeEventListener('pointermove', move, { capture: true });
      doc.removeEventListener('pointerup', up, { capture: true });
      doc.removeEventListener('pointercancel', cancel, { capture: true });
    };
  }, [gesture]);

  // AD-722b-4a: open the fleet telemetry WS for as long as the canvas
  // is mounted. Frames merge into useStore.avatarTelemetry; canvas
  // children read via selectors (forward markers cover specific consumers).
  const setAvatarTelemetryFrame = useStore((s) => s.setAvatarTelemetryFrame);
  useFleetAvatarTelemetry({
    onFrame: (frame) => {
      setAvatarTelemetryFrame(frame.agent_id, frame.type, frame.payload);
    },
  });

  return (
    <div
      ref={wrapperRef}
      style={{ position: 'absolute', inset: 0, zIndex: 0 }}
      onPointerDownCapture={(e) => gesture.down(e)}
    >
      {/* Disconnected overlay */}
      {!connected && (
        <div style={{
          position: 'absolute',
          top: '50%', left: '50%',
          transform: 'translate(-50%, -50%)',
          color: 'rgba(200, 56, 72, 0.6)',
          fontSize: 16,
          fontFamily: "'Inter', sans-serif",
          textAlign: 'center',
          zIndex: 15,
          pointerEvents: 'none',
          animation: 'pulse-reconnect 2s ease-in-out infinite',
        }}>
          Connection lost &mdash; reconnecting...
        </div>
      )}
      <style>{`
        @keyframes pulse-reconnect {
          0%, 100% { opacity: 0.4; }
          50% { opacity: 0.8; }
        }
      `}</style>
      <Canvas
        camera={{ position: [0, 5, 16], fov: 50, near: 0.1, far: 100 }}
        gl={{ antialias: true, alpha: false, powerPreference: 'high-performance', depth: true, stencil: false }}
        dpr={[1, 2]}
        style={{ background: '#0a0a12' }}
        onPointerMissed={(event) => closeRoomOnCanvasMiss(event, { store: useStore, gesture })}
        onCreated={({ gl }) => {
          gl.setClearColor(grading.tint);
          gl.toneMapping = THREE.ACESFilmicToneMapping;
          gl.toneMappingExposure = 1.0;
        }}
      >
        <ambientLight intensity={0.08} color="#8888a0" />
        <pointLight position={[0, 10, 0]} intensity={0.2} color="#e0dcd4" />

        {/* Fog for depth perception (Fix 4) */}
        <fog attach="fog" args={['#0a0a12', 15, 40]} />

        {/* Background particles (Fix 4, 7) */}
        <BackgroundParticles />

        {/* Agent nodes with raycasting (Fix 10) */}
        <AgentRaycastLayer />
        <TeamClusters />
        <Connections />

        {/* Animations */}
        <HeartbeatPulse />
        <ConsensusFlash />
        <SelfModBloom />
        <RoutingPulse />
        <FeedbackPulse />

        {/* Post-processing */}
        <Effects />

        {/* Camera controls — micro-drift auto-rotate (Fix 7) */}
        <OrbitControls
          enablePan
          enableZoom
          enableRotate
          autoRotate={connected}
          autoRotateSpeed={0.15}
          maxPolarAngle={Math.PI * 0.85}
          minDistance={3}
          maxDistance={30}
          target={[0, 0, 0]}
        />
      </Canvas>
    </div>
  );
}
