import { useState } from 'react';
import type { Agent, AgentProfileData } from '../../store/types';
import { validProfile } from '../../hooks/useProfileResource';
import { crewScopeFetch } from '../../utils/crewScopeFetch';
import { readResource } from '../../utils/resourceState';
import { AccessDraftStrip, useAccessDraft } from '../crew/AccessDraftStrip';
import {
  draftStatus, formatSeconds, isSuccess, PRE_READ_FAILED, readAnswer, refusalMessage, SOURCE_NOT_REPORTED, staleText,
  type AccessDraft, type WriteAnswer,
} from '../crew/accessDraft';
import { NOT_REPORTED, reportedNumber } from '../crew/crewTruth';
import { Range } from '../ui/Range';

interface Props {
  profileData: AgentProfileData | null;
  agent: Agent;
  onRefresh?: () => void;
}

type CooldownDraft = Extract<AccessDraft, { kind: 'cooldown' }>;

export function ProfileHealthTab({ profileData, agent, onRefresh }: Props): React.JSX.Element {
  const host = useAccessDraft(agent.id, true);
  const base = profileData?.proactiveCooldown ?? null;
  const confidence = profileData?.confidence;
  const stateColor = profileData?.state === 'active' ? '#80c878' : '#f0b060';
  // AD-1312 S4 (S4-D8): the value Apply's fresh read found, kept with the draft it was read for, so that draft stays stale
  // whatever the room's reload brings.
  const [found, setFound] = useState<{ draft: CooldownDraft; value: number | null } | null>(null);
  const draft = host.access?.draft.kind === 'cooldown' ? host.access.draft : null;
  const checked = found !== null && found.draft === draft;
  const currentCooldown = checked ? found.value : base;
  const cooldownNow = (currentCooldown === null ? NOT_REPORTED : formatSeconds(currentCooldown)) + (checked ? ' at the last Apply check' : '');
  const shown = draft === null ? base : draft.seconds;

  function formatUptime(seconds: number): string {
    if (seconds < 60) return `${Math.floor(seconds)}s`;
    const min = Math.floor(seconds / 60);
    if (min < 60) return `${min}m`;
    const hr = Math.floor(min / 60);
    if (hr < 24) return `${hr}h ${min % 60}m`;
    const days = Math.floor(hr / 24);
    return `${days}d ${hr % 24}h`;
  }

  const changeCooldown = (seconds: number): void => {
    if (base === null || host.access?.applying) return;
    if (seconds === base) {
      host.discard();
      return;
    }
    host.open({
      kind: 'cooldown', agentId: agent.id, callsign: agent.callsign || agent.id, itemName: 'Proactive think interval', itemId: 'cooldown',
      rowKey: 'cooldown', seconds, from: String(base), fromText: formatSeconds(base), sourceText: SOURCE_NOT_REPORTED,
    });
  };

  const onRangeKeyDown = (event: React.KeyboardEvent<HTMLInputElement>): void => {
    if (event.key !== 'Escape' || host.access === null) return;
    event.preventDefault();
    host.discard();
  };

  const apply = async (draft: CooldownDraft): Promise<void> => {
    if (!host.begin(draft)) return;
    let fresh: AgentProfileData;
    try {
      fresh = await readResource(`/api/agent/${encodeURIComponent(agent.id)}/profile`, (value): value is AgentProfileData => validProfile(value, agent.id));
    } catch {
      host.settle(draft, PRE_READ_FAILED);
      return;
    }
    if (!host.isCurrent(draft)) return;
    if (String(fresh.proactiveCooldown) !== draft.from) {
      setFound({ draft, value: fresh.proactiveCooldown });
      host.settle(draft, staleText(`${fresh.proactiveCooldown === null ? NOT_REPORTED : formatSeconds(fresh.proactiveCooldown)} at the last Apply check`, draft.fromText));
      host.discardRef.current?.focus();
      onRefresh?.();
      return;
    }
    let answer: WriteAnswer | null;
    try {
      const response = await crewScopeFetch(`/api/agent/${agent.id}/proactive-cooldown`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ cooldown: draft.seconds }),
      });
      answer = await readAnswer(response);
    } catch {
      answer = null;
    }
    const refusal = answer === null ? null : refusalMessage(answer);
    if (refusal !== null) {
      host.settle(draft, refusal);
      return;
    }
    onRefresh?.();
    if (answer === null) {
      host.settle(draft, 'No answer. The profile is read again to show the current interval.');
      return;
    }
    if (!isSuccess(answer)) {
      host.settle(draft, `The ship answered HTTP ${answer.status}. The profile is read again to show the current interval.`);
      return;
    }
    const sent = answer.body !== null && typeof answer.body === 'object' ? (answer.body as { cooldown?: unknown }).cooldown : undefined;
    const reported = reportedNumber(sent);
    if (reported === null) host.finish(draft, 'Applied; the ship did not report the new interval.', 'cooldown-draft');
    else if (reported === draft.seconds) host.finish(draft, `Applied. The think interval is now ${formatSeconds(reported)}.`, 'cooldown-draft');
    else host.finish(draft, `Applied; the ship reports ${formatSeconds(reported)}.`, 'cooldown-draft');
  };

  return (
    <div style={{ padding: '12px 14px', overflowY: 'auto', height: '100%', fontSize: 12 }}>
      {/* Confidence */}
      <div style={{ marginBottom: 12 }}>
        <div style={{ color: '#8888a0', fontSize: 10, textTransform: 'uppercase', marginBottom: 4 }}>
          Confidence
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <div style={{
            flex: 1, height: 6, borderRadius: 3,
            background: 'rgba(255,255,255,0.06)', overflow: 'hidden',
          }}>
            <div style={{
              height: '100%',
              width: `${(confidence ?? 0) * 100}%`,
              background: '#5090d0',
              borderRadius: 3,
            }} />
          </div>
          <span style={{ color: '#e0dcd4', fontSize: 12 }}>
            {confidence === undefined ? 'Unknown' : `${(confidence * 100).toFixed(0)}%`}
          </span>
        </div>
      </div>

      {/* State */}
      <div style={{ marginBottom: 12 }}>
        <div style={{ color: '#8888a0', fontSize: 10, textTransform: 'uppercase', marginBottom: 4 }}>
          Status
        </div>
        <span style={{ color: stateColor, textTransform: 'capitalize' }}>{profileData?.state ?? 'Unknown'}</span>
      </div>

      {/* Memory count */}
      {profileData && (
        <div style={{ marginBottom: 12 }}>
          <div style={{ color: '#8888a0', fontSize: 10, textTransform: 'uppercase', marginBottom: 4 }}>
            Stored agent-membership episodes
          </div>
          <span style={{ color: '#e0dcd4' }}>
            {profileData.memoryCount === null ? 'Unknown' : `${profileData.memoryCount} episode${profileData.memoryCount !== 1 ? 's' : ''}`}
          </span>
          <div style={{ color: '#8888a0', fontSize: 10, overflowWrap: 'anywhere' }}>
            {profileData.memoryCountMetadata
              ? `${profileData.memoryCountMetadata.status}; subject ${profileData.memoryCountMetadata.subjectId ?? 'unknown'}; sampled ${profileData.memoryCountMetadata.sampleCompletedAt ?? 'unknown'}`
              : 'Sample time/scope unverified.'}
          </div>
        </div>
      )}

      {/* Uptime */}
      {profileData && (
        <div style={{ marginBottom: 12 }}>
          <div style={{ color: '#8888a0', fontSize: 10, textTransform: 'uppercase', marginBottom: 4 }}>
            System runtime uptime
          </div>
          <span style={{ color: '#e0dcd4' }}>{profileData.uptime === null ? 'Unknown' : formatUptime(profileData.uptime)}</span>
          <div style={{ color: '#8888a0', fontSize: 10, overflowWrap: 'anywhere' }}>
            {profileData.uptimeMetadata
              ? `${profileData.uptimeMetadata.status}; sampled ${profileData.uptimeMetadata.sampleCompletedAt ?? 'unknown'}`
              : 'Sample time/scope unverified.'}
          </div>
        </div>
      )}

      {/* Proactive Think Interval (Phase 28b) — crew only (BF-017) */}
      {((profileData && profileData.isCrew && profileData.proactiveCooldown != null) || draft !== null) && (
        <section ref={host.regionRef} tabIndex={-1} style={{ marginBottom: 12 }}>
          <div style={{ color: '#8888a0', fontSize: 10, textTransform: 'uppercase', marginBottom: 4 }}>
            Proactive Think Interval
          </div>
          {base !== null && shown !== null && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Range
                aria-label="Proactive think interval"
                data-access-opener="cooldown"
                min={60}
                max={1800}
                step={30}
                value={shown}
                onChange={(event) => changeCooldown(Number(event.target.value))}
                onKeyDown={onRangeKeyDown}
                style={{ flex: 1, accentColor: '#5090d0' }}
              />
              <span style={{ color: '#e0dcd4', fontSize: 12, minWidth: 36, textAlign: 'right' }}>
                {formatSeconds(shown)}
              </span>
            </div>
          )}
          <div style={{ color: '#555568', fontSize: 10, marginTop: 2 }}>
            How often this crew member reviews activity independently
          </div>
          {host.access !== null && draft !== null && (
            <AccessDraftStrip
              host={host}
              access={host.access}
              testId="cooldown-draft"
              focusDiscardOnMount={false}
              status={draftStatus(draft, agent.id, currentCooldown === null ? null : String(currentCooldown))}
              nowText={cooldownNow}
              onApply={() => { void apply(draft); }}
            />
          )}
          {host.outcome !== null && <div role="status" data-testid="cooldown-draft-outcome">{host.outcome}</div>}
        </section>
      )}

      {/* Agent ID */}
      <div>
        <div style={{ color: '#8888a0', fontSize: 10, textTransform: 'uppercase', marginBottom: 4 }}>
          Agent ID
        </div>
        <span style={{ color: '#555568', fontSize: 10, wordBreak: 'break-all' }}>
          {agent.id}
        </span>
      </div>
    </div>
  );
}
