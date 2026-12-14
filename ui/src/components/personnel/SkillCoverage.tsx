/**
 * AD-1011: Skill Coverage — the ship-wide skill registry view (#815 view 1).
 *
 * The civilization-level counterpart to the per-agent skill profile: for every
 * skill in the registry, how many crew hold it (and who, at what proficiency),
 * and which skills have NO holder (the coverage gap). Bound to the read-only
 * `GET /api/skills/coverage` aggregate (AD-1011 backend). The per-agent skill
 * *assignment* surface is the Profile Service tab (AD-983b/c) + SkillLibrary
 * CRUD; this is the read-only coverage lens above them.
 *
 * AD-1312 S1b: the read goes through the resource model. A read that fails is a failure on a status with Retry, never zero
 * skills; a body is accepted only when every member the rows read has the shape they read; an empty result says what
 * it cannot tell, and the summary and the possible-false-gap note show only for a result with skills.
 *
 * HXI compliance: stroke-only chrome, amber/teal accents, red gap flag, no emoji.
 */

import { useState, useEffect, useCallback, useRef } from 'react';

import { ResourceStatus } from '../ui/ResourceStatus';
import { Button } from '../ui/Button';
import { Disclosure } from '../ui/Disclosure';
import { failedResource, idleResource, loadingResource, readErrorStatus, readResource } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';

interface Holder {
  agent_id: string;
  callsign: string;
  proficiency: number;
  proficiency_label: string;
}

interface SkillCoverageRow {
  skill_id: string;
  name: string;
  category: string;
  holder_count: number;
  holders: Holder[];
  gap: boolean;
}

interface CoverageResponse {
  skills: SkillCoverageRow[];
  crew_count: number;
  gap_count: number;
}

export interface SkillCoverageProps {
  deps?: { fetchCoverage?: () => Promise<CoverageResponse> };
}

// The state's one subject; the reads of one mount are told apart by their controller, not by identity.
const COVERAGE = 'skill-coverage';
const EMPTY_COVERAGE = 'No skills returned. Coverage is empty when the skill registry or skill service is not available.';
const GAP_LIMIT = 'Crew whose skill profile could not be read count as crew but not as holders, so a skill they hold can show as a gap.';

// A body is accepted only when every member the rows read has the shape they read, so a malformed member fails the
// read instead of throwing while the rows render (S1b-D10).
function isObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

function isHolder(member: unknown): boolean {
  return isObject(member) && typeof member.agent_id === 'string' && typeof member.callsign === 'string'
    && typeof member.proficiency_label === 'string' && isFiniteNumber(member.proficiency);
}

function isCoverageRow(member: unknown): boolean {
  return isObject(member) && typeof member.skill_id === 'string' && typeof member.name === 'string'
    && typeof member.category === 'string' && isFiniteNumber(member.holder_count) && typeof member.gap === 'boolean'
    && Array.isArray(member.holders) && member.holders.every(isHolder);
}

function isCoverageResponse(payload: unknown): payload is CoverageResponse {
  return isObject(payload) && Array.isArray(payload.skills) && payload.skills.every(isCoverageRow)
    && isFiniteNumber(payload.crew_count) && isFiniteNumber(payload.gap_count);
}

async function fetchCoverageApi(signal?: AbortSignal): Promise<CoverageResponse> {
  return readResource('/api/skills/coverage', isCoverageResponse, signal);
}

function readCoverage(data: CoverageResponse): ResourceState<CoverageResponse> {
  const status = data.skills.length === 0 ? 'empty' : 'ready';
  return {
    identity: COVERAGE, status, data, refreshing: false, stale: false, observedAt: Date.now(), lastSuccess: status,
    retryable: false,
  };
}

export default function SkillCoverage({ deps }: SkillCoverageProps = {}) {
  const _fetch: (signal?: AbortSignal) => Promise<CoverageResponse> = deps?.fetchCoverage ?? fetchCoverageApi;
  const [state, setState] = useState<ResourceState<CoverageResponse>>(
    () => loadingResource(idleResource<CoverageResponse>(COVERAGE), COVERAGE),
  );
  const [expanded, setExpanded] = useState<string | null>(null);
  const reading = useRef<AbortController | null>(null);
  const regionRef = useRef<HTMLElement>(null);

  // One read at a time: a new read (Retry, or another fetcher) and the unmount abort the one before, whose answer then
  // changes nothing. Nothing of an earlier read stays on screen while the new one is pending.
  const load = useCallback(() => {
    reading.current?.abort();
    const controller = new AbortController();
    reading.current = controller;
    setState(loadingResource(idleResource<CoverageResponse>(COVERAGE), COVERAGE));
    _fetch(controller.signal).then(
      (data) => { if (!controller.signal.aborted) setState(readCoverage(data)); },
      (error: unknown) => {
        if (!controller.signal.aborted) setState(failedResource(idleResource<CoverageResponse>(COVERAGE), readErrorStatus(error)));
      },
    );
  }, [_fetch]);

  useEffect(() => {
    load();
    return () => reading.current?.abort();
  }, [load]);

  const retry = (): void => { regionRef.current?.focus(); load(); };

  const data = state.status === 'ready' || state.status === 'empty' ? state.data : null;

  const barWidth = useCallback((n: number): number => {
    const max = Math.max(1, data?.crew_count ?? 1);
    return Math.round((n / max) * 100);
  }, [data]);

  return (
    <section ref={regionRef} tabIndex={-1} data-hxi-focus="" aria-label="Skill coverage">
      {data === null ? (
        <ResourceStatus label="Skill coverage" state={state} onRetry={retry} />
      ) : (
        <div data-testid="skill-coverage" style={{ fontFamily: "'JetBrains Mono', monospace", color: '#c8c8d4', marginBottom: 18 }}>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, marginBottom: 8 }}>
            <span style={{ fontSize: 11, color: '#a8a8b8', letterSpacing: 0.5 }}>Skill Coverage</span>
            {data.skills.length > 0 && (
              <span data-testid="skill-coverage-summary" style={{ fontSize: 10, color: '#8888a0' }}>
                {data.skills.length} skills · {data.crew_count} crew · {data.gap_count} gaps
              </span>
            )}
          </div>

          {data.skills.length > 0 && (
            <div data-testid="skill-coverage-limit" style={{ fontSize: 10, color: '#8888a0', marginBottom: 8 }}>
              {GAP_LIMIT}
            </div>
          )}

          {data.skills.length === 0 ? (
            <div data-testid="skill-coverage-empty" style={{ fontSize: 11, color: '#8888a0', padding: '6px 0' }}>
              {EMPTY_COVERAGE}
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              {data.skills.map((s) => {
                const accent = s.gap ? '#d05050' : '#50b0a0';
                const isOpen = expanded === s.skill_id;
                const expandable = s.holders.length > 0;
                const rowStyle: React.CSSProperties = { background: 'transparent', border: 'none', cursor: expandable ? 'pointer' : 'default', color: '#c8c8d4', padding: '2px 0', width: '100%', textAlign: 'left', display: 'flex', alignItems: 'center', gap: 10 };
                const rowContent = (
                  <>
                    <span style={{ fontSize: 11, minWidth: 160 }}>{s.name}</span>
                    {/* coverage bar */}
                    <span style={{ flex: 1, height: 6, background: 'rgba(255,255,255,0.06)', borderRadius: 3, overflow: 'hidden', minWidth: 60 }}>
                      <span style={{ display: 'block', height: '100%', width: `${barWidth(s.holder_count)}%`, background: accent }} />
                    </span>
                    <span style={{ fontSize: 10, color: s.gap ? '#d05050' : '#8888a0', minWidth: 54, textAlign: 'right' }}>
                      {s.gap ? 'GAP' : `${s.holder_count} crew`}
                    </span>
                  </>
                );
                return (
                  <div key={s.skill_id} data-testid={`coverage-${s.skill_id}`} style={{ borderLeft: `3px solid ${accent}`, paddingLeft: 8 }}>
                    {expandable ? (
                      <Disclosure
                        data-testid={`coverage-row-${s.skill_id}`}
                        expanded={isOpen}
                        onToggle={() => setExpanded(isOpen ? null : s.skill_id)}
                        style={rowStyle}
                      >
                        {rowContent}
                      </Disclosure>
                    ) : (
                      <Button data-testid={`coverage-row-${s.skill_id}`} style={rowStyle}>
                        {rowContent}
                      </Button>
                    )}
                    {isOpen && expandable && (
                      <div data-testid={`coverage-holders-${s.skill_id}`} style={{ fontSize: 9, color: '#8888a0', padding: '2px 0 6px 0' }}>
                        {s.holders.map((h) => (
                          <span key={h.agent_id} style={{ marginRight: 10 }}>
                            {h.callsign || h.agent_id} <span style={{ color: '#50b0a0' }}>({h.proficiency_label})</span>
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </section>
  );
}

export { fetchCoverageApi };
