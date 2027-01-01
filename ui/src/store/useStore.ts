/* Zustand reactive state store — single source of truth for HXI (AD-255) */

import { create } from 'zustand';
import { soundEngine } from '../audio/soundEngine';
import {
  initialToolProgress, isToolProgressType, parseToolProgress, reduceToolProgress,
} from './liveToolProgress';
import type { ToolProgressState } from './liveToolProgress';
import { liveReadFence } from './liveReadFence';
import { WorkItemReconciler, bindWorkItemReconciler } from './workItemReconciliation';
import type { WorkItemReadState } from './workItemReconciliation';
import type {
  Agent, Connection, PoolInfo, PoolGroupInfo, SystemMode, DagNode, ChatMessage, SelfModProposal,
  BuildProposal, BuildFailureReport, BuildReviewNotes, ArchitectProposalView, BuildQueueItem, MissionControlTask,
  AgentTaskView, NotificationView,
  AgentProfileMessage, AgentConversation,  // AD-406
  WardRoomChannel,  // AD-407
  WardRoomThread, WardRoomPost,  // AD-407c
  Assignment,  // AD-408
  ScheduledTaskView,  // Phase 25a
  WorkItemView, BookingView, BookableResourceView,  // AD-497
  WorkTypeDefinitionView, WorkItemTemplateView,  // AD-498
  StateSnapshot, TrustUpdateEvent, HebbianUpdateEvent,
  ConsensusEvent, SystemModeEvent, AgentStateEvent, WSEvent,
  GameState,  // AD-526b
  CrewManifestEntry,  // AD-513
  CrewPresenceMap, PresenceState,    // AD-930
  BehavioralSnapshot,  // AD-569g
  BehavioralMetricsLatestWire, BehavioralMetricsHistoryWire,  // AD-1312 S1b
  SpatialViewMode, SpatialSelection, SpatialGraphData, SpatialLayoutData,  // AD-520
  BillDefinitionView, BillInstanceView,  // AD-618d
  WorkstationDoc,  // AD-1021
  Workspace,  // AD-1023
  ArtifactVersionAddedData, ChatThreadMessageAppendedData,
  CrewSessionDetailProjection, CrewSessionProjectionEventData,
  CrewParentRefreshCommand, CrewSessionSummaryProjection, LiveArtifactRefreshCommand,
  LiveDropGate, LiveDropRecord,
  LiveRailOwner, LiveThreadRefreshCommand, LiveTodoRefreshCommand,
  RoomSummary, SkillRequestView, CapabilityDecisionOutcome, ApprovalQueue, ApprovalPayload, ApprovalRefreshOptions,
  CapabilityApprovalView, CapabilityDecisionIntent, CapabilityDecisionFeedback,
} from './types';
import { useSettingsStore } from './useSettingsStore';
import { applyHearingEvent } from './useHearingStore';
import { applyLessonEvent } from './useLessonsStore';
import {
  NO_RANK_CHANGES, readCommunicationsSettings, sendRankChange,
  type CommunicationsSettings, type RankChange, type RankSetting,
} from './communicationsSettings';
import { EMPTY_WORK_TAB_FORMS, postWorkItem, type WorkItemOutcome, type WorkTabForms } from './workTabForms';
import { jsonPost, readJson } from '../utils/crewScopeFetch';
import { BILL_NOT_SENT, billActivation, type BillActivation } from './billActivation';

// AD-562: Knowledge Browser types
import type {
  KnowledgeBrowserEntry, KnowledgeBrowserDoc, KnowledgeBrowserBacklinks,
  KnowledgeBrowserGraphData, KnowledgeBrowserTimeline, KnowledgeBrowserFilters, KnowledgeSearch, KnowledgeSearchResult,
} from '../components/knowledge/types';
import { DEFAULT_KNOWLEDGE_BROWSER_FILTERS } from '../components/knowledge/types';
import { KNOWLEDGE_SEARCH_SCOPE, knowledgeScope } from '../components/knowledge/knowledgeView';
import { trustFromWire } from '../components/crew/crewTruth';
import { idleResource, loadingResource, requestResource, nextResourcePoll } from '../utils/resourceState';
import type { ResourceState, ResourcePoll } from '../utils/resourceState';
import {
  ReadOrder, readChannels, readDmChannels, readThreads, readUnreadCounts, readingList, settledList, takenList, usableChannels,
} from './wardRoomLists';
import type { ListRead, UnreadCount, WardRoomDmChannel } from './wardRoomLists';
import { noteQueueItem, noteQueueList, readBuildQueue } from './buildQueueRead';
import { BRIDGE_PINNED, onPresentationReset, readPresentation, writePresentation } from '../layout/presentationState';
import {
  approvalKey, applyCapabilityDecision, isActionableCapabilityPayload, reconcileCapabilityRead,
  capabilityDecisionBody, isCapabilityRequestView, parseCapabilityDecision, sameCapabilityRequest,
} from './capabilityApprovals';
export { approvalKey, isCapabilityRequestView } from './capabilityApprovals';

export function isSkillRequestView(value: unknown): value is SkillRequestView {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const row = value as Record<string, unknown>;
  return ['id', 'agent_id', 'skill_id', 'skill_label', 'source', 'justification', 'status', 'decided_by', 'decision_reason']
    .every(key => typeof row[key] === 'string') && Boolean(row.id)
    && typeof row.created_at === 'number' && Number.isFinite(row.created_at)
    && (row.linked_simulation_id === null || typeof row.linked_simulation_id === 'string')
    && ['decided_at', 'pre_metric', 'post_metric'].every(key => row[key] === null
      || (typeof row[key] === 'number' && Number.isFinite(row[key])));
}

export function isApprovalPayload(queue: ApprovalQueue, value: unknown): value is ApprovalPayload {
  if (queue === 'capability') return isActionableCapabilityPayload(value);
  if (!value || typeof value !== 'object' || !('requests' in value) || !Array.isArray(value.requests)) return false;
  return value.requests.every(isSkillRequestView);
}

export type KnowledgeResource = 'browse' | 'graph' | 'timeline' | 'document' | 'backlinks' | 'search';
type KnowledgeBrowse = { documents: KnowledgeBrowserEntry[]; count: number; filters_applied: Record<string, unknown> };
type KnowledgePayload = KnowledgeBrowse | KnowledgeBrowserGraphData | KnowledgeBrowserTimeline | KnowledgeBrowserDoc | KnowledgeBrowserBacklinks | KnowledgeSearch;
type KnowledgeResources = Record<KnowledgeResource, ResourceState<KnowledgePayload>>;

const knowledgeRequests = new Map<KnowledgeResource, AbortController>();

function knowledgeResources(): KnowledgeResources {
  return { browse: idleResource(), graph: idleResource(), timeline: idleResource(), document: idleResource(), backlinks: idleResource(), search: idleResource() };
}

// The reads that do not depend on a committed search: a filter change that leaves `directory` alone cancels only these.
const KNOWLEDGE_READS_WITHOUT_SEARCH: KnowledgeResource[] = ['browse', 'graph', 'timeline', 'document', 'backlinks'];

function cancelKnowledgeRequests(resources: KnowledgeResource[] = [...KNOWLEDGE_READS_WITHOUT_SEARCH, 'search']): void {
  for (const resource of resources) {
    knowledgeRequests.get(resource)?.abort();
    knowledgeRequests.delete(resource);
  }
}

// The reads for the current selection; `search` is listed only when the caller says a query is committed.
function knowledgeReads(selected: boolean, search: boolean): KnowledgeResource[] {
  const resources: KnowledgeResource[] = ['browse', 'graph', 'timeline'];
  if (selected) resources.push('document', 'backlinks');
  if (search) resources.push('search');
  return resources;
}

// The search request's URL and identity: the client-side filters are not part of either, only the query and `directory`.
function knowledgeSearchRead(query: string, directory: string): { url: string; identity: string } {
  return {
    url: `/api/records/search?q=${encodeURIComponent(query)}&scope=${KNOWLEDGE_SEARCH_SCOPE}&directory=${encodeURIComponent(directory)}`,
    identity: JSON.stringify(['search', query, directory]),
  };
}

function knowledgeObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function knowledgeCount(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}

function knowledgeEntry(value: unknown): value is KnowledgeBrowserEntry {
  if (!knowledgeObject(value) || typeof value.path !== 'string' || !value.path || !knowledgeObject(value.frontmatter)) return false;
  const frontmatter = value.frontmatter;
  return ['author', 'department', 'classification', 'created', 'updated', 'topic_slug'].every(key => (
    frontmatter[key] == null || typeof frontmatter[key] === 'string'
  )) && (frontmatter.revision_count == null || knowledgeCount(frontmatter.revision_count))
    && (frontmatter.tags == null || (Array.isArray(frontmatter.tags) && frontmatter.tags.every(tag => typeof tag === 'string')));
}

function knowledgeSearchResult(value: unknown): value is KnowledgeSearchResult {
  if (!knowledgeEntry(value)) return false;
  const result = value as unknown as Record<string, unknown>;
  return isFiniteNumber(result.score)
    && typeof result.snippet === 'string'
    && (result.content_chars == null || knowledgeCount(result.content_chars));
}

function knowledgePayload(resource: KnowledgeResource, value: unknown, path: string | null): value is KnowledgePayload {
  if (!knowledgeObject(value)) return false;
  switch (resource) {
    case 'browse':
      return Array.isArray(value.documents) && value.documents.every(knowledgeEntry)
        && knowledgeCount(value.count) && value.count === value.documents.length && knowledgeObject(value.filters_applied);
    case 'search':
      return typeof value.query === 'string'
        && Array.isArray(value.results)
        && value.results.every(knowledgeSearchResult)
        && knowledgeCount(value.count)
        && value.count === value.results.length;
    case 'document':
      return knowledgeEntry(value) && value.path === path && typeof (value as unknown as Record<string, unknown>).content === 'string';
    case 'backlinks':
      return value.path === path && Array.isArray(value.references) && value.references.every(reference => (
        knowledgeObject(reference) && ['wikilink', 'callsign', 'topic_slug', 'tag'].includes(String(reference.kind))
        && typeof reference.target === 'string' && typeof reference.raw_match === 'string'
      )) && Array.isArray(value.referenced_by) && value.referenced_by.every(source => typeof source === 'string')
        && Array.isArray(value.suggested) && value.suggested.every(suggestion => (
          knowledgeObject(suggestion) && typeof suggestion.path === 'string'
          && typeof suggestion.similarity === 'number' && Number.isFinite(suggestion.similarity)
        ));
    case 'timeline':
      return Array.isArray(value.buckets) && knowledgeCount(value.total) && value.bucket === 'day'
        && value.buckets.every(bucket => knowledgeObject(bucket) && typeof bucket.date === 'string'
          && knowledgeCount(bucket.count) && bucket.count > 0 && knowledgeObject(bucket.by_department)
          && Object.values(bucket.by_department).every(knowledgeCount)
          && Object.values(bucket.by_department).reduce<number>((total, count) => total + (count as number), 0) === bucket.count)
        && value.buckets.reduce((total, bucket) => total + bucket.count, 0) === value.total;
    case 'graph':
      return Array.isArray(value.nodes) && Array.isArray(value.edges)
        && typeof value.generated_at === 'number' && Number.isFinite(value.generated_at)
        && knowledgeCount(value.node_count) && knowledgeCount(value.edge_count)
        && value.node_count === value.nodes.length && value.edge_count === value.edges.length
        && value.nodes.every(node => knowledgeObject(node)
          && ['id', 'label', 'type', 'department', 'classification', 'author'].every(key => typeof node[key] === 'string')
          && knowledgeCount(node.revision_count) && typeof node.is_convergence_hub === 'boolean'
          && (node.quality_overlay === null || (knowledgeObject(node.quality_overlay)
            && ['novel_content_rate', 'repetition_alerts', 'stale_rate'].every(key => (
              node.quality_overlay !== null && knowledgeObject(node.quality_overlay)
              && (node.quality_overlay[key] === null || (typeof node.quality_overlay[key] === 'number' && Number.isFinite(node.quality_overlay[key])))
            )))))
        && value.edges.every(edge => knowledgeObject(edge) && typeof edge.source === 'string'
          && typeof edge.target === 'string' && ['backlink', 'suggested', 'convergence'].includes(String(edge.kind))
          && (edge.similarity === undefined || (typeof edge.similarity === 'number' && Number.isFinite(edge.similarity))));
  }
}

function emptyKnowledgePayload(resource: KnowledgeResource, payload: KnowledgePayload): boolean {
  switch (resource) {
    case 'browse': return (payload as KnowledgeBrowse).documents.length === 0;
    case 'search': return (payload as KnowledgeSearch).results.length === 0;
    case 'graph': return (payload as KnowledgeBrowserGraphData).nodes.length === 0;
    case 'timeline': return (payload as KnowledgeBrowserTimeline).buckets.length === 0;
    case 'document': return (payload as KnowledgeBrowserDoc).content.length === 0;
    case 'backlinks': {
      const backlinks = payload as KnowledgeBrowserBacklinks;
      return backlinks.references.length + backlinks.referenced_by.length + backlinks.suggested.length === 0;
    }
  }
}

function knowledgeData(resource: KnowledgeResource, data: KnowledgePayload | null): Partial<HXIState> {
  switch (resource) {
    case 'browse': return { knowledgeBrowserEntries: (data as KnowledgeBrowse | null)?.documents ?? [] };
    case 'graph': return { knowledgeBrowserGraphData: data as KnowledgeBrowserGraphData | null };
    case 'timeline': return { knowledgeBrowserTimeline: data as KnowledgeBrowserTimeline | null };
    case 'document': return { knowledgeBrowserSelectedDoc: data as KnowledgeBrowserDoc | null };
    case 'backlinks': return { knowledgeBrowserBacklinks: data as KnowledgeBrowserBacklinks | null };
    case 'search': return {};
  }
}

// AD-1312 S1a: the crew manifest and presence reads. A resource says what its read reported; `crewManifest` and
// `presence` stay the projections every reader already uses, written only from a ready or empty result.
interface CrewManifestWireEntry {
  agent_type?: string | null;
  callsign?: string | null;
  department?: string | null;
  post?: string | null;
  rank?: unknown;
  trust_score?: unknown;
  agent_id?: string | null;
}
interface CrewManifestPayload { manifest: CrewManifestWireEntry[] }
interface CrewPresencePayload { presence: Record<string, unknown> }

const CREW_MANIFEST_IDENTITY = 'crew-manifest';
const CREW_PRESENCE_IDENTITY = 'crew-presence';
const BEHAVIORAL_METRICS_IDENTITY = 'behavioral-metrics';
const BEHAVIORAL_METRICS_HISTORY_IDENTITY = 'behavioral-metrics-history';
const PRESENCE_STATES: readonly string[] = ['online', 'working', 'in_meeting', 'offline'];

let crewManifestRequest: AbortController | null = null;
let presenceRequest: AbortController | null = null;
let behavioralMetricsRequest: AbortController | null = null;

const CREW_MANIFEST_TEXT_FIELDS = ['agent_type', 'callsign', 'department', 'post', 'agent_id'] as const;

// The five text fields are a string, null or absent; anything else makes the payload invalid (M2 review finding 2).
function isCrewManifestEntry(entry: unknown): entry is CrewManifestWireEntry {
  return knowledgeObject(entry)
    && CREW_MANIFEST_TEXT_FIELDS.every(field => entry[field] === undefined || entry[field] === null || typeof entry[field] === 'string');
}

function isCrewManifestPayload(value: unknown): value is CrewManifestPayload {
  return knowledgeObject(value) && Array.isArray(value.manifest) && value.manifest.every(isCrewManifestEntry);
}

function isCrewPresencePayload(value: unknown): value is CrewPresencePayload {
  return knowledgeObject(value) && knowledgeObject(value.presence);
}

const BEHAVIORAL_RATE_FIELDS = [
  'frame_diversity_score', 'synthesis_rate', 'cross_dept_trigger_rate', 'anchor_grounded_rate', 'behavioral_quality_score',
] as const;

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

// The members BehavioralMetricsPanel reads. The engine sends every member of a snapshot, `null` only for the convergence rate of a
// snapshot with no verified convergence (behavioral_metrics.py:38-76); a member that is absent or of another type fails the read.
function isBehavioralSnapshot(value: unknown): value is BehavioralSnapshot {
  return knowledgeObject(value)
    && isFiniteNumber(value.timestamp)
    && BEHAVIORAL_RATE_FIELDS.every(field => isFiniteNumber(value[field]))
    && (value.convergence_correctness_rate === null || isFiniteNumber(value.convergence_correctness_rate))
    && isFiniteNumber(value.threads_analyzed) && value.threads_analyzed >= 0
    && knowledgeObject(value.department_representation)
    && Object.values(value.department_representation).every(isFiniteNumber);
}

// The latest route sends 'ok' with a snapshot, or 'not_available' / 'no_data' with a message (system.py:708-714).
function isBehavioralMetricsLatest(value: unknown): value is BehavioralMetricsLatestWire {
  if (!knowledgeObject(value)) return false;
  if (value.status === 'not_available' || value.status === 'no_data') return true;
  return value.status === 'ok' && isBehavioralSnapshot(value);
}

function isBehavioralMetricsHistory(value: unknown): value is BehavioralMetricsHistoryWire {
  return knowledgeObject(value) && Array.isArray(value.snapshots) && value.snapshots.every(isBehavioralSnapshot);
}

// 'not_available' (no engine) and 'no_data' (nothing computed yet) are the two answers that carry no snapshot.
function isBehavioralMetricsEmpty(
  data: BehavioralMetricsLatestWire,
): data is Extract<BehavioralMetricsLatestWire, { status: 'not_available' | 'no_data' }> {
  return data.status === 'not_available' || data.status === 'no_data';
}

function crewManifestEntry(entry: CrewManifestWireEntry): CrewManifestEntry {
  return {
    agentType: entry.agent_type || '',
    callsign: entry.callsign || '',
    department: entry.department || '',
    post: entry.post || '',
    rank: typeof entry.rank === 'string' ? entry.rank : '',
    trustScore: trustFromWire(entry.trust_score),
    agentId: entry.agent_id || '',
  };
}

// A value that is not one of the four wire states is no reading: its agent reads as unknown.
function presenceProjection(presence: Record<string, unknown>): CrewPresenceMap {
  const states: Array<[string, PresenceState]> = [];
  for (const [agentId, state] of Object.entries(presence)) {
    if (typeof state === 'string' && PRESENCE_STATES.includes(state)) states.push([agentId, state as PresenceState]);
  }
  return Object.fromEntries(states);
}

export type KnowledgeBrowserView = 'list' | 'reader' | 'graph' | 'timeline';

export interface GroupCenter {
  center: [number, number, number];
  radius: number;
  displayName: string;
  tintHex: string;
}

// Pool-based layout — Fibonacci sphere distribution
const POOL_HUES: Record<string, [number, number, number]> = {
  system: [0.15, 0.08, 0.04],
  filesystem: [0.04, 0.06, 0.15],
  filesystem_writers: [0.04, 0.12, 0.12],
  directory: [0.04, 0.12, 0.10],
  search: [0.04, 0.12, 0.14],
  shell: [0.15, 0.10, 0.04],
  http: [0.06, 0.04, 0.14],
  introspect: [0.08, 0.08, 0.12],
  red_team: [0.16, 0.04, 0.06],
  web_search: [0.04, 0.08, 0.14],
  page_reader: [0.06, 0.10, 0.12],
  weather: [0.06, 0.12, 0.14],
  news: [0.10, 0.08, 0.10],
  translator: [0.08, 0.06, 0.14],
  summarizer: [0.10, 0.06, 0.10],
  calculator: [0.12, 0.10, 0.06],
  todo_manager: [0.08, 0.10, 0.06],
  note_taker: [0.06, 0.10, 0.08],
  scheduler: [0.10, 0.08, 0.08],
  skills: [0.10, 0.06, 0.12],
};

const GROUP_TINT_HEXES: Record<string, string> = {
  core: '#7090c0',       // cool blue — infrastructure
  utility: '#70a080',    // teal green — user-facing tools
  medical: '#c06060',    // warm red — sickbay
  self_mod: '#a078b0',   // purple — self-modification
  consensus: '#c85068',  // red — tactical
  security: '#c85068',   // red — tactical (matches red_team pool tint)
  engineering: '#b0a050', // amber — engineering/builder
  science: '#50a0b0',    // teal — science/architect
};

function computeLayout(
  agents: Map<string, Agent>,
  poolToGroup?: Record<string, string>,
  poolGroups?: Record<string, PoolGroupInfo>,
): { agents: Map<string, Agent>; groupCenters: Map<string, GroupCenter> } {
  const updated = new Map(agents);
  const groupCenters = new Map<string, GroupCenter>();

  // 1. Heartbeat agents at center
  const heartbeatIds: string[] = [];
  agents.forEach((a, id) => {
    if (a.pool === 'system') heartbeatIds.push(id);
  });
  heartbeatIds.forEach((id, i) => {
    const agent = updated.get(id);
    if (!agent) return;
    const offset = (i - (heartbeatIds.length - 1) / 2) * 0.25;
    updated.set(id, { ...agent, position: [offset * 0.5, 0, offset * 0.3] });
  });

  // If no pool group data, fall back to flat Fibonacci sphere layout
  if (!poolToGroup || Object.keys(poolToGroup).length === 0) {
    const core: string[] = [];
    const utility: string[] = [];
    const domain: string[] = [];

    agents.forEach((a, id) => {
      if (a.pool === 'system') return;
      if (a.tier === 'core') core.push(id);
      else if (a.tier === 'utility') utility.push(id);
      else domain.push(id);
    });

    const goldenAngle = Math.PI * (3 - Math.sqrt(5));
    function fibonacciSphere(ids: string[], radius: number) {
      const n = ids.length;
      if (n === 0) return;
      ids.forEach((id, i) => {
        const agent = updated.get(id);
        if (!agent) return;
        const y = 1 - (i / (n - 1 || 1)) * 2;
        const radiusAtY = Math.sqrt(1 - y * y);
        const theta = goldenAngle * i;
        const x = Math.cos(theta) * radiusAtY * radius;
        const z = Math.sin(theta) * radiusAtY * radius;
        const yPos = y * radius * 0.6;
        updated.set(id, { ...agent, position: [x, yPos, z] });
      });
    }
    fibonacciSphere(core, 3.5);
    fibonacciSphere(utility, 5.5);
    fibonacciSphere(domain, 7.5);

    return { agents: updated, groupCenters };
  }

  // 2. Bucket non-heartbeat agents by group
  const groups: Record<string, string[]> = {};
  const ungrouped: string[] = [];

  agents.forEach((a, id) => {
    if (a.pool === 'system') return;
    const groupName = poolToGroup[a.pool];
    if (groupName) {
      (groups[groupName] ??= []).push(id);
    } else {
      ungrouped.push(id);
    }
  });

  // 3. Compute group center positions on a spacing sphere
  const groupNames = Object.keys(groups).sort();
  if (ungrouped.length > 0) groupNames.push('_ungrouped');

  const groupCenterRadius = 6.0;
  const goldenAngle = Math.PI * (3 - Math.sqrt(5));
  const totalGroups = groupNames.length;

  groupNames.forEach((gName, gi) => {
    const ids = gName === '_ungrouped' ? ungrouped : groups[gName];
    if (!ids || ids.length === 0) return;

    // Fibonacci point for this group's center
    const y = 1 - (gi / (totalGroups - 1 || 1)) * 2;
    const radiusAtY = Math.sqrt(1 - y * y);
    const theta = goldenAngle * gi;
    const cx = Math.cos(theta) * radiusAtY * groupCenterRadius;
    const cz = Math.sin(theta) * radiusAtY * groupCenterRadius;
    const cy = y * groupCenterRadius * 0.5;  // compress Y

    // Mini Fibonacci sphere for agents within this group
    const clusterRadius = 0.8 + Math.sqrt(ids.length) * 0.4;

    ids.forEach((id, ai) => {
      const agent = updated.get(id);
      if (!agent) return;
      const n = ids.length;
      const ay = 1 - (ai / (n - 1 || 1)) * 2;
      const ar = Math.sqrt(1 - ay * ay);
      const at = goldenAngle * ai;
      const ax = Math.cos(at) * ar * clusterRadius + cx;
      const az = Math.sin(at) * ar * clusterRadius + cz;
      const ayPos = ay * clusterRadius * 0.6 + cy;
      updated.set(id, { ...agent, position: [ax, ayPos, az] });
    });

    // Store group center for shell rendering
    const displayName = poolGroups?.[gName]?.display_name || gName;
    const tintHex = GROUP_TINT_HEXES[gName] || '#8888a0';
    groupCenters.set(gName, {
      center: [cx, cy, cz],
      radius: clusterRadius,
      displayName,
      tintHex,
    });
  });

  return { agents: updated, groupCenters };
}

/**
 * AD-791a chat-thread view.
 *
 * Thin shape mirroring the server's ``ChatThread.to_dict()`` payload.
 * The AD-791a wiring uses ``id``, ``title``, ``participants``, and
 * ``last_active_at`` for the round-trip and (future) sidebar list;
 * other fields ride through as opaque properties so AD-792 / AD-793
 * can consume them without another store migration.
 */
export interface AD791aChatThreadView {
  id: string;
  title: string;
  participants: string[];
  created_at: number;
  last_active_at: number;
  project_id?: string | null;
  task_id?: string | null;
  pinned?: boolean;
  archived?: boolean;
  personality_override?: string | null;
  workspace_root?: string | null;
  preprompt?: string | null;
  model?: string | null;
  metadata?: Record<string, unknown>;
}

/**
 * AD-793 (Wave 196) project view.
 *
 * Mirrors the server's ``Project.to_dict()`` payload. Sidebar consumes
 * this to render the expandable Projects section under Pinned.
 */
export interface ProjectView {
  id: string;
  name: string;
  description: string;
  pinned_attachment_ids: string[];
  archived: boolean;
  created_at: number;
  last_active_at: number;
}

/**
 * AD-797 (Wave 197) artifact view.
 *
 * Mirrors the server's ``Artifact.to_dict()`` payload plus the
 * ``_pinned_from_project`` flag added by the list endpoint when the
 * artifact is surfaced through a project pin rather than being native
 * to the thread.
 */
export interface ArtifactView {
  id: string;
  thread_id: string;
  name: string;
  version: number;
  content_hash: string;
  mime: string;
  size_bytes: number;
  created_by: string;
  created_at: number;
  supersedes: string | null;
  _pinned_from_project: boolean;
}

/**
 * AD-1201: a normalized pending-approval summary spanning both approval queues
 * (capability requests, AD-857; skill requests, AD-908).
 *
 * The Bridge APPROVALS section and the BRIDGE badge need only "who asked, what
 * kind, how long ago" — this is that projection, not a mirror of either GET
 * serializer. One store action fills it from both endpoints in a single `set`,
 * so the two consumers can never disagree about the count mid-cycle. The full
 * request detail (rationale, reason field, approve/deny) stays in
 * CapabilityRequestPanel / SkillRequestPanel, which the approvals centre hosts.
 */
export interface PendingApproval {
  id: string;
  /** Which queue the request came from — selects the decide endpoint. */
  queue: 'capability' | 'skill';
  agent_id: string;
  /** Capability `kind`, or the skill request's `source` (self/counselor/chief). */
  kind: string;
  /** Capability `target`, or the skill label. */
  target: string;
  created_at: number;
  awaiting_fulfilment?: boolean;
}

/** What a decided approval reports back to its host (BF-723). */
export type DecidedApproval =
  | { queue: 'skill'; id: string }
  | { queue: 'capability'; id: string; outcome: CapabilityDecisionOutcome };

function approvalRows(queue: ApprovalQueue, resource: ResourceState<ApprovalPayload>): PendingApproval[] {
  return resource.data?.requests.map(row => ({
    id: row.id, queue, agent_id: row.agent_id, created_at: row.created_at,
    kind: 'skill_id' in row ? row.source : row.kind,
    target: 'skill_id' in row ? row.skill_label || row.skill_id : row.target,
    ...('can_retry_fulfilment' in row ? { awaiting_fulfilment: row.can_retry_fulfilment } : {}),
  })) ?? [];
}

export interface ComposerDraft {
  /** BF-1143 (#2034): the title of a new Ward Room thread. Only that form uses it. */
  title?: string;
  text: string;
  attachments: import('./types').ChatAttachment[];
  pendingUploads: number;
  error: string | null;
}

export interface NotificationNavigation {
  requestId: symbol;
  generation: string | null;
  destination: {
    hostId: string;
    threadId: string;
    parentId: string;
    updated: boolean;
  } | null;
}

export interface HXIState {
  // Data
  agents: Map<string, Agent>;
  connections: Connection[];
  pools: PoolInfo[];
  groupCenters: Map<string, GroupCenter>;
  poolToGroup: Record<string, string>;
  poolGroups: Record<string, PoolGroupInfo>;
  systemMode: SystemMode;
  activeDag: DagNode[] | null;
  chatHistory: ChatMessage[];
  tcN: number;
  routingEntropy: number;

  // Animation events (consumed by canvas)
  pendingConsensusFlash: ConsensusEvent | null;
  pendingSelfModBloom: string | null;  // agent_id (or agent_type fallback) of newly spawned agent
  selfModProgress: { step: string; current: number; total: number; label: string } | null;
  buildProgress: { step: string; current: number; total: number; label: string } | null;
  designProgress: { step: string; current: number; total: number; label: string } | null;
  transporterProgress: {
    phase: string;
    chunks: Array<{ chunk_id: string; description: string; target_file: string; status: string }>;
    waves_completed: number;
    total_chunks: number;
    successful: number;
    failed: number;
  } | null;
  buildQueue: BuildQueueItem[] | null;
  missionControlTasks: MissionControlTask[] | null;
  bridgeOpen: boolean;
  bridgePinned: boolean;
  setBridgePinned: (pinned: boolean) => void;
  mainViewer: 'canvas' | 'kanban' | 'system' | 'work' | 'bills';
  agentTasks: AgentTaskView[] | null;
  workItems: WorkItemView[] | null;
  // Issue #1375: keyed `item:<id>`, `scope:parent:<id>` or `items`; absent means the last read was fresh.
  workItemReadStates: ReadonlyMap<string, WorkItemReadState>;
  workBookings: BookingView[] | null;
  bookableResources: BookableResourceView[] | null;
  workTypeDefinitions: WorkTypeDefinitionView[] | null;
  workTemplates: WorkItemTemplateView[] | null;
  expandedGlassTask: string | null;
  notifications: NotificationView[] | null;
  // Bill System (AD-618d)
  billDefinitions: BillDefinitionView[];
  billInstances: BillInstanceView[];
  billSelectedInstanceId: string | null;
  pendingRoutingPulse: { source: string; target: string } | null;
  pendingFeedbackPulse: 'good' | 'bad' | null;

  // Connection status
  connected: boolean;

  // UI state (Fix 10, 11)
  hoveredAgent: Agent | null;
  tooltipPos: { x: number; y: number };
  pinnedAgent: Agent | null;

  // AD-722b-4a: fleet-level avatar telemetry, keyed by agent_id.
  // Populated by the WS at /api/agent/avatar-telemetry/stream via
  // useFleetAvatarTelemetry. Per-agent SelfImageTab WS remains the
  // canonical source for the profile view; this map is for canvas-wide
  // consumers (AgentNodes / Connections) that need every agent's frame.
  avatarTelemetry: Map<string, Record<string, unknown>>;
  // Agent Profile Panel (AD-406)
  activeProfileAgent: string | null;
  // AD-937: transient group-chat addressing override. When a group is opened
  // in an agent's profile, the group id lives HERE (not in the single-slot
  // ``threadIdByAgent``), so a group never hijacks the agent's reserved 1:1
  // binding. ``openAgentProfile`` (a roster/1:1 open) clears it back to null,
  // re-resolving the profile to the agent's 1:1 default.
  activeProfileThreadId: string | null;
  notificationNavigation: NotificationNavigation | null;
  setNotificationNavigation: (request: NotificationNavigation | null) => void;
  profilePanelPos: { x: number; y: number };
  // AD-940: the floating CHATS panel's drag position (GamePanel / profilePanelPos
  // pattern). Init matches its prior fixed on-screen origin so nothing jumps.
  chatsPanelPos: { x: number; y: number };
  agentConversations: Map<string, AgentConversation>;
  // AD-791a: chat-thread provenance round-trip. ``threadIdByAgent`` maps
  // an agent's ID to the chat-thread the next /api/agent/{id}/chat
  // request should reference (defaulting to the agent's implicit
  // default 1:1 thread on the server). ``chatThreads`` is a thin view
  // hydrated from /api/threads; the AD-792 sidebar consumes it. No
  // existing selectors depend on these, so adding them is additive.
  threadIdByAgent: Map<string, string>;
  chatThreads: Map<string, AD791aChatThreadView>;
  crewSessionsByParent: ReadonlyMap<string, CrewSessionDetailProjection>;
  crewSessionSummariesByThread: ReadonlyMap<string, CrewSessionSummaryProjection>;
  roomSummariesByThread: ReadonlyMap<string, RoomSummary>;
  liveGeneration: string | null;
  liveSequence: number;
  toolProgress: ToolProgressState;
  liveRepairEpoch: number;
  liveThreadRefresh: LiveThreadRefreshCommand | null;
  liveArtifactRefresh: LiveArtifactRefreshCommand | null;
  liveTodoRefresh: LiveTodoRefreshCommand | null;
  crewParentRefresh: CrewParentRefreshCommand | null;
  liveCrewOwnerParentId: string | null;
  liveRailOwner: LiveRailOwner | null;
  // BF-720: every place a live frame stops travelling. ``liveDropCount`` is a
  // monotonic total; ``liveDrops`` keeps the most recent ``LIVE_DROP_LOG_LIMIT``
  // records so a test -- or a human staring at a transcript that will not
  // update -- can name the gate instead of inferring it from an absence.
  liveDropCount: number;
  liveDrops: readonly LiveDropRecord[];
  // AD-938: thread-keyed display transcript. When a thread is active the
  // profile chat tab renders these (the thread's real messages) instead of the
  // per-agent ``agentConversations`` buffer; loaded on open + reconciled on
  // send. Additive — no existing selector depends on it.
  threadMessages: Map<string, AgentProfileMessage[]>;
  activeThreadId: string | null;
  // AD-793 (Wave 196): projects slice. ThreadSidebar hydrates this on
  // mount and consumes it for the Projects section. Mirrors the
  // chatThreads pattern (Map + hydrate + per-entry update).
  projects: Map<string, ProjectView>;
  // AD-797 (Wave 197): artifacts slice. ArtifactDrawer hydrates
  // ``artifactsByThread`` for the active thread; ArtifactCard
  // resolves stub lines via lookup. ``selectedArtifactId`` drives
  // the active viewer panel. ``artifactDrawerCollapsed`` is
  // persisted in localStorage under ``probos.artifactDrawer.collapsed``.
  artifactsByThread: Map<string, ArtifactView[]>;
  selectedArtifactId: string | null;
  artifactDrawerCollapsed: boolean;
  // Ward Room (AD-407)
  wardRoomChannels: WardRoomChannel[];
  wardRoomChannelsRead: ListRead<WardRoomChannel>; // BF-1177 (#2034): how the read of the channels stands
  // Ward Room HXI (AD-407c)
  wardRoomOpen: boolean;
  shipsLockerOpen: boolean;  // AD-1001b: global capabilities catalog overlay
  mcpServersOpen: boolean;  // AD-1018: MCP servers management overlay
  approvalsCenterOpen: boolean;  // AD-1201: dedicated approvals centre overlay
  mcpAppsOpen: boolean;  // AD-1024: MCP-app gallery overlay
  workstationOpen: boolean;  // AD-1021: code/text workstation overlay
  browserWorkstationOpen: boolean;  // AD-1052: browser/web-app workstation overlay
  workstationDoc: WorkstationDoc | null;  // AD-1021: active workstation document
  workspaceOpen: boolean;  // AD-1023
  activeWorkspace: Workspace | null;  // AD-1023
  wardRoomActiveChannel: string | null;
  wardRoomThreads: WardRoomThread[];
  // BF-1151 (#2034): how the read of the active channel's list stands. A failed read leaves the rows and marks them old. A
  // denied one leaves them without the mark, also when a later read fails, until a good list is held again (F167).
  wardRoomThreadsRead: ListRead<WardRoomThread>;
  wardRoomActiveThread: string | null;
  wardRoomThreadDetail: { thread: WardRoomThread; posts: WardRoomPost[] } | null;
  // BF-1142 (#2034): the newest read of the open thread failed. The thread view uses it while it has no thread to show.
  wardRoomThreadReadFailed: boolean;
  wardRoomUnread: Record<string, number>;
  wardRoomUnreadRead: ListRead<UnreadCount>; // BF-1177 (#2034): the same for the unread counts
  wardRoomView: 'channels' | 'dms' | 'dm-detail';
  // AD-837: Ward Room window display mode + floating geometry (frontend-only).
  wardRoomDisplayMode: WardRoomDisplayMode;
  wardRoomWindowRect: WardRoomWindowRect;
  // AD-574b: target_agent_id added to per-channel entry; null when participant
  // cannot be resolved by backend (deleted/renamed agent → UI falls back to
  // existing async post-only path).
  wardRoomDmChannels: WardRoomDmChannel[];
  wardRoomDmRead: ListRead<WardRoomDmChannel>; // BF-1151 (#2034): the same for the DM channels
  // AD-574b: in-flight indicator for synchronous DM chat. null when idle.
  wardRoomDmPending: import('./types').WardRoomDmPending | null;
  _wardRoomThreadCache: Map<string, { threads: any[]; fetchedAt: number }>;
  // AD-896: Crew Personnel Console (Ship's Office) — a separate experience,
  // not another profile tab. Window display mode + floating geometry mirror
  // the AD-837 Ward Room pattern but persist under their own localStorage keys.
  personnelConsoleOpen: boolean;
  // AD-1312 S1a: the crew member the next opening of Personnel selects; the console consumes it once.
  personnelConsoleAgentId: string | null;
  personnelDisplayMode: WardRoomDisplayMode;
  personnelWindowRect: WardRoomWindowRect;
  // Crew Manifest (AD-513)
  crewManifestOpen: boolean;
  crewManifest: CrewManifestEntry[] | null;
  // AD-930: crew presence layer — ambient {agent_id: state} map, polled
  // (not a panel) while the roster is open.
  presence: CrewPresenceMap;
  // AD-1312 S1a: what each read reported; `crewManifest` and `presence` are projections of its ready or empty result.
  crewManifestResource: ResourceState<CrewManifestPayload>;
  presenceResource: ResourceState<CrewPresencePayload>;
  // AD-919/AD-931: unified Chats panel (focused panel, NotebooksPanel precedent).
  chatsOpen: boolean;
  // AD-569g: Behavioral Metrics Dashboard
  behavioralMetricsOpen: boolean;
  behavioralMetricsLoading: boolean;
  behavioralMetricsLatest: BehavioralSnapshot | null;
  behavioralMetricsHistory: BehavioralSnapshot[];
  // AD-1312 S1b: what each metrics read reported; `behavioralMetricsLatest` and `behavioralMetricsHistory` are projections of its ready or empty result.
  behavioralMetricsResource: ResourceState<BehavioralMetricsLatestWire>;
  behavioralMetricsHistoryResource: ResourceState<BehavioralMetricsHistoryWire>;
  // AD-520: Spatial Knowledge Explorer
  spatialExplorerOpen: boolean;
  spatialViewMode: SpatialViewMode;
  spatialSelectedNode: SpatialSelection | null;
  spatialGraphData: SpatialGraphData | null;
  spatialLayoutData: SpatialLayoutData | null;
  // AD-562: Ship's Records Knowledge Browser
  knowledgeBrowserOpen: boolean;
  knowledgeBrowserView: KnowledgeBrowserView;
  knowledgeBrowserSelectedPath: string | null;
  knowledgeBrowserFilters: KnowledgeBrowserFilters;
  knowledgeBrowserEntries: KnowledgeBrowserEntry[];
  knowledgeBrowserSelectedDoc: KnowledgeBrowserDoc | null;
  knowledgeBrowserBacklinks: KnowledgeBrowserBacklinks | null;
  knowledgeBrowserGraphData: KnowledgeBrowserGraphData | null;
  knowledgeBrowserTimeline: KnowledgeBrowserTimeline | null;
  knowledgeBrowserLoading: boolean;
  knowledgeBrowserResources: KnowledgeResources;
  knowledgeBrowserQuery: string;
  knowledgeBrowserSearchQuery: string | null;
  // Assignments (AD-408)
  assignments: Assignment[];
  // Scheduled Tasks (Phase 25a)
  scheduledTasks: ScheduledTaskView[];
  showIntro: boolean;
  showLegend: boolean;

  // Conversation state
  showHistory: boolean;
  pinnedResponse: boolean;
  responseText: string;
  responseVisible: boolean;
  processing: boolean;
  pendingRequests: number;
  pendingChar: string;

  // AD-795: per-agent chat input drafts. The Compact-mode starter chips
  // (and any future "insert text" affordance) write here; ProfileChatTab
  // consumes the value, hydrates its local input state, and clears it.
  chatDrafts: Record<string, string>;
  composerDrafts: ReadonlyMap<string, ComposerDraft>;
  updateComposerDraft: (owner: string, update: (draft: ComposerDraft) => ComposerDraft) => void;
  // BF-1120: the Work tab's create forms, by agent id. An update that returns null drops the agent's entry.
  workTabForms: ReadonlyMap<string, WorkTabForms>;
  updateWorkTabForms: (agentId: string, update: (forms: WorkTabForms) => WorkTabForms | null) => void;

  // Audio state
  soundEnabled: boolean;
  voiceEnabled: boolean;
  // AD-949: call-scoped audio gate for group/meeting voice, decoupled from the
  // Ship's-Computer ``voiceEnabled``. Default ON so a live call is audible; the
  // in-call mute control (GroupChatHeader) flips it. Session-scoped (no
  // localStorage in v1 — persistence is AD-949a).
  callAudioEnabled: boolean;
  // AD-984a: meeting-mode chat visibility. When false AND a meeting is active,
  // the transcript message-list is hidden so the avatars + voice are the whole
  // surface ("one conversation, viewed by voice"). Default true = byte-identical
  // to today. Session-scoped (mirrors callAudioEnabled — no localStorage; a
  // persisted preference is a forward marker). Only applies while meetingActive.
  meetingChatVisible: boolean;
  // AD-952: human response dynamics — the agent currently "typing" a group
  // reply (progressive reveal). null = nobody typing. Session-scoped; drives
  // the TypingIndicator bubble in the active thread transcript.
  // AD-962: optional ``verb`` distinguishes the AD-952 per-agent compose beat
  // ("typing", default) from the pre-reply generation phase ("thinking", shown
  // for the whole-crew dead-air window before any reply exists).
  typingAgent: { threadId: string | null; agentId: string; callsign: string; verb?: 'typing' | 'thinking' | 'speaking' } | null;
  // AD-705: always-on wake-word voice loop opt-in. Default OFF — the
  // Captain explicitly opts in. Persisted in localStorage.
  wakeWordEnabled: boolean;

  // Atmosphere preferences (AD-391)
  scanLinesEnabled: boolean;
  chromaticAberrationEnabled: boolean;
  dataRainEnabled: boolean;
  atmosphereIntensity: number;

  // Actions
  handleEvent: (event: WSEvent) => void;
  // BF-720: record a live frame that stopped travelling. Called from the store's
  // own gates and from the chat surfaces downstream of them.
  recordLiveDrop: (
    gate: LiveDropGate,
    eventType: string,
    threadId?: string | null,
    detail?: string | null,
  ) => void;
  addChatMessage: (role: 'user' | 'agent' | 'system', text: string, meta?: { selfModProposal?: SelfModProposal; buildProposal?: BuildProposal; buildFailureReport?: BuildFailureReport; buildReview?: BuildReviewNotes; architectProposal?: ArchitectProposalView; agent_id?: string; callsign?: string }) => void;
  clearAnimationEvent: (key: 'pendingConsensusFlash' | 'pendingSelfModBloom' | 'pendingRoutingPulse' | 'pendingFeedbackPulse') => void;
  setConnected: (v: boolean) => void;
  setHoveredAgent: (agent: Agent | null, pos?: { x: number; y: number }) => void;
  setPinnedAgent: (agent: Agent | null) => void;
  // AD-722b-4a: fleet telemetry frame ingestion.
  setAvatarTelemetryFrame: (
    agent_id: string,
    type: 'snapshot' | 'diff' | 'ping' | 'error',
    payload: Record<string, unknown>,
  ) => void;
  // Agent Profile Panel actions (AD-406)
  openAgentProfile: (agentId: string) => void;
  // AD-937: open a group chat in the host's profile via the
  // ``activeProfileThreadId`` override (does NOT touch ``threadIdByAgent``).
  openGroupChatThread: (hostId: string, threadId: string) => void;
  closeAgentProfile: () => void;
  minimizeAgentProfile: () => void;
  // AD-936: optional 4th param carries per-message author identity for group
  // replies (avatar + name label). Existing call sites pass three args.
  addAgentMessage: (
    agentId: string,
    role: 'user' | 'agent' | 'system',
    text: string,
    opts?: { authorId?: string; callsign?: string; message?: AgentProfileMessage },
  ) => void;
  markAgentRead: (agentId: string) => void;
  setProfilePanelPos: (pos: { x: number; y: number }) => void;
  setChatsPanelPos: (pos: { x: number; y: number }) => void;
  // AD-791a: chat-thread state setters. ProfileChatTab + CompactApp round-trip
  // the response.thread_id field here; AD-792 sidebar consumes the hydrated map.
  setThreadForAgent: (agentId: string, threadId: string) => void;
  setChatThread: (thread: AD791aChatThreadView) => void;
  // Issue #1375: the fence stamp a crew or room read captures just before it sends its request.
  beginLiveRead: () => number;
  // Issue #1375: with `issuedAt`, a read older than the parent's last live write is refused; returns whether it applied.
  hydrateCrewSession: (
    parentId: string,
    projection: CrewSessionDetailProjection,
    issuedAt?: number,
  ) => boolean;
  hydrateCrewSessionSummaries: (
    summaries: Readonly<Record<string, CrewSessionSummaryProjection>>,
  ) => void;
  // Issue #1375: with `issuedAt`, a room the stream wrote after the read was issued keeps its live summary.
  hydrateRoomSummaries: (
    summaries: Readonly<Record<string, RoomSummary>>,
    issuedAt?: number,
  ) => void;
  claimLiveCrewOwner: (parentId: string) => symbol;
  releaseLiveCrewOwner: (parentId: string, claim: symbol) => void;
  claimLiveRailOwner: (owner: LiveRailOwner) => symbol;
  releaseLiveRailOwner: (owner: LiveRailOwner, claim: symbol) => void;
  // AD-938: thread-keyed display transcript actions (mirror the chatThreads Map
  // pattern). ``setThreadMessages`` replaces a thread's list (load-on-open);
  // ``appendThreadMessage`` adds one message (send-reconcile), capped to 200.
  setThreadMessages: (threadId: string, msgs: AgentProfileMessage[], baseline?: readonly AgentProfileMessage[]) => void;
  appendThreadMessage: (threadId: string, msg: AgentProfileMessage) => void;
  reconcileThreadMessage: (threadId: string, msg: AgentProfileMessage) => boolean;
  setActiveThread: (threadId: string | null) => void;
  hydrateChatThreads: (threads: AD791aChatThreadView[]) => void;
  // AD-793 (Wave 196): project state actions.
  hydrateProjects: (projects: ProjectView[]) => void;
  setProject: (project: ProjectView) => void;
  removeProject: (projectId: string) => void;
  // AD-797 (Wave 197): artifact state actions.
  hydrateArtifacts: (threadId: string, list: ArtifactView[]) => void;
  selectArtifact: (artifactId: string | null) => void;
  setArtifactDrawerCollapsed: (collapsed: boolean) => void;
  // Crew Manifest actions (AD-513)
  openCrewManifest: () => void;
  closeCrewManifest: () => void;
  // AD-930: presence is ambient data (no open/close) — fetch the latest map.
  fetchPresence: () => Promise<void>;
  // AD-523b
  openNotebooks: () => Promise<void>;
  closeNotebooks: () => void;
  selectNotebookAuthor: (callsign: string) => Promise<void>;
  selectNotebookEntry: (path: string) => Promise<void>;
  setNotebookSearchQuery: (q: string) => void;
  runNotebookSearch: () => Promise<void>;
  clearNotebookSearch: () => void;
  // AD-919/AD-931: Chats panel open/close (synchronous; the panel fetches on mount).
  openChats: () => void;
  closeChats: () => void;
  // AD-1021: code/text workstation overlay open (with a document) / close.
  openWorkstation: (doc: WorkstationDoc) => void;
  closeWorkstation: () => void;
  openWorkspace: (ws: Workspace) => void;  // AD-1023
  closeWorkspace: () => void;  // AD-1023
  // AD-569g
  openBehavioralMetrics: () => Promise<void>;
  closeBehavioralMetrics: () => void;
  refreshBehavioralMetrics: () => Promise<void>;
  // AD-520: Spatial Knowledge Explorer
  openSpatialExplorer: () => void;
  closeSpatialExplorer: () => void;
  setSpatialViewMode: (mode: SpatialViewMode) => void;
  setSpatialSelectedNode: (sel: SpatialSelection | null) => void;
  setSpatialGraphData: (data: SpatialGraphData | null) => void;
  setSpatialLayoutData: (data: SpatialLayoutData | null) => void;
  // AD-562: Ship's Records Knowledge Browser
  openKnowledgeBrowser: () => Promise<void>;
  closeKnowledgeBrowser: () => void;
  setKnowledgeBrowserView: (view: KnowledgeBrowserView) => void;
  setKnowledgeBrowserFilters: (partial: Partial<KnowledgeBrowserFilters>) => void;
  selectKnowledgeBrowserEntry: (path: string) => Promise<void>;
  refreshKnowledgeBrowser: () => Promise<void>;
  retryKnowledgeResource: (resource: KnowledgeResource) => Promise<void>;
  setKnowledgeBrowserQuery: (q: string) => void;
  runKnowledgeSearch: () => Promise<void>;
  clearKnowledgeSearch: () => void;
  // Ward Room HXI actions (AD-407c)
  openWardRoom: (channelId?: string) => void | Promise<void>;
  rereadWardRoomChannels: () => void | Promise<void>;
  closeWardRoom: () => void;
  selectWardRoomChannel: (channelId: string) => void;
  // BF-1142 (#2034 F278): opens a thread, for a click of the Captain's. Everything else reads the open one again.
  selectWardRoomThread: (threadId: string) => void;
  rereadWardRoomThread: (threadId: string) => Promise<void>;
  closeWardRoomThread: () => void;
  refreshWardRoomThreads: () => void | Promise<void>;
  refreshWardRoomUnread: () => void | Promise<void>;
  setWardRoomView: (view: 'channels' | 'dms' | 'dm-detail') => void;
  setWardRoomDmPending: (pending: import('./types').WardRoomDmPending | null) => void;
  // AD-837: Ward Room window display-mode controls (frontend-only).
  setWardRoomDisplayMode: (mode: WardRoomDisplayMode) => void;
  setWardRoomWindowRect: (rect: WardRoomWindowRect) => void;
  // AD-896: Crew Personnel Console controls (frontend-only).
  openPersonnelConsole: (agentId?: string) => void;
  clearPersonnelPreselect: () => void;
  closePersonnelConsole: () => void;
  setPersonnelDisplayMode: (mode: WardRoomDisplayMode) => void;
  setPersonnelWindowRect: (rect: WardRoomWindowRect) => void;
  selectDmChannel: (channelId: string) => void;
  refreshWardRoomDmChannels: () => void | Promise<void>;
  // AD-1201: pending approvals across both queues (capability + skill). Filled
  // by the shared approval polling owner; read by the Bridge APPROVALS section
  // and the BRIDGE badge in IntentSurface.
  pendingApprovals: PendingApproval[];
  refreshPendingApprovals: (options?: ApprovalRefreshOptions) => Promise<void>;
  cancelPendingApprovals: (queues?: readonly ApprovalQueue[]) => void;
  approvalResources: Record<ApprovalQueue, ResourceState<ApprovalPayload>>;
  approvalPoll: Record<ApprovalQueue, ResourcePoll>;
  approvalControllers: Record<ApprovalQueue, AbortController | null>;
  approvalIssuedSeq: Record<ApprovalQueue, number>;
  /* BF-723: requests the Captain has decided, keyed by `approvalKey`. A refresh
   * result is reconciled against this set, so a server that has not yet caught
   * up cannot resurrect a decided row — nor can an in-flight GET issued before
   * the decision. Entries are released as soon as the server stops reporting
   * the id, so the set tracks outstanding disagreements, not session history. */
  decidedApprovals: Set<string>;
  /** BF-723: ordinal issued to the most recent approvals refresh. */
  approvalRequestSeq: number;
  /** BF-723: ordinal of the newest response applied, per queue. */
  approvalAppliedSeq: Record<PendingApproval['queue'], number>;
  /** BF-723: record a decision so every later refresh reconciles against it. */
  recordApprovalDecision: (queue: PendingApproval['queue'], id: string) => void;
  recordCapabilityDecision: (outcome: CapabilityDecisionOutcome, standingRequested?: boolean) => void;
  decideCapabilityRequest: (expected: CapabilityApprovalView, intent: CapabilityDecisionIntent) => Promise<CapabilityDecisionOutcome>;
  capabilityDecisionFeedback: Map<string, CapabilityDecisionFeedback>;
  capabilityDecisionRevision: number;
  capabilityApprovalEpoch: number;
  capabilityDecidingIds: Set<string>;
  // Communications settings (AD-485)
  communicationsSettings: CommunicationsSettings;
  // BF-1123: why the last read of these settings failed, and each setting's running change and last failure.
  communicationsReadNote: string | null;
  communicationsRankChanges: Record<RankSetting, RankChange>;
  refreshCommunicationsSettings: () => Promise<void>;
  updateCommunicationsSettings: (setting: RankSetting, rank: string) => Promise<void>;
  setShowIntro: (v: boolean) => void;
  setShowLegend: (v: boolean) => void;
  setShowHistory: (v: boolean) => void;
  setPinnedResponse: (v: boolean) => void;
  setResponseText: (text: string) => void;
  setResponseVisible: (v: boolean) => void;
  setProcessing: (v: boolean) => void;
  incPendingRequests: () => void;
  decPendingRequests: () => void;
  triggerInput: (char: string) => void;
  consumePendingChar: () => string;
  // AD-795: chat-draft injection (Compact-mode starter chips).
  setChatDraft: (agentId: string, text: string) => void;
  consumeChatDraft: (agentId: string) => string;
  setSoundEnabled: (v: boolean) => void;
  setVoiceEnabled: (v: boolean) => void;
  // AD-949: call-scoped meeting/group audio mute.
  setCallAudioEnabled: (v: boolean) => void;
  // AD-984a: show/hide the meeting transcript message-list.
  setMeetingChatVisible: (v: boolean) => void;
  // AD-952: set/clear the agent currently "typing" a group reply.
  setTypingAgent: (t: { threadId: string | null; agentId: string; callsign: string; verb?: 'typing' | 'thinking' | 'speaking' } | null) => void;
  // AD-705: opt-in toggle for the always-on wake-word voice loop.
  setWakeWordEnabled: (v: boolean) => void;
  setScanLinesEnabled: (v: boolean) => void;
  setChromaticAberrationEnabled: (v: boolean) => void;
  setDataRainEnabled: (v: boolean) => void;
  setAtmosphereIntensity: (v: number) => void;
  // Scheduled Tasks (Phase 25a)
  refreshScheduledTasks: () => Promise<void>;
  // Workforce actions (AD-497)
  // Issue #1375: the work-item reconciler's write surface.
  applyWorkItemRecords: (records: readonly WorkItemView[]) => void;
  removeWorkItems: (ids: readonly string[]) => void;
  setWorkItemReadState: (key: string, state: WorkItemReadState | null) => void;
  moveWorkItem: (itemId: string, newStatus: string) => Promise<WorkItemOutcome>;
  createWorkItem: (item: { title: string; priority?: number; work_type?: string; assigned_to?: string; description?: string; metadata?: Record<string, unknown>; value_band?: string; stakes?: string }) => Promise<WorkItemOutcome>;
  // AD-1321: Captain confirmation of a declared value/stakes; resolves with the API error text on refusal
  confirmWorkItemValueContext: (itemId: string) => Promise<{ ok: boolean; error?: string }>;
  // AD-498: Template actions
  fetchWorkTypes: () => Promise<void>;
  fetchWorkTemplates: () => Promise<void>;
  createFromTemplate: (templateId: string, variables?: Record<string, string>, overrides?: Record<string, any>) => Promise<WorkItemOutcome>;
  // AD-526b: Recreation Game (Captain vs Crew)
  activeGame: GameState | null;
  gamePending: 'challenge' | 'move' | 'retry' | 'forfeit' | null;
  gameError: string | null;
  gameSyncing: boolean;
  gameRequestGeneration: number;
  gameConnectionGeneration: number;
  gameHydrationGeneration: number;
  gameSnapshotEpoch: number;
  gameTombstones: Set<string>;
  gameChallengeAgentId: string | null;
  refreshActiveGame: () => Promise<void>;
  /** BF-1155: asks the vessel for its build queue. It never rejects. */
  refreshBuildQueue: () => Promise<void>;
  retryGame: () => Promise<void>;
  gamePanelPos: { x: number; y: number };
  challengeAgent: (agentId: string) => Promise<void>;
  makeGameMove: (position: string) => Promise<void>;
  forfeitGame: () => Promise<void>;
  closeGame: () => void;
  setGamePanelPos: (pos: { x: number; y: number }) => void;
  // Bill System actions (AD-618d)
  fetchBillDefinitions: () => Promise<void>;
  fetchBillInstances: (status?: string) => Promise<void>;
  activateBill: (billId: string, context?: Record<string, unknown>) => Promise<BillActivation>;
  selectBillInstance: (instanceId: string | null) => void;
}

/** Derive MissionControlTasks from BuildQueueItems (AD-322). */
function buildQueueToTasks(items: BuildQueueItem[]): MissionControlTask[] {
  const statusMap: Record<string, MissionControlTask['status']> = {
    queued: 'queued',
    dispatched: 'working',
    building: 'working',
    reviewing: 'review',
    merged: 'done',
    failed: 'failed',
  };
  return items.map(b => ({
    id: b.id,
    type: 'build' as const,
    title: b.title,
    department: 'engineering',
    status: statusMap[b.status] || 'queued',
    agent_type: 'builder',
    agent_id: b.builder_id || '',
    started_at: 0,
    completed_at: 0,
    priority: b.priority,
    ad_number: b.ad_number,
    error: b.error,
    metadata: { file_footprint: b.file_footprint, commit_hash: b.commit_hash, worktree_path: b.worktree_path },
  }));
}

/** What the store holds for a build queue: null for an empty one. */
function buildQueueShown(items: BuildQueueItem[]): Pick<HXIState, 'buildQueue' | 'missionControlTasks'> {
  return {
    buildQueue: items.length > 0 ? items : null,
    missionControlTasks: items.length > 0 ? buildQueueToTasks(items) : null,
  };
}

// AD-613: Coalesce rapid Ward Room WebSocket events into batched refreshes
let _wardRoomRefreshTimer: ReturnType<typeof setTimeout> | null = null;
const _wardRoomRefreshFlags = { threads: false, unread: false, dms: false, activeThread: null as string | null };

// BF-1142 (#2034): the reads of Ward Room threads, numbered in the order they were asked for, and for each thread the newest
// read that was shown.
let _wardRoomReadsAsked = 0;
const _wardRoomReadsShown = new Map<string, number>();

// BF-1149 (#2034): the reads of the work types, numbered in the order they were asked for, and the newest one whose list was
// taken.
let _workTypeReadsAsked = 0;
let _workTypeReadTaken = 0;

// BF-1151 (#2034): the order of the reads of the active channel's thread list, and of the DM channels.
const _threadListReads = new ReadOrder();
const _dmListReads = new ReadOrder();
// BF-1177 (#2034): the same for the channels, where a snapshot takes a number too, and for the unread counts.
const _channelListReads = new ReadOrder();
const _unreadReads = new ReadOrder();

function _scheduleWardRoomRefresh(store: any) {
  if (_wardRoomRefreshTimer) return; // already scheduled
  _wardRoomRefreshTimer = setTimeout(() => {
    const flags = { ..._wardRoomRefreshFlags };
    // Reset before executing (new events during execution will schedule another batch)
    _wardRoomRefreshFlags.threads = false;
    _wardRoomRefreshFlags.unread = false;
    _wardRoomRefreshFlags.dms = false;
    _wardRoomRefreshFlags.activeThread = null;
    _wardRoomRefreshTimer = null;

    if (flags.activeThread) void store.rereadWardRoomThread(flags.activeThread);
    if (flags.threads) store.refreshWardRoomThreads();
    if (flags.unread) store.refreshWardRoomUnread();
    if (flags.dms) store.refreshWardRoomDmChannels();
  }, 300); // 300ms debounce window — fast enough for UX, eliminates bursts
}

// AD-837: Ward Room display-mode + window-geometry persistence.
// Mirrors the loadSidebarCollapsed / artifactDrawer.collapsed precedent —
// localStorage-backed, log-and-degrade, validated on load. Read at module
// load (not inside the reducer body) to seed the store defaults.
export type WardRoomDisplayMode = 'docked' | 'floating' | 'maximized';
export interface WardRoomWindowRect { x: number; y: number; w: number; h: number }

const WARDROOM_MODE_KEY = 'probos.wardroom.mode';
const WARDROOM_RECT_KEY = 'probos.wardroom.rect';
const WARDROOM_DEFAULT_RECT: WardRoomWindowRect = { x: 80, y: 80, w: 720, h: 640 };

export function loadWardRoomLayout(): {
  mode: WardRoomDisplayMode;
  rect: WardRoomWindowRect;
} {
  let mode: WardRoomDisplayMode = 'docked';
  let rect: WardRoomWindowRect = { ...WARDROOM_DEFAULT_RECT };
  try {
    const storedMode = localStorage.getItem(WARDROOM_MODE_KEY);
    if (storedMode === 'docked' || storedMode === 'floating' || storedMode === 'maximized') {
      mode = storedMode;
    }
    const storedRect = localStorage.getItem(WARDROOM_RECT_KEY);
    if (storedRect) {
      const parsed = JSON.parse(storedRect) as unknown;
      if (
        parsed && typeof parsed === 'object' &&
        typeof (parsed as WardRoomWindowRect).x === 'number' &&
        typeof (parsed as WardRoomWindowRect).y === 'number' &&
        typeof (parsed as WardRoomWindowRect).w === 'number' &&
        typeof (parsed as WardRoomWindowRect).h === 'number'
      ) {
        rect = parsed as WardRoomWindowRect;
      }
    }
  } catch {
    // localStorage unavailable or malformed JSON — fall back to defaults.
  }
  return { mode, rect };
}

function persistWardRoomMode(mode: WardRoomDisplayMode): void {
  try {
    localStorage.setItem(WARDROOM_MODE_KEY, mode);
  } catch {
    // honest-degrade — storage may be unavailable in some browsers/tests.
  }
}

function persistWardRoomRect(rect: WardRoomWindowRect): void {
  try {
    localStorage.setItem(WARDROOM_RECT_KEY, JSON.stringify(rect));
  } catch {
    // honest-degrade — storage may be unavailable in some browsers/tests.
  }
}

// AD-896: Crew Personnel Console layout — independent localStorage keys so the
// Ship's Office window geometry/mode persists separately from the Ward Room.
// Reuses the WardRoomDisplayMode / WardRoomWindowRect shapes (same three-mode
// window system) but defaults to a floating window (the console is its own
// experience, not a docked sidebar).
const PERSONNEL_MODE_KEY = 'probos.personnel.mode';
const PERSONNEL_RECT_KEY = 'probos.personnel.rect';
export const PERSONNEL_DEFAULT_RECT: WardRoomWindowRect = { x: 120, y: 80, w: 880, h: 660 };

export function loadPersonnelLayout(): {
  mode: WardRoomDisplayMode;
  rect: WardRoomWindowRect;
} {
  let mode: WardRoomDisplayMode = 'floating';
  let rect: WardRoomWindowRect = { ...PERSONNEL_DEFAULT_RECT };
  try {
    const storedMode = localStorage.getItem(PERSONNEL_MODE_KEY);
    if (storedMode === 'docked' || storedMode === 'floating' || storedMode === 'maximized') {
      mode = storedMode;
    }
    const storedRect = localStorage.getItem(PERSONNEL_RECT_KEY);
    if (storedRect) {
      const parsed = JSON.parse(storedRect) as unknown;
      if (
        parsed && typeof parsed === 'object' &&
        typeof (parsed as WardRoomWindowRect).x === 'number' &&
        typeof (parsed as WardRoomWindowRect).y === 'number' &&
        typeof (parsed as WardRoomWindowRect).w === 'number' &&
        typeof (parsed as WardRoomWindowRect).h === 'number'
      ) {
        rect = parsed as WardRoomWindowRect;
      }
    }
  } catch {
    // localStorage unavailable or malformed JSON — fall back to defaults.
  }
  return { mode, rect };
}

function persistPersonnelMode(mode: WardRoomDisplayMode): void {
  try {
    localStorage.setItem(PERSONNEL_MODE_KEY, mode);
  } catch {
    // honest-degrade — storage may be unavailable in some browsers/tests.
  }
}

function persistPersonnelRect(rect: WardRoomWindowRect): void {
  try {
    localStorage.setItem(PERSONNEL_RECT_KEY, JSON.stringify(rect));
  } catch {
    // honest-degrade — storage may be unavailable in some browsers/tests.
  }
}

const LIVE_MAP_LIMIT = 256;
const LIVE_GENERATION_RE = /^[0-9a-f]{32}$/;
let liveCrewOwnerClaim: symbol | null = null;
let liveRailOwnerClaim: symbol | null = null;

function isLiveRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function hasLiveExactKeys(
  value: Record<string, unknown>,
  keys: readonly string[],
): boolean {
  const actual = Object.keys(value).sort();
  const expected = [...keys].sort();
  return actual.length === expected.length
    && actual.every((key, index) => key === expected[index]);
}

function isBoundedLiveId(value: unknown): value is string {
  return typeof value === 'string' && value.length > 0 && value.length <= 128;
}

function isFiniteNonNegative(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0;
}

const LIVE_CREW_STATES = new Set([
  'discussing', 'executing', 'verifying', 'blocked_needs_captain', 'done', 'failed',
]);

function isLiveStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every(item => typeof item === 'string');
}

function isLiveDetailProjection(value: unknown): value is CrewSessionDetailProjection {
  if (!isLiveRecord(value) || !hasLiveExactKeys(value, [
    'task_id', 'thread_id', 'goal', 'origin', 'originator_id', 'facilitator_id',
    'owner_ids', 'state', 'revision', 'success_criteria', 'expected_deliverable',
    'timestamps', 'progress', 'last_result_summary', 'blocker', 'result',
    'verification', 'duplicate_resume_count',
  ])) return false;
  const timestamps = value.timestamps;
  const progress = value.progress;
  if (
    !isLiveRecord(timestamps)
    || !hasLiveExactKeys(timestamps, [
      'created_at', 'transitioned_at', 'started_at', 'first_result_at',
      'verified_at', 'completed_at',
    ])
    || !isLiveRecord(progress)
    || !hasLiveExactKeys(progress, ['total', 'done', 'failed', 'active', 'active_child'])
  ) return false;
  const nullableTimes = ['started_at', 'first_result_at', 'verified_at', 'completed_at'];
  if (
    !isFiniteNonNegative(timestamps.created_at)
    || !isFiniteNonNegative(timestamps.transitioned_at)
    || !nullableTimes.every(key => timestamps[key] === null || isFiniteNonNegative(timestamps[key]))
    || !['total', 'done', 'failed', 'active'].every(
      key => Number.isInteger(progress[key]) && (progress[key] as number) >= 0,
    )
  ) return false;
  const activeChild = progress.active_child;
  if (activeChild !== null && (
    !isLiveRecord(activeChild)
    || !hasLiveExactKeys(activeChild, ['id', 'title', 'status', 'owner_id'])
    || !isBoundedLiveId(activeChild.id)
    || typeof activeChild.title !== 'string'
    || typeof activeChild.status !== 'string'
    || !(activeChild.owner_id === null || isBoundedLiveId(activeChild.owner_id))
  )) return false;
  const blocker = value.blocker;
  if (blocker !== null && (
    !isLiveRecord(blocker)
    || !hasLiveExactKeys(blocker, ['reason', 'since', 'duration_seconds', 'action'])
    || typeof blocker.reason !== 'string'
    || !isFiniteNonNegative(blocker.since)
    || !isFiniteNonNegative(blocker.duration_seconds)
    || blocker.action !== 'retry_start_work'
  )) return false;
  const result = value.result;
  if (result !== null && (
    !isLiveRecord(result)
    || !hasLiveExactKeys(result, ['artifact_id', 'content_hash', 'result_ref', 'evidence_refs'])
    || !isBoundedLiveId(result.artifact_id)
    || typeof result.content_hash !== 'string'
    || !/^[0-9a-f]{64}$/.test(result.content_hash)
    || typeof result.result_ref !== 'string'
    || !/^[0-9a-f]{64}$/.test(result.result_ref)
    || !isLiveStringArray(result.evidence_refs)
    || !result.evidence_refs.every(ref => /^[0-9a-f]{64}$/.test(ref))
  )) return false;
  const verification = value.verification;
  if (verification !== null && (
    !isLiveRecord(verification)
    || !hasLiveExactKeys(verification, [
      'verifier_agent_id', 'confidence', 'critique', 'accepted_count',
      'total_count', 'convergence_rounds',
    ])
    || !isBoundedLiveId(verification.verifier_agent_id)
    || !isFiniteNonNegative(verification.confidence)
    || typeof verification.critique !== 'string'
    || !Number.isInteger(verification.accepted_count)
    || !Number.isInteger(verification.total_count)
    || !Number.isInteger(verification.convergence_rounds)
  )) return false;
  return isBoundedLiveId(value.task_id)
    && isBoundedLiveId(value.thread_id)
    && typeof value.goal === 'string'
    && (value.origin === 'captain' || value.origin === 'agent')
    && isBoundedLiveId(value.originator_id)
    && isBoundedLiveId(value.facilitator_id)
    && isLiveStringArray(value.owner_ids)
    && typeof value.state === 'string' && LIVE_CREW_STATES.has(value.state)
    && Number.isInteger(value.revision) && (value.revision as number) >= 0
    && isLiveStringArray(value.success_criteria)
    && typeof value.expected_deliverable === 'string'
    && typeof value.last_result_summary === 'string'
    && Number.isInteger(value.duplicate_resume_count)
    && (value.duplicate_resume_count as number) >= 0;
}

function isLiveSummaryProjection(value: unknown): value is CrewSessionSummaryProjection {
  if (!isLiveRecord(value) || !hasLiveExactKeys(value, [
    'task_id', 'thread_id', 'goal', 'state', 'facilitator_id', 'owner_ids',
    'progress', 'last_result_summary', 'blocker', 'needs_attention',
    'result_artifact_id', 'verified_at',
  ])) return false;
  const progress = value.progress;
  const blocker = value.blocker;
  return isBoundedLiveId(value.task_id)
    && isBoundedLiveId(value.thread_id)
    && typeof value.goal === 'string'
    && typeof value.state === 'string' && LIVE_CREW_STATES.has(value.state)
    && isBoundedLiveId(value.facilitator_id)
    && isLiveStringArray(value.owner_ids)
    && isLiveRecord(progress)
    && hasLiveExactKeys(progress, ['total', 'done', 'failed', 'active'])
    && ['total', 'done', 'failed', 'active'].every(
      key => Number.isInteger(progress[key]) && (progress[key] as number) >= 0,
    )
    && typeof value.last_result_summary === 'string'
    && (blocker === null || (
      isLiveRecord(blocker)
      && hasLiveExactKeys(blocker, ['reason', 'since', 'duration_seconds'])
      && typeof blocker.reason === 'string'
      && isFiniteNonNegative(blocker.since)
      && isFiniteNonNegative(blocker.duration_seconds)
    ))
    && typeof value.needs_attention === 'boolean'
    && (value.result_artifact_id === null || isBoundedLiveId(value.result_artifact_id))
    && (value.verified_at === null || isFiniteNonNegative(value.verified_at));
}

function isLiveRoomSummary(value: unknown): value is RoomSummary {
  if (!isLiveRecord(value)) return false;
  const hasSession = Object.prototype.hasOwnProperty.call(value, 'session');
  if (!hasLiveExactKeys(value, hasSession
    ? ['outputs', 'steps_total', 'steps_done', 'topic', 'session']
    : ['outputs', 'steps_total', 'steps_done', 'topic'])) return false;
  return Number.isInteger(value.outputs) && (value.outputs as number) >= 0
    && Number.isInteger(value.steps_total) && (value.steps_total as number) >= 0
    && Number.isInteger(value.steps_done) && (value.steps_done as number) >= 0
    && (value.steps_done as number) <= (value.steps_total as number)
    && typeof value.topic === 'string'
    && (!hasSession || isLiveSummaryProjection(value.session));
}

interface ParsedLiveFrame {
  readonly type: string;
  readonly data: Record<string, unknown>;
  readonly timestamp: number;
  readonly generation: string;
  readonly sequence: number;
}

function parseChatThreadMessageAppended(
  value: unknown,
): ChatThreadMessageAppendedData | null {
  if (!isLiveRecord(value) || !hasLiveExactKeys(value, [
    'thread_id', 'message_id', 'author_id', 'role', 'created_at',
  ])) return null;
  if (
    !isBoundedLiveId(value.thread_id)
    || !isBoundedLiveId(value.message_id)
    || !isBoundedLiveId(value.author_id)
    || !['captain', 'agent', 'system'].includes(String(value.role))
    || !isFiniteNonNegative(value.created_at)
  ) return null;
  return value as unknown as ChatThreadMessageAppendedData;
}

function parseArtifactVersionAdded(
  value: unknown,
): ArtifactVersionAddedData | null {
  if (!isLiveRecord(value) || !hasLiveExactKeys(value, [
    'thread_id', 'artifact_id', 'version', 'created_at',
  ])) return null;
  if (
    !isBoundedLiveId(value.thread_id)
    || !isBoundedLiveId(value.artifact_id)
    || !Number.isInteger(value.version)
    || (value.version as number) <= 0
    || !isFiniteNonNegative(value.created_at)
  ) return null;
  return value as unknown as ArtifactVersionAddedData;
}

function parseCrewSessionProjection(
  value: unknown,
): CrewSessionProjectionEventData | null {
  if (!isLiveRecord(value) || !hasLiveExactKeys(value, [
    'parent_id', 'thread_id', 'revision', 'session', 'room_summary',
  ])) return null;
  if (
    !isBoundedLiveId(value.parent_id)
    || !isBoundedLiveId(value.thread_id)
    || !Number.isInteger(value.revision)
    || (value.revision as number) < 0
    || !isLiveDetailProjection(value.session)
    || !isLiveRoomSummary(value.room_summary)
    || !('session' in value.room_summary)
    || !isLiveSummaryProjection(value.room_summary.session)
  ) return null;
  const detail = value.session;
  const room = value.room_summary;
  const summary = room.session;
  if (
    detail.task_id !== value.parent_id
    || summary.task_id !== value.parent_id
    || detail.thread_id !== value.thread_id
    || summary.thread_id !== value.thread_id
    || detail.revision !== value.revision
    || detail.state !== summary.state
    || detail.goal !== summary.goal
    || room.topic !== detail.goal
    || room.steps_total < 0
    || room.steps_total > 1000
    || room.steps_done < 0
    || room.steps_done > room.steps_total
    || room.outputs < 0
    || detail.progress.total !== summary.progress.total
    || detail.progress.done !== summary.progress.done
    || detail.progress.failed !== summary.progress.failed
    || detail.progress.active !== summary.progress.active
  ) return null;
  return value as unknown as CrewSessionProjectionEventData;
}

function isStateSnapshotData(value: unknown): value is StateSnapshot {
  if (!isLiveRecord(value)) return false;
  if (
    !Array.isArray(value.agents)
    || !Array.isArray(value.connections)
    || !Array.isArray(value.pools)
    || value.agents.length > 1000
    || value.connections.length > 1000
    || value.pools.length > 1000
    || typeof value.system_mode !== 'string'
    || !Number.isFinite(value.tc_n)
    || !Number.isFinite(value.routing_entropy)
  ) return false;
  return value.agents.every((agent) => (
    isLiveRecord(agent)
    && isBoundedLiveId(agent.id)
    && typeof agent.agent_type === 'string'
    && typeof agent.callsign === 'string'
    && typeof agent.display_name === 'string'
    && typeof agent.pool === 'string'
    && typeof agent.state === 'string'
    && typeof agent.confidence === 'number'
    && typeof agent.trust === 'number'
    && typeof agent.tier === 'string'
  )) && value.connections.every((connection) => (
    isLiveRecord(connection)
    && typeof connection.source === 'string'
    && typeof connection.target === 'string'
    && typeof connection.rel_type === 'string'
    && typeof connection.weight === 'number'
  )) && value.pools.every((pool) => (
    isLiveRecord(pool)
    && typeof pool.name === 'string'
    && typeof pool.agent_type === 'string'
    && Number.isInteger(pool.size)
    && Number.isInteger(pool.target_size)
  ));
}

function parseLiveFrame(event: WSEvent): ParsedLiveFrame | null {
  const raw = event as unknown;
  if (!isLiveRecord(raw) || !hasLiveExactKeys(raw, [
    'type', 'data', 'timestamp', 'stream',
  ])) return null;
  if (
    typeof raw.type !== 'string'
    || raw.type.length === 0
    || raw.type.length > 128
    || !isLiveRecord(raw.data)
    || !isFiniteNonNegative(raw.timestamp)
    || !isLiveRecord(raw.stream)
    || !hasLiveExactKeys(raw.stream, ['generation', 'sequence'])
    || typeof raw.stream.generation !== 'string'
    || !LIVE_GENERATION_RE.test(raw.stream.generation)
    || !Number.isInteger(raw.stream.sequence)
    || (raw.stream.sequence as number) < 0
  ) return null;
  if (raw.type === 'state_snapshot' && !isStateSnapshotData(raw.data)) return null;
  if (
    raw.type === 'resync_required'
    && !hasLiveExactKeys(raw.data, [])
  ) return null;
  if (
    raw.type === 'chat_thread_message_appended'
    && parseChatThreadMessageAppended(raw.data) === null
  ) return null;
  if (
    raw.type === 'artifact_version_added'
    && parseArtifactVersionAdded(raw.data) === null
  ) return null;
  if (
    raw.type === 'crew_session_projection'
    && parseCrewSessionProjection(raw.data) === null
  ) return null;
  if (parseToolProgress(raw.type, raw.data) === 'malformed') return null;
  return {
    type: raw.type,
    data: raw.data,
    timestamp: raw.timestamp,
    generation: raw.stream.generation,
    sequence: raw.stream.sequence as number,
  };
}

/**
 * BF-720: how many drop records to retain. Bounded so a drop storm (a client
 * awaiting a snapshot while the server keeps emitting) cannot grow the store.
 */
const LIVE_DROP_LOG_LIMIT = 32;

/**
 * BF-720: best-effort thread identity for a frame that may not have parsed.
 * A drop record is only useful if it names the transcript that went quiet, and
 * the shape gate rejects frames before any typed accessor is available.
 */
function liveFrameThreadId(event: unknown): string | null {
  if (!isLiveRecord(event) || !isLiveRecord(event.data)) return null;
  const threadId = event.data.thread_id;
  return typeof threadId === 'string' && threadId.length > 0 && threadId.length <= 128
    ? threadId
    : null;
}

function boundedMapSet<K, V>(
  source: ReadonlyMap<K, V>,
  key: K,
  value: V,
): Map<K, V> {
  const next = new Map(source);
  if (!next.has(key) && next.size >= LIVE_MAP_LIMIT) {
    const oldest = next.keys().next();
    if (!oldest.done) next.delete(oldest.value);
  }
  next.set(key, value);
  return next;
}

function parseGameSnapshot(value: unknown): GameState | null {
  if (!isLiveRecord(value)) return null;
  if ('participants' in value && (!Array.isArray(value.participants)
    || value.participants.length !== 2 || !value.participants.every(player =>
      typeof player === 'string' && player.length > 0 && player.trim() === player))) return null;
  const flatBoard = Array.isArray(value.board) && value.board.every(cell => typeof cell === 'string');
  const matrixBoard = Array.isArray(value.board) && value.board.every(row =>
    Array.isArray(row) && row.every(cell => typeof cell === 'string'));
  const textKeys = ['game_id', 'game_type', 'current_player', 'winner', 'opponent',
    'opponent_agent_id', 'thread_id', 'opponent_turn_reason', 'turn_id', 'attempt_id', 'event_id'];
  if (textKeys.some(key => typeof value[key] !== 'string') || !value.game_id
    || !Number.isSafeInteger(value.revision) || (value.revision as number) < 0
    || !Number.isSafeInteger(value.moves_count) || (value.moves_count as number) < 0
    || !Array.isArray(value.board) || (!flatBoard && !matrixBoard)
    || !Array.isArray(value.valid_moves) || !value.valid_moves.every(move => typeof move === 'string')
    || !['in_progress', 'won', 'draw', 'forfeited'].includes(value.status as string)
    || !['idle', 'queued', 'thinking', 'recoverable'].includes(value.opponent_turn_status as string)
    || (value.game_type === 'tictactoe' && (!flatBoard || value.board.length !== 9))
    || (value.game_type === 'chess' && (!matrixBoard || value.board.length !== 8
      || value.board.some(row => !Array.isArray(row) || row.length !== 8)))) return null;
  return {
    gameId: value.game_id as string, gameType: value.game_type as string,
    board: value.board.map(cell => Array.isArray(cell) ? [...cell] : cell) as GameState['board'],
    currentPlayer: value.current_player as string,
    status: value.status as GameState['status'], winner: value.winner as string,
    validMoves: [...value.valid_moves] as string[], movesCount: value.moves_count as number,
    opponent: value.opponent as string, opponentAgentId: value.opponent_agent_id as string,
    ...('participants' in value ? { participants: [...value.participants as string[]] as [string, string] } : {}),
    threadId: value.thread_id as string, revision: value.revision as number,
    opponentTurnStatus: value.opponent_turn_status as GameState['opponentTurnStatus'],
    opponentTurnReason: value.opponent_turn_reason as string,
    turnId: value.turn_id as string, attemptId: value.attempt_id as string,
    eventId: value.event_id as string,
  };
}

export const GAME_TOMBSTONE_LIMIT = 128;
const GAME_REFRESH_ERROR = 'Game state could not be refreshed. Reconnect to try again.';

function retireGame(tombstones: Set<string>, gameId: string): void {
  tombstones.add(gameId);
  while (tombstones.size > GAME_TOMBSTONE_LIMIT) {
    const oldest = tombstones.values().next();
    if (!oldest.done) tombstones.delete(oldest.value);
  }
}

function reconcileGameSnapshot(
  state: HXIState, game: GameState | null, source: 'active' | 'event' | 'response',
  expectedGameId?: string,
): Partial<HXIState> {
  const current = state.activeGame;
  const tombstones = new Set(state.gameTombstones);
  if (game === null) {
    if (source !== 'active' || state.gamePending === 'challenge') return {};
    if (current) retireGame(tombstones, current.gameId);
    return {
      activeGame: current?.status === 'in_progress' ? null : current,
      gameTombstones: tombstones, gameSnapshotEpoch: state.gameSnapshotEpoch + 1,
      gameRequestGeneration: state.gameRequestGeneration + 1, gamePending: null,
      gameChallengeAgentId: null,
    };
  }
  if (expectedGameId && expectedGameId !== game.gameId) return {};
  if (tombstones.has(game.gameId)) return {};
  if (current?.gameId === game.gameId) {
    if (game.revision <= current.revision || current.status !== 'in_progress'
      || game.opponentAgentId !== current.opponentAgentId || game.gameType !== current.gameType) return {};
  } else {
    if (source === 'event') return {};
    if (state.gamePending === 'challenge' && game.opponentAgentId !== state.gameChallengeAgentId) return {};
    if (source === 'response' && (state.gamePending !== 'challenge'
      || current?.status === 'in_progress')) return {};
  }
  if (current && current.gameId !== game.gameId) retireGame(tombstones, current.gameId);
  if (game.status !== 'in_progress') retireGame(tombstones, game.gameId);
  return {
    activeGame: game, gameTombstones: tombstones,
    gameSnapshotEpoch: state.gameSnapshotEpoch + 1,
    ...(game.status !== 'in_progress' ? {
      gameRequestGeneration: state.gameRequestGeneration + 1,
      gamePending: null, gameChallengeAgentId: null,
    } : {}),
  };
}

async function submitGameRequest(
  set: (update: Partial<HXIState> | ((state: HXIState) => Partial<HXIState>)) => void,
  get: () => HXIState,
  action: 'challenge' | 'move' | 'retry' | 'forfeit',
  body: Record<string, unknown>,
): Promise<void> {
  const initial = get();
  if (initial.gamePending || initial.gameSyncing || !initial.connected) return;
  const request = initial.gameRequestGeneration + 1;
  const connection = initial.gameConnectionGeneration;
  set({ gamePending: action, gameError: null, gameRequestGeneration: request,
    gameChallengeAgentId: action === 'challenge' ? body.opponent_agent_id as string : null });
  const isCurrent = (): boolean => get().gameRequestGeneration === request
    && get().gameConnectionGeneration === connection;
  try {
    const response = await fetch(`/api/recreation/${action}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    if (!isCurrent()) return;
    const data = await response.json().catch(() => null);
    if (!isCurrent()) return;
    if (!response.ok) {
      const detail = isLiveRecord(data) && typeof data.detail === 'string' ? data.detail : 'Request failed. Try again.';
      set({ gameError: detail });
      if (response.status === 409) await get().refreshActiveGame();
      return;
    }
    if (action === 'forfeit' && isLiveRecord(data) && data.status === 'forfeited' && !data.game_id) {
      await get().refreshActiveGame();
      return;
    }
    const game = parseGameSnapshot(data);
    if (!game) {
      set({ gameError: 'Invalid game response. Refreshing game state.' });
      await get().refreshActiveGame();
      return;
    }
    set(state => reconcileGameSnapshot(state, game, 'response', body.game_id as string | undefined));
  } catch {
    if (isCurrent()) set({ gameError: 'Game request failed. Check the connection and try again.' });
  } finally {
    if (isCurrent()) set({ gamePending: null, gameChallengeAgentId: null });
  }
}

export const useStore = create<HXIState>((set, get) => ({
  agents: new Map(),
  connections: [],
  pools: [],
  groupCenters: new Map(),
  poolToGroup: {},
  poolGroups: {},
  systemMode: 'active',
  activeDag: null,
  chatHistory: (() => {
    try {
      const stored = localStorage.getItem('hxi_chat_history');
      if (stored) return JSON.parse(stored) as ChatMessage[];
    } catch {}
    return [];
  })(),
  tcN: 0,
  routingEntropy: 0,
  pendingConsensusFlash: null,
  pendingSelfModBloom: null,
  selfModProgress: null,
  buildProgress: null,
  designProgress: null,
  transporterProgress: null,
  buildQueue: null,
  missionControlTasks: null,
  bridgeOpen: false,
  bridgePinned: readPresentation(BRIDGE_PINNED),
  // AD-1308 S3e-D10: a presentation preference, so the in-memory value is set even when the write fails (S3c-D2).
  setBridgePinned: (pinned) => {
    writePresentation(BRIDGE_PINNED, pinned);
    set({ bridgePinned: pinned });
  },
  mainViewer: 'canvas' as const,
  agentTasks: null,
  workItems: null,
  workItemReadStates: new Map(),
  workBookings: null,
  bookableResources: null,
  workTypeDefinitions: null,
  workTemplates: null,
  expandedGlassTask: null,
  notifications: null,
  billDefinitions: [],
  billInstances: [],
  billSelectedInstanceId: null,
  pendingRoutingPulse: null,
  pendingFeedbackPulse: null,
  connected: false,
  hoveredAgent: null,
  tooltipPos: { x: 0, y: 0 },
  pinnedAgent: null,
  // AD-722b-4a: fleet telemetry map, populated by useFleetAvatarTelemetry.
  avatarTelemetry: new Map(),
  // Agent Profile Panel (AD-406)
  activeProfileAgent: null,
  // AD-937: no group override at boot; set only by openGroupChatThread.
  activeProfileThreadId: null,
  notificationNavigation: null,
  setNotificationNavigation: (request) => set({ notificationNavigation: request }),
  profilePanelPos: { x: 100, y: 100 },
  // AD-940: match the CHATS panel's prior fixed origin (left:60 / top:60) so
  // enabling drag does not visually move it on first render.
  chatsPanelPos: { x: 60, y: 60 },
  agentConversations: new Map(),
  // AD-791a: empty maps at boot; ProfileChatTab + hydrateChatThreads
  // populate them as turns and /api/threads responses land.
  threadIdByAgent: new Map(),
  chatThreads: new Map(),
  crewSessionsByParent: new Map(),
  crewSessionSummariesByThread: new Map(),
  roomSummariesByThread: new Map(),
  liveGeneration: null,
  liveSequence: 0,
  toolProgress: initialToolProgress(),
  liveRepairEpoch: 0,
  liveThreadRefresh: null,
  liveArtifactRefresh: null,
  liveTodoRefresh: null,
  crewParentRefresh: null,
  liveCrewOwnerParentId: null,
  liveRailOwner: null,
  // BF-720: no frame has been dropped yet.
  liveDropCount: 0,
  liveDrops: [],
  // AD-938: empty at boot; ProfileChatTab populates per active thread.
  threadMessages: new Map(),
  activeThreadId: null,
  // AD-793 (Wave 196): empty Map at boot; ThreadSidebar mounts
  // hydrateProjects from /api/projects.
  projects: new Map(),
  // AD-797 (Wave 197): artifact slice boot state. Drawer hydrates
  // the active thread on mount + on activeThreadId change. Persisted
  // collapsed state is hydrated by ArtifactDrawer on mount (we can't
  // read localStorage during module evaluation in some test
  // environments).
  artifactsByThread: new Map(),
  selectedArtifactId: null,
  artifactDrawerCollapsed: false,
  // Ward Room (AD-407)
  wardRoomChannels: [],
  wardRoomChannelsRead: idleResource(),
  // Ward Room HXI (AD-407c)
  wardRoomOpen: false,
  shipsLockerOpen: false,  // AD-1001b
  mcpServersOpen: false,  // AD-1018
  approvalsCenterOpen: false,  // AD-1201
  mcpAppsOpen: false,  // AD-1024
  workstationOpen: false,  // AD-1021
  browserWorkstationOpen: false,  // AD-1052
  workstationDoc: null,  // AD-1021
  workspaceOpen: false,  // AD-1023
  activeWorkspace: null,  // AD-1023
  wardRoomActiveChannel: null,
  wardRoomThreads: [],
  wardRoomThreadsRead: idleResource(),
  wardRoomActiveThread: null,
  wardRoomThreadDetail: null,
  wardRoomThreadReadFailed: false,
  wardRoomUnread: {},
  wardRoomUnreadRead: idleResource(),
  wardRoomView: 'channels' as const,
  wardRoomDmPending: null,
  wardRoomDmChannels: [],
  wardRoomDmRead: idleResource(),
  pendingApprovals: [],  // AD-1201
  approvalResources: { capability: idleResource('capability'), skill: idleResource('skill') },
  approvalPoll: {
    capability: { failures: 0, failedAt: null, nextAt: null },
    skill: { failures: 0, failedAt: null, nextAt: null },
  },
  approvalControllers: { capability: null, skill: null },
  approvalIssuedSeq: { capability: 0, skill: 0 },
  decidedApprovals: new Set<string>(),  // BF-723
  approvalRequestSeq: 0,  // BF-723
  approvalAppliedSeq: { capability: 0, skill: 0 },  // BF-723
  _wardRoomThreadCache: new Map(),
  // AD-837: seed display-mode + window rect from persisted layout.
  wardRoomDisplayMode: loadWardRoomLayout().mode,
  wardRoomWindowRect: loadWardRoomLayout().rect,
  // AD-896: seed Crew Personnel Console layout from persisted state.
  personnelConsoleOpen: false,
  personnelConsoleAgentId: null,
  personnelDisplayMode: loadPersonnelLayout().mode,
  personnelWindowRect: loadPersonnelLayout().rect,
  communicationsSettings: { dm_min_rank: 'ensign', recreation_min_rank: 'ensign' },
  communicationsReadNote: null,
  communicationsRankChanges: NO_RANK_CHANGES,
  // Crew Manifest (AD-513)
  crewManifestOpen: false,
  crewManifest: null,
  // AD-930: presence map starts empty; the roster poll hydrates it.
  presence: {},
  crewManifestResource: idleResource(),
  presenceResource: idleResource(),
  // AD-919/AD-931: unified Chats panel
  chatsOpen: false,
  // AD-569g: Behavioral Metrics Dashboard
  behavioralMetricsOpen: false,
  behavioralMetricsLoading: false,
  behavioralMetricsLatest: null,
  behavioralMetricsHistory: [],
  behavioralMetricsResource: idleResource(),
  behavioralMetricsHistoryResource: idleResource(),
  // AD-520: Spatial Knowledge Explorer
  spatialExplorerOpen: false,
  spatialViewMode: 'graph' as SpatialViewMode,
  spatialSelectedNode: null,
  spatialGraphData: null,
  spatialLayoutData: null,
  // AD-562: Ship's Records Knowledge Browser
  knowledgeBrowserOpen: false,
  knowledgeBrowserView: 'list' as KnowledgeBrowserView,
  knowledgeBrowserSelectedPath: null,
  knowledgeBrowserFilters: { ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS },
  knowledgeBrowserEntries: [],
  knowledgeBrowserSelectedDoc: null,
  knowledgeBrowserBacklinks: null,
  knowledgeBrowserGraphData: null,
  knowledgeBrowserTimeline: null,
  knowledgeBrowserLoading: false,
  knowledgeBrowserResources: knowledgeResources(),
  knowledgeBrowserQuery: '',
  knowledgeBrowserSearchQuery: null,
  // Assignments (AD-408)
  assignments: [],
  // Scheduled Tasks (Phase 25a)
  scheduledTasks: [] as ScheduledTaskView[],
  showIntro: typeof localStorage !== 'undefined' && !localStorage.getItem('hxi_seen_intro'),
  showLegend: false,
  showHistory: false,
  pinnedResponse: false,
  responseText: '',
  responseVisible: false,
  processing: false,
  pendingRequests: 0,
  pendingChar: '',
  chatDrafts: {},
  composerDrafts: new Map(),
  updateComposerDraft: (owner, update) => {
    if (!owner) return;
    set((state) => {
      const drafts = new Map(state.composerDrafts);
      const current = drafts.get(owner) ?? {
        text: '', attachments: [], pendingUploads: 0, error: null,
      };
      drafts.set(owner, update(current));
      return { composerDrafts: drafts };
    });
  },
  workTabForms: new Map(),
  updateWorkTabForms: (agentId, update) => set((state) => {
    const next = new Map(state.workTabForms);
    const kept = update(next.get(agentId) ?? EMPTY_WORK_TAB_FORMS);
    if (kept) next.set(agentId, kept); else next.delete(agentId);
    return { workTabForms: next };
  }),
  soundEnabled: false,
  voiceEnabled: false,
  // AD-949: call audio ON by default — combined with the hook's meetingActive
  // self-gate, a freshly started call is audible without enabling the
  // Ship's-Computer voice.
  callAudioEnabled: true,
  // AD-984a: the meeting transcript is visible by default (byte-identical to
  // today); the Captain hides it from the GroupChatHeader toggle in a call.
  meetingChatVisible: true,
  // AD-952: no agent typing on boot. Session-scoped, no localStorage.
  typingAgent: null,
  // AD-705: hydrate wake-word toggle from localStorage; default OFF.
  wakeWordEnabled: (() => {
    try {
      return localStorage.getItem('hxi_wake_word_enabled') === '1';
    } catch {
      return false;
    }
  })(),
  ...(() => {
    try {
      const stored = localStorage.getItem('hxi_atmosphere_prefs');
      if (stored) {
        const p = JSON.parse(stored);
        return {
          scanLinesEnabled: !!p.scanLinesEnabled,
          chromaticAberrationEnabled: !!p.chromaticAberrationEnabled,
          dataRainEnabled: !!p.dataRainEnabled,
          atmosphereIntensity: typeof p.atmosphereIntensity === 'number' ? p.atmosphereIntensity : 0.3,
        };
      }
    } catch {}
    return { scanLinesEnabled: false, chromaticAberrationEnabled: false, dataRainEnabled: false, atmosphereIntensity: 0.3 };
  })(),

  // AD-526b: Recreation Game
  activeGame: null,
  gamePending: null,
  gameError: null,
  gameSyncing: false,
  gameRequestGeneration: 0,
  gameConnectionGeneration: 0,
  gameHydrationGeneration: 0,
  gameSnapshotEpoch: 0,
  gameTombstones: new Set(),
  gameChallengeAgentId: null,
  gamePanelPos: { x: 200, y: 120 },

  setConnected: (v) => {
    soundEngine.setConnected(v);
    if (get().connected !== v) {
      set(state => ({ connected: v, gameConnectionGeneration: state.gameConnectionGeneration + 1,
        gameRequestGeneration: state.gameRequestGeneration + 1,
        gameHydrationGeneration: state.gameHydrationGeneration + 1,
        ...(!v ? { toolProgress: reduceToolProgress(state.toolProgress, { kind: 'loss' }) } : {}),
        gamePending: null, gameChallengeAgentId: null, gameSyncing: v }));
    }
  },
  setHoveredAgent: (agent, pos) => set(pos ? { hoveredAgent: agent, tooltipPos: pos } : { hoveredAgent: agent }),
  setPinnedAgent: (agent) => set({ pinnedAgent: agent }),

  // AD-722b-4a: fleet telemetry frame ingestion.
  setAvatarTelemetryFrame: (agent_id, type, payload) => {
    if (type === 'ping') return;
    if (type === 'error') {
      if (typeof console !== 'undefined') {
        console.warn('avatar-telemetry error frame for', agent_id, payload);
      }
      return;
    }
    set((state) => {
      const next = new Map(state.avatarTelemetry);
      if (type === 'snapshot') {
        next.set(agent_id, payload);
      } else {
        // diff
        const prev = next.get(agent_id);
        if (prev === undefined) {
          // No prior snapshot - drop the diff. The server's
          // full_snapshot_every_n cadence guarantees a snapshot within N
          // ticks; until then we have nothing to merge into.
          return state;
        }
        next.set(agent_id, { ...prev, ...payload });
      }
      return { avatarTelemetry: next };
    });
  },
  // Agent Profile Panel actions (AD-406)
  openAgentProfile: (agentId) => set({
    notificationNavigation: null,
    activeProfileAgent: agentId,
    // AD-937: a roster/1:1 open clears any group override so the profile
    // re-resolves to the agent's 1:1 default (the unreachable-1:1 fix).
    activeProfileThreadId: null,
    pinnedAgent: null,  // dismiss tooltip when profile opens
  }),
  // AD-937: open a group thread in the host's profile via the override so the
  // group is addressable WITHOUT clobbering the host's single ``threadIdByAgent``
  // 1:1 slot. Mirrors openAgentProfile's body otherwise (dismiss tooltip).
  openGroupChatThread: (hostId, threadId) => set({
    notificationNavigation: null,
    activeProfileAgent: hostId,
    activeProfileThreadId: threadId,
    pinnedAgent: null,
  }),
  // BF: clear activeProfileThreadId too. The group/call surface (AD-954a)
  // renders from the THREAD id and re-derives the host from the thread's
  // participants, so nulling only activeProfileAgent leaves an agent-created
  // group chat open (the close ✕ appears to do nothing). A 1:1 keyed on
  // activeProfileAgent is unaffected (its threadId override is already null).
  closeAgentProfile: () => set({ activeProfileAgent: null, activeProfileThreadId: null, notificationNavigation: null }),
  // AD-513: Crew Manifest actions
  openCrewManifest: async () => {
    set({ crewManifestOpen: true });
    crewManifestRequest?.abort();
    const controller = new AbortController();
    crewManifestRequest = controller;
    const pending = loadingResource(get().crewManifestResource, CREW_MANIFEST_IDENTITY);
    set({ crewManifestResource: pending });
    const result = await requestResource(
      '/api/ontology/crew-manifest', pending, isCrewManifestPayload, payload => payload.manifest.length === 0, controller.signal,
    );
    if (!result || crewManifestRequest !== controller) return;
    crewManifestRequest = null;
    set(result.data !== null && (result.status === 'ready' || result.status === 'empty')
      ? { crewManifestResource: result, crewManifest: result.data.manifest.map(crewManifestEntry) }
      : { crewManifestResource: result });
  },
  closeCrewManifest: () => {
    crewManifestRequest?.abort();
    crewManifestRequest = null;
    set({ crewManifestOpen: false });
  },
  // AD-930: fetch the crew presence map — ambient data, so no open/close. The roster polls it; the code workstation reads it once per agent.
  fetchPresence: async () => {
    presenceRequest?.abort();
    const controller = new AbortController();
    presenceRequest = controller;
    const held = get().presenceResource;
    // A read over a held reading keeps that reading's status: an ordinary refresh shows nothing, a stale failure keeps showing.
    const pending = held.data !== null ? { ...held, refreshing: true } : loadingResource(held, CREW_PRESENCE_IDENTITY);
    set({ presenceResource: pending });
    const result = await requestResource('/api/crew/presence', pending, isCrewPresencePayload, () => false, controller.signal);
    if (!result || presenceRequest !== controller) return;
    presenceRequest = null;
    set(result.data !== null && (result.status === 'ready' || result.status === 'empty')
      ? { presenceResource: result, presence: presenceProjection(result.data.presence) }
      : { presenceResource: result });
  },
  // AD-1312 S2: the seven notebook actions are adapters over the Knowledge state: Notebooks is Knowledge with its directory filter set to "notebooks".
  openNotebooks: async () => {
    cancelKnowledgeRequests();   // before the reset, so that no answer for the earlier scope lands after it
    set({
      knowledgeBrowserFilters: { ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, directory: 'notebooks' },
      knowledgeBrowserView: 'list',
      knowledgeBrowserQuery: '', knowledgeBrowserSearchQuery: null,
      knowledgeBrowserSelectedPath: null, knowledgeBrowserSelectedDoc: null, knowledgeBrowserBacklinks: null,
      knowledgeBrowserGraphData: null, knowledgeBrowserTimeline: null, knowledgeBrowserEntries: [],
      knowledgeBrowserResources: knowledgeResources(), knowledgeBrowserLoading: false,
    });
    await get().openKnowledgeBrowser();
  },
  closeNotebooks: () => { if (knowledgeScope(get().knowledgeBrowserFilters) === 'notebooks') get().closeKnowledgeBrowser(); },
  selectNotebookAuthor: async (callsign) => get().setKnowledgeBrowserFilters({ directory: 'notebooks', author: callsign }),
  selectNotebookEntry: (path) => get().selectKnowledgeBrowserEntry(path),
  setNotebookSearchQuery: (q) => get().setKnowledgeBrowserQuery(q),
  runNotebookSearch: async () => {
    if (knowledgeScope(get().knowledgeBrowserFilters) !== 'notebooks') get().setKnowledgeBrowserFilters({ directory: 'notebooks' });
    await get().runKnowledgeSearch();
  },
  clearNotebookSearch: () => get().clearKnowledgeSearch(),
  // AD-919/AD-931: Chats panel open/close (synchronous; the panel fetches on mount).
  openChats: () => set({ chatsOpen: true }),
  closeChats: () => set({ chatsOpen: false }),
  // AD-1021: code/text workstation overlay — open with a document, close clears it.
  openWorkstation: (doc) => set({ workstationOpen: true, workstationDoc: doc }),
  closeWorkstation: () => set({ workstationOpen: false, workstationDoc: null }),
  openWorkspace: (ws) => set({ workspaceOpen: true, activeWorkspace: ws }),  // AD-1023
  closeWorkspace: () => set({ workspaceOpen: false, activeWorkspace: null }),  // AD-1023
  // AD-569g: Behavioral Metrics Dashboard
  openBehavioralMetrics: async () => {
    set({ behavioralMetricsOpen: true, behavioralMetricsLoading: true });
    await get().refreshBehavioralMetrics();
  },
  closeBehavioralMetrics: () => {
    behavioralMetricsRequest?.abort();
    behavioralMetricsRequest = null;
    set({ behavioralMetricsOpen: false, behavioralMetricsLoading: false });
  },
  // AD-1312 S1b: one refresh at a time. A refresh aborts the previous one, and a result that is not the current refresh's writes
  // nothing. A read that fails keeps the last snapshot and history in their fields; the resource carries the failure.
  refreshBehavioralMetrics: async () => {
    behavioralMetricsRequest?.abort();
    const controller = new AbortController();
    behavioralMetricsRequest = controller;
    const pendingLatest = loadingResource(get().behavioralMetricsResource, BEHAVIORAL_METRICS_IDENTITY);
    const pendingHistory = loadingResource(get().behavioralMetricsHistoryResource, BEHAVIORAL_METRICS_HISTORY_IDENTITY);
    set({ behavioralMetricsResource: pendingLatest, behavioralMetricsHistoryResource: pendingHistory, behavioralMetricsLoading: true });
    const [latest, history] = await Promise.all([
      requestResource(
        '/api/behavioral-metrics', pendingLatest, isBehavioralMetricsLatest, isBehavioralMetricsEmpty, controller.signal,
      ),
      requestResource(
        '/api/behavioral-metrics/history?limit=20', pendingHistory, isBehavioralMetricsHistory,
        payload => payload.snapshots.length === 0, controller.signal,
      ),
    ]);
    if (!latest || !history || behavioralMetricsRequest !== controller) return;
    behavioralMetricsRequest = null;
    set({
      behavioralMetricsResource: latest,
      behavioralMetricsHistoryResource: history,
      behavioralMetricsLoading: false,
      ...(latest.data !== null && (latest.status === 'ready' || latest.status === 'empty')
        ? { behavioralMetricsLatest: isBehavioralMetricsEmpty(latest.data) ? null : latest.data } : {}),
      ...(history.data !== null && (history.status === 'ready' || history.status === 'empty')
        ? { behavioralMetricsHistory: history.data.snapshots } : {}),
    });
  },
  // AD-520: Spatial Knowledge Explorer
  openSpatialExplorer: () => set({ spatialExplorerOpen: true }),
  closeSpatialExplorer: () => set({ spatialExplorerOpen: false, spatialSelectedNode: null }),
  setSpatialViewMode: (mode) => set({ spatialViewMode: mode }),
  setSpatialSelectedNode: (sel) => set({ spatialSelectedNode: sel }),
  setSpatialGraphData: (data) => set({ spatialGraphData: data }),
  setSpatialLayoutData: (data) => set({ spatialLayoutData: data }),
  // AD-562: Ship's Records Knowledge Browser
  openKnowledgeBrowser: async () => {
    set({ knowledgeBrowserOpen: true });
    await get().refreshKnowledgeBrowser();
  },
  closeKnowledgeBrowser: () => {
    cancelKnowledgeRequests();
    set({
      knowledgeBrowserOpen: false,
      knowledgeBrowserSelectedPath: null,
      knowledgeBrowserSelectedDoc: null,
      knowledgeBrowserBacklinks: null,
      knowledgeBrowserEntries: [],
      knowledgeBrowserGraphData: null,
      knowledgeBrowserTimeline: null,
      knowledgeBrowserLoading: false,
      knowledgeBrowserResources: knowledgeResources(),
      knowledgeBrowserQuery: '',
      knowledgeBrowserSearchQuery: null,
    });
  },
  setKnowledgeBrowserView: (view) => set({ knowledgeBrowserView: view }),
  setKnowledgeBrowserFilters: (partial) => {
    const next = { ...get().knowledgeBrowserFilters, ...partial };
    if ((Object.keys(next) as Array<keyof KnowledgeBrowserFilters>).every(key => next[key] === get().knowledgeBrowserFilters[key])) {
      void get().refreshKnowledgeBrowser();
      return;
    }
    // Only a new `directory` changes the search request: any other filter leaves a committed search, pending or answered, as it is.
    const rerunSearch = next.directory !== get().knowledgeBrowserFilters.directory && get().knowledgeBrowserSearchQuery !== null;
    cancelKnowledgeRequests(rerunSearch ? undefined : KNOWLEDGE_READS_WITHOUT_SEARCH);
    set(state => ({
      knowledgeBrowserFilters: next,
      knowledgeBrowserResources: rerunSearch ? knowledgeResources() : { ...knowledgeResources(), search: state.knowledgeBrowserResources.search },
      knowledgeBrowserEntries: [], knowledgeBrowserGraphData: null, knowledgeBrowserTimeline: null,
      knowledgeBrowserSelectedDoc: null, knowledgeBrowserBacklinks: null, knowledgeBrowserLoading: false,
    }));
    void Promise.all(knowledgeReads(Boolean(get().knowledgeBrowserSelectedPath), rerunSearch).map(resource => get().retryKnowledgeResource(resource)));
  },
  refreshKnowledgeBrowser: async () => {
    const resources = knowledgeReads(Boolean(get().knowledgeBrowserSelectedPath), get().knowledgeBrowserSearchQuery !== null);
    await Promise.all(resources.map(resource => get().retryKnowledgeResource(resource)));
  },
  selectKnowledgeBrowserEntry: async (path: string) => {
    cancelKnowledgeRequests(['document', 'backlinks']);
    const samePath = get().knowledgeBrowserSelectedPath === path;
    set(state => {
      const resources = {
        ...state.knowledgeBrowserResources,
        document: samePath ? state.knowledgeBrowserResources.document : idleResource<KnowledgePayload>(),
        backlinks: samePath ? state.knowledgeBrowserResources.backlinks : idleResource<KnowledgePayload>(),
      };
      return {
        knowledgeBrowserOpen: state.knowledgeBrowserOpen || Boolean(path),
        knowledgeBrowserSelectedPath: path || null,
        knowledgeBrowserView: 'reader',
        knowledgeBrowserSelectedDoc: samePath ? state.knowledgeBrowserSelectedDoc : null,
        knowledgeBrowserBacklinks: samePath ? state.knowledgeBrowserBacklinks : null,
        knowledgeBrowserResources: resources,
        knowledgeBrowserLoading: Object.values(resources).some(value => value.status === 'loading'),
      };
    });
    await Promise.all(['document', 'backlinks'].map(resource => get().retryKnowledgeResource(resource as KnowledgeResource)));
  },
  retryKnowledgeResource: async (resource) => {
    if (!get().knowledgeBrowserOpen) return;
    const path = get().knowledgeBrowserSelectedPath;
    if ((resource === 'document' || resource === 'backlinks') && !path) return;
    const searchQuery = get().knowledgeBrowserSearchQuery;
    if (resource === 'search' && searchQuery === null) return;
    cancelKnowledgeRequests([resource]);
    const filters = get().knowledgeBrowserFilters;
    const query = new URLSearchParams();
    for (const key of Object.keys(filters).sort() as Array<keyof KnowledgeBrowserFilters>) {
      if (filters[key]) query.set(key, filters[key]);
    }
    const encodedPath = encodeURIComponent(path ?? '');
    const searchRead = resource === 'search' ? knowledgeSearchRead(searchQuery ?? '', filters.directory) : null;
    const urls: Record<KnowledgeResource, string> = {
      browse: `/api/records/browse${query.size ? '?' + query.toString() : ''}`,
      graph: '/api/records/graph?include_quality=true&include_suggested=true',
      timeline: '/api/records/timeline?bucket=day',
      document: `/api/records/documents/${encodedPath}?reader=captain`,
      backlinks: `/api/records/backlinks/${encodedPath}?include_suggested=true`,
      search: searchRead?.url ?? '',
    };
    const identity = searchRead
      ? searchRead.identity
      : JSON.stringify([resource, query.toString(), resource === 'document' || resource === 'backlinks' ? path : null]);
    const pending = loadingResource(get().knowledgeBrowserResources[resource], identity);
    const controller = new AbortController();
    knowledgeRequests.set(resource, controller);
    set(state => ({
      ...knowledgeData(resource, pending.data),
      knowledgeBrowserResources: { ...state.knowledgeBrowserResources, [resource]: pending },
      knowledgeBrowserLoading: true,
    }));
    const result = await requestResource(
      urls[resource], pending,
      (payload): payload is KnowledgePayload => knowledgePayload(resource, payload, path),
      payload => emptyKnowledgePayload(resource, payload), controller.signal,
    );
    if (!result || knowledgeRequests.get(resource) !== controller || !get().knowledgeBrowserOpen) return;
    knowledgeRequests.delete(resource);
    set(state => {
      const resources = { ...state.knowledgeBrowserResources, [resource]: result };
      return {
        ...knowledgeData(resource, result.data),
        knowledgeBrowserResources: resources,
        knowledgeBrowserLoading: Object.values(resources).some(value => value.status === 'loading'),
      };
    });
  },
  setKnowledgeBrowserQuery: (q) => set({ knowledgeBrowserQuery: q }),
  runKnowledgeSearch: async () => {
    if (!get().knowledgeBrowserOpen) return;
    const query = get().knowledgeBrowserQuery.trim();
    if (!query) {
      get().clearKnowledgeSearch();
      return;
    }
    const { identity } = knowledgeSearchRead(query, get().knowledgeBrowserFilters.directory);
    // The committed query and its pending resource are published together, so a query is never shown with an idle read.
    set(state => ({
      knowledgeBrowserSearchQuery: query,
      knowledgeBrowserView: 'list',
      knowledgeBrowserResources: { ...state.knowledgeBrowserResources, search: loadingResource(state.knowledgeBrowserResources.search, identity) },
      knowledgeBrowserLoading: true,
    }));
    await get().retryKnowledgeResource('search');
  },
  clearKnowledgeSearch: () => {
    cancelKnowledgeRequests(['search']);
    // The aborted read never settles, so the flag is recomputed here from the reads that remain.
    set(state => {
      const remaining = { ...state.knowledgeBrowserResources, search: idleResource<KnowledgePayload>() };
      return {
        knowledgeBrowserQuery: '',
        knowledgeBrowserSearchQuery: null,
        knowledgeBrowserResources: remaining,
        knowledgeBrowserLoading: Object.values(remaining).some(value => value.status === 'loading'),
      };
    });
  },
  minimizeAgentProfile: () => {
    const agentId = get().activeProfileAgent;
    if (!agentId) return;
    const convs = new Map(get().agentConversations);
    const conv = convs.get(agentId);
    if (conv) {
      convs.set(agentId, { ...conv, minimized: true });
    }
    // Clear the group-thread override too (AD-954a): the group surface renders
    // from activeProfileThreadId, so it must be nulled to actually minimize a
    // group chat (same root cause as the closeAgentProfile fix).
    set({ activeProfileAgent: null, activeProfileThreadId: null, agentConversations: convs, notificationNavigation: null });
  },
  addAgentMessage: (agentId, role, text, opts) => {
    const receipt = opts?.message;
    if (receipt !== undefined && (!receipt
      || typeof agentId !== 'string' || !agentId.trim()
      || [receipt.id, receipt.threadId, receipt.authorId].some((value) => (
        typeof value !== 'string' || !value.length || value.length > 128
        || value.trim() !== value || /[\u0000-\u001f\u007f]/.test(value)
      ))
      || receipt.role !== 'agent' || receipt.role !== role
      || typeof receipt.text !== 'string' || !receipt.text.trim() || receipt.text !== text
      || typeof receipt.timestamp !== 'number' || !Number.isFinite(receipt.timestamp) || receipt.timestamp < 0
      || receipt.optimistic
      || (opts?.authorId !== undefined && opts.authorId !== receipt.authorId)
      || (receipt.metadata !== undefined && receipt.metadata !== null
        && (typeof receipt.metadata !== 'object' || Array.isArray(receipt.metadata))))) return;
    const convs = new Map(get().agentConversations);
    const existing = convs.get(agentId) || {
      agentId,
      messages: [],
      unreadCount: 0,
      minimized: false,
    };
    if (receipt && existing.messages.some((message) => (
      message.threadId === receipt.threadId && message.id === receipt.id
    ))) return;
    const msg: AgentProfileMessage = receipt ? { ...receipt } : {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      role,
      text,
      timestamp: Date.now() / 1000,
      // AD-936: fold optional author identity (group replies) into the
      // message; omitted keys keep legacy/1:1 messages byte-identical.
      ...(opts?.authorId ? { authorId: opts.authorId } : {}),
      ...(opts?.callsign ? { callsign: opts.callsign } : {}),
    };
    const isOpen = get().activeProfileAgent === agentId;
    convs.set(agentId, {
      ...existing,
      messages: [...existing.messages.slice(-99), msg],
      unreadCount: (role === 'agent' && !isOpen) ? existing.unreadCount + 1 : existing.unreadCount,
      minimized: existing.minimized,
    });
    set({ agentConversations: convs });
  },
  markAgentRead: (agentId) => {
    const convs = new Map(get().agentConversations);
    const conv = convs.get(agentId);
    if (conv) {
      convs.set(agentId, { ...conv, unreadCount: 0, minimized: false });
      set({ agentConversations: convs });
    }
  },
  setProfilePanelPos: (pos) => set({ profilePanelPos: pos }),
  setChatsPanelPos: (pos) => set({ chatsPanelPos: pos }),
  // AD-791a: chat-thread state actions. ``setThreadForAgent`` is invoked
  // by ProfileChatTab + the inline-callsign handler in CompactApp when a
  // server response carries thread_id. ``hydrateChatThreads`` is called
  // once on store init (or on demand) with the /api/threads payload.
  setThreadForAgent: (agentId, threadId) => set((state) => {
    if (!threadId) return state; // BF-1138 (#2034): an empty id names no thread, so the agent's thread and draft stay
    const threadIdByAgent = new Map(state.threadIdByAgent);
    threadIdByAgent.set(agentId, threadId);
    // BF-1138 (#2034): the first thread of a chat takes the composer draft written before it, unless the thread's own draft
    // has text or attachments. An upload still running reports to the old key, so its count stays there.
    const cold = state.threadIdByAgent.has(agentId) ? undefined : state.composerDrafts.get(`agent:${agentId}`);
    if (!cold || !(cold.text || cold.attachments.length > 0 || cold.error)) return { threadIdByAgent };
    const there = state.composerDrafts.get(`thread:${threadId}`);
    if (there && (there.text || there.attachments.length > 0)) return { threadIdByAgent };
    const composerDrafts = new Map(state.composerDrafts);
    composerDrafts.set(`agent:${agentId}`, { text: '', attachments: [], pendingUploads: cold.pendingUploads, error: null });
    composerDrafts.set(`thread:${threadId}`, { ...cold, pendingUploads: there?.pendingUploads ?? 0 });
    return { threadIdByAgent, composerDrafts };
  }),
  setChatThread: (thread) => {
    const next = new Map(get().chatThreads);
    next.set(thread.id, thread);
    set({ chatThreads: next });
  },
  beginLiveRead: () => liveReadFence.begin(),
  hydrateCrewSession: (parentId, projection, issuedAt) => {
    if (projection.task_id !== parentId) return false;
    const key = `crew:${parentId}`;
    if (issuedAt !== undefined && !liveReadFence.accepts(key, issuedAt)) return false;
    const current = get().crewSessionsByParent.get(parentId);
    if (
      current
      && (
        current.thread_id !== projection.thread_id
        || projection.revision < current.revision
      )
    ) return false;
    const next = new Map(get().crewSessionsByParent);
    next.set(parentId, projection);
    set({ crewSessionsByParent: next });
    if (issuedAt !== undefined) liveReadFence.markApplied(key, issuedAt);
    return true;
  },
  hydrateCrewSessionSummaries: (summaries) => {
    const next = new Map<string, CrewSessionSummaryProjection>();
    for (const [threadId, projection] of Object.entries(summaries)) {
      if (projection.thread_id === threadId) next.set(threadId, projection);
    }
    set({ crewSessionSummariesByThread: next });
  },
  hydrateRoomSummaries: (summaries, issuedAt) => {
    const keepsLive = (threadId: string): boolean => (
      issuedAt !== undefined && !liveReadFence.accepts(`room:${threadId}`, issuedAt)
    );
    const current = get();
    const next = new Map<string, RoomSummary>();
    const sessionNext = new Map<string, CrewSessionSummaryProjection>();
    const decided = new Set<string>();
    for (const [threadId, summary] of Object.entries(summaries)) {
      if (keepsLive(threadId)) continue;
      decided.add(threadId);
      if (isLiveRoomSummary(summary)) {
        next.set(threadId, summary);
        if ('session' in summary) sessionNext.set(threadId, summary.session);
      }
    }
    if (issuedAt !== undefined) {
      // Rooms the response omits are still dropped, unless the stream wrote them after this read was issued.
      for (const [threadId, summary] of current.roomSummariesByThread) {
        if (keepsLive(threadId)) next.set(threadId, summary);
        else decided.add(threadId);
      }
      for (const [threadId, session] of current.crewSessionSummariesByThread) {
        if (keepsLive(threadId)) sessionNext.set(threadId, session);
        else decided.add(threadId);
      }
    }
    set({
      roomSummariesByThread: next,
      crewSessionSummariesByThread: sessionNext,
    });
    if (issuedAt !== undefined) {
      for (const threadId of decided) liveReadFence.markApplied(`room:${threadId}`, issuedAt);
    }
  },
  claimLiveCrewOwner: (parentId) => {
    const claim = Symbol('liveCrewOwner');
    liveCrewOwnerClaim = claim;
    if (parentId) set({ liveCrewOwnerParentId: parentId });
    return claim;
  },
  releaseLiveCrewOwner: (parentId, claim) => {
    if (
      liveCrewOwnerClaim === claim
      && get().liveCrewOwnerParentId === parentId
    ) {
      liveCrewOwnerClaim = null;
      set({ liveCrewOwnerParentId: null });
    }
  },
  claimLiveRailOwner: (owner) => {
    const claim = Symbol('liveRailOwner');
    liveRailOwnerClaim = claim;
    if (owner.threadId && owner.parentId) set({ liveRailOwner: owner });
    return claim;
  },
  releaseLiveRailOwner: (owner, claim) => {
    const current = get().liveRailOwner;
    if (
      liveRailOwnerClaim === claim
      &&
      current?.threadId === owner.threadId
      && current.parentId === owner.parentId
    ) {
      liveRailOwnerClaim = null;
      set({ liveRailOwner: null });
    }
  },
  // Canonical arrivals survive in-flight snapshots; legacy mirrors and transient rows do not.
  setThreadMessages: (threadId, msgs, baseline) => {
    if (typeof threadId !== 'string' || !threadId.trim() || !Array.isArray(msgs)
      || (baseline !== undefined && !Array.isArray(baseline))) return;
    const existing = get().threadMessages.get(threadId) ?? [];
    const accepted = baseline === undefined ? [] : existing.filter(
      (message) => message.threadId === threadId && !message.id.startsWith('transient:')
        && !baseline.includes(message),
    );
    const byId = new Map(msgs.filter((message) => message && message.id
      && (!message.threadId || message.threadId === threadId)
      && typeof message.text === 'string' && Number.isFinite(message.timestamp)
      && message.timestamp >= 0 && ['user', 'agent', 'system'].includes(message.role))
      .map((message) => [message.id, message]));
    for (const message of accepted) {
      if (!byId.has(message.id)) byId.set(message.id, message);
    }
    const canonicalTokens = new Set([...byId.values()].filter((message) => (
      !message.optimistic && message.threadId === threadId
      && message.role === 'user' && message.authorId === 'captain'
      && typeof message.metadata?.client_message_id === 'string'
      && message.metadata.client_message_id.trim().length > 0
    )).map((message) => message.metadata!.client_message_id));
    const messages = [...byId.values()].filter((message) => !(
      message.optimistic && message.threadId === threadId
      && message.role === 'user' && message.authorId === 'captain'
      && canonicalTokens.has(message.metadata?.client_message_id)
    )).sort((left, right) => left.timestamp - right.timestamp).slice(-200);
    const next = new Map(get().threadMessages);
    next.set(threadId, messages);
    set({ threadMessages: next });
  },
  // AD-938: append one message to a thread's display transcript (send-reconcile),
  // capped to the last 200 (mirrors addAgentMessage's slice idiom, larger window).
  appendThreadMessage: (threadId, msg) => {
    const next = new Map(get().threadMessages);
    const existing = next.get(threadId) ?? [];
    next.set(threadId, [...existing.slice(-199), msg]);
    set({ threadMessages: next });
  },
  reconcileThreadMessage: (threadId: string, msg: AgentProfileMessage): boolean => {
    if (typeof threadId !== 'string' || !threadId.trim() || !msg
      || typeof msg.id !== 'string' || !msg.id.trim() || msg.threadId !== threadId
      || typeof msg.text !== 'string' || !msg.text.trim()
      || !Number.isFinite(msg.timestamp) || msg.timestamp < 0
      || !['user', 'agent', 'system'].includes(msg.role)
      || (msg.role === 'agent' && (typeof msg.authorId !== 'string' || !msg.authorId.trim()))) return false;
    const existing = get().threadMessages.get(threadId) ?? [];
    const alreadyPresent = existing.some((message) => message.id === msg.id);
    get().setThreadMessages(threadId, [...existing, msg]);
    const messages = get().threadMessages.get(threadId) ?? [];
    return !alreadyPresent && messages.some((message) => message.id === msg.id);
  },
  setActiveThread: (threadId) => set({ activeThreadId: threadId }),
  hydrateChatThreads: (threads) => {
    const next = new Map<string, AD791aChatThreadView>();
    for (const t of threads) next.set(t.id, t);
    set({ chatThreads: next });
  },
  // AD-793 (Wave 196): projects slice actions. Mirror the chatThreads
  // Map + hydrate + per-entry update pattern.
  hydrateProjects: (projects) => {
    const next = new Map<string, ProjectView>();
    for (const p of projects) next.set(p.id, p);
    set({ projects: next });
  },
  setProject: (project) => {
    const next = new Map(get().projects);
    next.set(project.id, project);
    set({ projects: next });
  },
  removeProject: (projectId) => {
    const next = new Map(get().projects);
    next.delete(projectId);
    set({ projects: next });
  },
  // AD-797 (Wave 197): artifact actions.
  hydrateArtifacts: (threadId, list) => {
    const next = new Map(get().artifactsByThread);
    next.set(threadId, list);
    set({ artifactsByThread: next });
  },
  selectArtifact: (artifactId) => set({ selectedArtifactId: artifactId }),
  setArtifactDrawerCollapsed: (collapsed) => {
    try {
      localStorage.setItem('probos.artifactDrawer.collapsed', collapsed ? '1' : '0');
    } catch {
      // honest-degrade — storage may be unavailable in some browsers/tests.
    }
    set({ artifactDrawerCollapsed: collapsed });
  },
  // Ward Room HXI actions (AD-407c)
  openWardRoom: async (channelId?: string) => {
    set({ wardRoomOpen: true });
    // Ensure channels are loaded (fallback read if snapshot hasn't arrived). BF-1177 (#2034 F425): a failed read is kept
    // beside the list, and the channel list says so.
    if (get().wardRoomChannels.length === 0) {
      const read = _channelListReads.next();
      set({ wardRoomChannelsRead: readingList(get().wardRoomChannelsRead, 'channels') });
      const outcome = await readChannels();
      if (_channelListReads.counts(read, typeof outcome === 'string')) {
        const wardRoomChannelsRead = settledList(get().wardRoomChannelsRead, outcome);
        if (typeof outcome !== 'string') set({ wardRoomChannels: outcome, wardRoomChannelsRead });
        // A failure is not kept over channels that an older read brought while this one ran: Retry would then read nothing.
        else if (get().wardRoomChannels.length === 0) set({ wardRoomChannelsRead });
      }
    }
    if (channelId) {
      get().selectWardRoomChannel(channelId);
    } else {
      // From the store and not from this read: a snapshot can have brought the channels while it ran.
      const [first] = get().wardRoomChannels;
      if (first && !get().wardRoomActiveChannel) get().selectWardRoomChannel(first.id);
    }
    get().refreshWardRoomUnread();
  },
  // BF-1177: Retry of the channel list's line. The opening once more: the channels, a first channel if none is chosen, the counts.
  rereadWardRoomChannels: () => get().openWardRoom(),
  closeWardRoom: () => set({ wardRoomOpen: false }),
  selectWardRoomChannel: async (channelId: string) => {
    // AD-613: a list read less than 30 s ago is used as it is.
    const cached = get()._wardRoomThreadCache.get(channelId);
    const fresh = cached && Date.now() - cached.fetchedAt < 30_000 ? cached : null;
    const moved = get().wardRoomActiveChannel !== channelId;
    set({
      wardRoomActiveChannel: channelId, wardRoomActiveThread: null, wardRoomThreadDetail: null,
      // BF-1151 (#2034 F388): the list on screen belongs to the channel he leaves. In the channel he is already in, the rows
      // and a line about a failed read stay.
      ...(moved ? {
        wardRoomThreads: fresh?.threads ?? [],
        wardRoomThreadsRead: fresh ? takenList(channelId, fresh.threads, fresh.fetchedAt) : idleResource<WardRoomThread[]>(channelId),
      } : {}),
    });
    if (!fresh) await get().refreshWardRoomThreads();
  },
  selectWardRoomThread: async (threadId: string) => {
    set({ wardRoomActiveThread: threadId });
    await get().rereadWardRoomThread(threadId);
  },
  // BF-1142 (#2034 F278): reads the open thread again. It opens nothing.
  rereadWardRoomThread: async (threadId: string) => {
    if (get().wardRoomActiveThread !== threadId) return; // he has left it: it is not read
    const read = ++_wardRoomReadsAsked;
    set({ wardRoomThreadReadFailed: false }); // the newest read is now this one, and it has not failed
    let data: { thread?: WardRoomThread; posts?: WardRoomPost[] } | null = null;
    try {
      const resp = await fetch(`/api/wardroom/threads/${threadId}`);
      if (resp.ok) data = await resp.json();
    } catch { /* the thread view says that it could not be read */ }
    if (get().wardRoomActiveThread !== threadId) return; // he left it while it was read
    const thread = data?.thread;
    if (!thread) {
      // An older read can answer after this one, so only the newest says that it failed.
      if (read === _wardRoomReadsAsked) set({ wardRoomThreadReadFailed: true });
      return;
    }
    // Two reads of one thread can answer out of order: an answer older than one he was shown is dropped, also when another
    // thread was on screen since.
    if (read < (_wardRoomReadsShown.get(threadId) ?? 0)) return;
    _wardRoomReadsShown.set(threadId, read);
    set({ wardRoomThreadDetail: { thread, posts: data?.posts ?? [] }, wardRoomThreadReadFailed: false });
  },
  closeWardRoomThread: () => set({ wardRoomActiveThread: null, wardRoomThreadDetail: null }),
  refreshWardRoomThreads: async () => {
    const channelId = get().wardRoomActiveChannel;
    if (!channelId) return;
    const read = _threadListReads.next();
    set({ wardRoomThreadsRead: readingList(get().wardRoomThreadsRead, channelId) });
    const outcome = await readThreads(`/api/wardroom/channels/${channelId}/threads?limit=50&sort=recent`);
    if (get().wardRoomActiveChannel !== channelId) return; // BF-1151: he left it while it was read
    if (!_threadListReads.counts(read, typeof outcome === 'string')) return;
    const wardRoomThreadsRead = settledList(get().wardRoomThreadsRead, outcome);
    if (typeof outcome === 'string') {
      set({ wardRoomThreadsRead }); // the rows read before stay (S1a-D4)
      return;
    }
    // AD-613: Update cache for current channel
    const cache = new Map(get()._wardRoomThreadCache);
    cache.set(channelId, { threads: outcome, fetchedAt: Date.now() });
    set({ wardRoomThreads: outcome, wardRoomThreadsRead, _wardRoomThreadCache: cache });
  },
  refreshWardRoomUnread: async () => {
    const read = _unreadReads.next();
    set({ wardRoomUnreadRead: readingList(get().wardRoomUnreadRead, 'unread') });
    const outcome = await readUnreadCounts();
    if (!_unreadReads.counts(read, typeof outcome === 'string')) return;
    set({
      wardRoomUnreadRead: settledList(get().wardRoomUnreadRead, outcome),
      ...(typeof outcome === 'string' ? {} : { wardRoomUnread: Object.fromEntries(outcome) }),
    });
  },
  setWardRoomView: (view: 'channels' | 'dms' | 'dm-detail') => set({ wardRoomView: view }),
  setWardRoomDmPending: (pending: import('./types').WardRoomDmPending | null) => set({ wardRoomDmPending: pending }),
  // AD-837: display-mode + window geometry, persisted through to localStorage.
  setWardRoomDisplayMode: (mode: WardRoomDisplayMode) => {
    persistWardRoomMode(mode);
    set({ wardRoomDisplayMode: mode });
  },
  setWardRoomWindowRect: (rect: WardRoomWindowRect) => {
    persistWardRoomRect(rect);
    set({ wardRoomWindowRect: rect });
  },
  // AD-896: Crew Personnel Console (Ship's Office) window controls.
  openPersonnelConsole: (agentId?: string) => set({
    personnelConsoleOpen: true,
    personnelConsoleAgentId: typeof agentId === 'string' && agentId !== '' ? agentId : null,
  }),
  clearPersonnelPreselect: () => set({ personnelConsoleAgentId: null }),
  closePersonnelConsole: () => set({ personnelConsoleOpen: false }),
  setPersonnelDisplayMode: (mode: WardRoomDisplayMode) => {
    persistPersonnelMode(mode);
    set({ personnelDisplayMode: mode });
  },
  setPersonnelWindowRect: (rect: WardRoomWindowRect) => {
    persistPersonnelRect(rect);
    set({ personnelWindowRect: rect });
  },
  selectDmChannel: async (channelId: string) => {
    const read = get().selectWardRoomChannel(channelId);
    set({ wardRoomView: 'dm-detail' as const }); // BF-1151: at once, not after the read
    await read;
  },
  refreshWardRoomDmChannels: async () => {
    const read = _dmListReads.next();
    set({ wardRoomDmRead: readingList(get().wardRoomDmRead, 'dms') });
    const outcome = await readDmChannels();
    if (!_dmListReads.counts(read, typeof outcome === 'string')) return;
    set({
      wardRoomDmRead: settledList(get().wardRoomDmRead, outcome),
      ...(typeof outcome === 'string' ? {} : { wardRoomDmChannels: outcome }),
    });
  },
  /* Shared approval reads settle independently so a hung queue cannot block
   * its peer. approvalPolling owns scheduling; the store owns per-queue generations,
   * cancellation and BF-723 tombstones. Failure metadata and retained detail
   * are reconciled together, including when both queues fail. */
  recordApprovalDecision: (queue, id) => {
    const key = approvalKey(queue, id);
    const decided = new Set(get().decidedApprovals);
    decided.add(key);
    set({
      decidedApprovals: decided,
      /* Drop it here rather than waiting for the refresh, so the badge falls
       * the moment the Captain decides even if the next GET never lands. */
      pendingApprovals: get().pendingApprovals.filter(
        (a) => approvalKey(a.queue, a.id) !== key,
      ),
      approvalResources: {
        ...get().approvalResources,
        [queue]: {
          ...get().approvalResources[queue],
          data: get().approvalResources[queue].data === null ? null : {
            requests: get().approvalResources[queue].data!.requests.filter(row => row.id !== id),
          },
        },
      },
    });
  },
  capabilityDecisionRevision: 0,
  capabilityApprovalEpoch: 0,
  capabilityDecidingIds: new Set<string>(),
  capabilityDecisionFeedback: new Map<string, CapabilityDecisionFeedback>(),
  decideCapabilityRequest: async (displayed, intent) => {
    const settingsConfig = (): unknown => {
      const settings = useSettingsStore.getState();
      return settings.loaded && !settings.loading ? settings.snapshot?.config : null;
    };
    capabilityDecisionBody(displayed, intent, settingsConfig());
    const expected = structuredClone(displayed);
    const selected = structuredClone(intent);
    const initial = get();
    const key = approvalKey('capability', expected.id);
    const ready = (resource: ResourceState<ApprovalPayload>): boolean =>
      (resource.status === 'ready' || resource.status === 'empty') && !resource.stale && !resource.refreshing;
    if (initial.decidedApprovals.has(key)) throw new Error('Capability request is no longer actionable.');
    if (initial.capabilityDecidingIds.has(expected.id)) throw new Error('Capability decision is already in progress; wait for its result.');
    if (!ready(initial.approvalResources.capability)) throw new Error('Capability request state is unknown or stale; refresh before deciding.');
    const inspected = initial.approvalResources.capability.data?.requests
      .filter(isCapabilityRequestView).find(row => row.id === expected.id);
    if (!inspected) throw new Error('Capability request is no longer actionable.');
    if (!sameCapabilityRequest(expected, inspected)) throw new Error('Capability request changed; review the current request before deciding.');
    set({ capabilityDecidingIds: new Set(initial.capabilityDecidingIds).add(expected.id) });
    try {
      const generation = initial.approvalIssuedSeq.capability;
      await get().refreshPendingApprovals({ queues: ['capability'] });
      const fresh = get();
      if (!ready(fresh.approvalResources.capability)
        || fresh.approvalAppliedSeq.capability <= generation
        || fresh.approvalAppliedSeq.capability !== fresh.approvalIssuedSeq.capability) {
        throw new Error('Capability request state was not confirmed by a fresh read; refresh before deciding.');
      }
      const current = fresh.approvalResources.capability.data?.requests
        .filter(isCapabilityRequestView).find(row => row.id === expected.id);
      if (fresh.decidedApprovals.has(key) || !current) throw new Error('Capability request is no longer actionable.');
      if (!sameCapabilityRequest(expected, current)) throw new Error('Capability request changed; review the current request before deciding.');
      const body = capabilityDecisionBody(expected, selected, settingsConfig());
      let response: Response;
      try {
        // No lifecycle signal: switching surfaces must not cancel a submitted decision.
        response = await fetch(`/api/capability-requests/${encodeURIComponent(expected.id)}/decide`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
        });
      } catch {
        await get().refreshPendingApprovals({ queues: ['capability'] });
        throw new Error('Decision response was not received; request state has been refreshed. No automatic retry was sent.');
      }
      if (!response.ok) {
        await get().refreshPendingApprovals({ queues: ['capability'] });
        if (response.status === 400 || response.status === 404) throw new Error('Capability request is no longer actionable; its state has been refreshed.');
        throw new Error(`decision failed (${response.status}); request state has been refreshed.`);
      }
      let outcome: CapabilityDecisionOutcome;
      try {
        outcome = parseCapabilityDecision(await response.json(), expected, body.approve, body.standing_ttl_hours);
      } catch (error) {
        await get().refreshPendingApprovals({ queues: ['capability'] });
        throw error;
      }
      get().recordCapabilityDecision(outcome, body.grant_standing === true);
      return outcome;
    } finally {
      set(state => {
        const remaining = new Set(state.capabilityDecidingIds);
        remaining.delete(expected.id);
        return { capabilityDecidingIds: remaining };
      });
    }
  },
  recordCapabilityDecision: (outcome, standingRequested = false) => {
    set(state => {
      const result = applyCapabilityDecision(
        state.approvalResources.capability, state.decidedApprovals, outcome,
      );
      const feedback = new Map(state.capabilityDecisionFeedback);
      feedback.delete(outcome.request.id);
      feedback.set(outcome.request.id, { outcome, standingRequested });
      while (feedback.size > 32) feedback.delete(feedback.keys().next().value!);
      return {
        capabilityDecisionFeedback: feedback,
        capabilityDecisionRevision: state.capabilityDecisionRevision + 1,
        decidedApprovals: result.tombstones,
        approvalResources: { ...state.approvalResources, capability: result.resource },
        pendingApprovals: [
          ...state.pendingApprovals.filter(row => row.queue !== 'capability'),
          ...approvalRows('capability', result.resource),
        ].sort((first, second) => second.created_at - first.created_at),
      };
    });
  },
  cancelPendingApprovals: (queues = ['capability', 'skill']) => {
    for (const queue of queues) get().approvalControllers[queue]?.abort();
  },
  refreshPendingApprovals: async (options = {}) => {
    if (options.signal?.aborted) return;
    await Promise.all((options.queues ?? ['capability', 'skill'] as ApprovalQueue[]).map(async queue => {
      const current = get();
      const startedAt = Date.now();
      const scheduledPoll = current.approvalPoll[queue];
      const previousPoll = options.automatic ? scheduledPoll
        : { failures: 0, failedAt: null, nextAt: null };
      if (options.automatic && (current.approvalControllers[queue]
        || previousPoll.nextAt === null || previousPoll.nextAt > startedAt)) return;
      current.approvalControllers[queue]?.abort();
      const controller = new AbortController();
      const cancel = (): void => controller.abort();
      options.signal?.addEventListener('abort', cancel, { once: true });
      const ticket = current.approvalRequestSeq + 1;
      const previous = current.approvalResources[queue];
      set(state => ({
        approvalRequestSeq: ticket,
        approvalIssuedSeq: { ...state.approvalIssuedSeq, [queue]: ticket },
        approvalControllers: { ...state.approvalControllers, [queue]: controller },
        approvalResources: { ...state.approvalResources, [queue]: loadingResource(previous, queue) },
        approvalPoll: { ...state.approvalPoll, [queue]: { ...previousPoll, nextAt: null } },
      }));
      try {
        const outcome = await requestResource(queue === 'skill'
          ? '/api/skill-requests?status=pending' : '/api/capability-requests/actionable',
          previous, (value): value is ApprovalPayload => isApprovalPayload(queue, value),
          value => value.requests.length === 0, controller.signal);
        if (!outcome || controller.signal.aborted || get().approvalIssuedSeq[queue] !== ticket) return;
        set(state => {
          const authoritative = outcome.status === 'ready' || outcome.status === 'empty';
          const capability = queue === 'capability' ? reconcileCapabilityRead(
            outcome, state.approvalResources.capability, state.decidedApprovals,
            state.capabilityDecisionRevision !== current.capabilityDecisionRevision,
          ) : null;
          const decided = capability?.tombstones ?? new Set(state.decidedApprovals);
          if (authoritative && queue === 'skill') {
            const reported = new Set(outcome.data!.requests.map(row => approvalKey(queue, row.id)));
            for (const key of decided) {
              if (key.startsWith(approvalKey(queue, '')) && !reported.has(key)) decided.delete(key);
            }
          }
          const resource = capability?.resource ?? {
            ...outcome,
            data: outcome.data === null ? null : {
              requests: outcome.data.requests.filter(row => !state.decidedApprovals.has(approvalKey(queue, row.id))),
            },
          };
          const rows = approvalRows(queue, resource);
          return {
            approvalResources: { ...state.approvalResources, [queue]: resource },
            approvalPoll: { ...state.approvalPoll, [queue]: nextResourcePoll(previousPoll, outcome.status, startedAt) },
            approvalAppliedSeq: { ...state.approvalAppliedSeq, [queue]: ticket },
            decidedApprovals: decided,
            pendingApprovals: [...state.pendingApprovals.filter(row => row.queue !== queue), ...rows]
              .filter(row => !state.decidedApprovals.has(approvalKey(row.queue, row.id)))
              .sort((first, second) => second.created_at - first.created_at),
          };
        });
        if (outcome.status === 'unavailable' || outcome.status === 'failed') {
          console.warn(`Approval ${queue} queue read failed; retaining last-known rows and bounding retries`);
        }
      } finally {
        options.signal?.removeEventListener('abort', cancel);
        if (get().approvalControllers[queue] === controller) {
          set(state => ({
            approvalControllers: { ...state.approvalControllers, [queue]: null },
            ...(controller.signal.aborted ? {
              approvalResources: { ...state.approvalResources, [queue]: {
                ...state.approvalResources[queue],
                status: previous.status === 'loading' ? previous.lastSuccess ?? 'idle' : previous.status,
                refreshing: false,
              } },
              approvalPoll: { ...state.approvalPoll, [queue]: scheduledPoll.nextAt === null && current.approvalControllers[queue]
                ? { ...scheduledPoll, nextAt: Date.now() + 10_000 } : scheduledPoll },
            } : {}),
          }));
        }
      }
    }));
  },
  refreshCommunicationsSettings: async () => {
    const before = get().communicationsSettings;
    const read = await readCommunicationsSettings();
    // BF-1123: the settings were set while this read ran, so its answer may be older than they are.
    if (get().communicationsSettings !== before) return get().refreshCommunicationsSettings();
    set(typeof read === 'string'
      ? { communicationsReadNote: read }
      : { communicationsSettings: read, communicationsReadNote: null });
  },
  // BF-1123 (#2034 F39): one request at a time for each setting. When it is answered, the rank chosen last is sent, unless
  // the answer was for that rank.
  updateCommunicationsSettings: async (setting, rank) => {
    const put = (change: RankChange) =>
      set({ communicationsRankChanges: { ...get().communicationsRankChanges, [setting]: change } });
    const running = get().communicationsRankChanges[setting].asked !== null;
    put({ asked: rank, note: null });
    if (running) return; // the running change's loop reads the rank chosen last
    let note: string | null = null;
    let next: string | null = rank;
    while (next !== null) {
      const sent: string = next;
      note = await sendRankChange(setting, sent);
      if (note === null) set({ communicationsSettings: { ...get().communicationsSettings, [setting]: sent } });
      const { asked } = get().communicationsRankChanges[setting];
      next = asked === sent ? null : asked;
    }
    put({ asked: null, note });
  },
  refreshScheduledTasks: async () => {
    try {
      const res = await fetch('/api/scheduled-tasks?status=pending');
      const data = await res.json();
      set({ scheduledTasks: data.tasks || [] });
    } catch { /* fail silently */ }
  },
  applyWorkItemRecords: (records) => {
    if (records.length === 0) return;
    const next = [...(get().workItems ?? [])];
    for (const record of records) {
      const index = next.findIndex(item => item.id === record.id);
      if (index >= 0) next[index] = record;
      else next.push(record);
    }
    set({ workItems: next });
  },
  removeWorkItems: (ids) => {
    const drop = new Set(ids);
    const current = get().workItems;
    if (!current?.some(item => drop.has(item.id))) return;
    set({ workItems: current.filter(item => !drop.has(item.id)) });
  },
  setWorkItemReadState: (key, state) => {
    const current = get().workItemReadStates;
    if (state === null) {
      if (!current.has(key)) return;
      const next = new Map(current);
      next.delete(key);
      set({ workItemReadStates: next });
    } else if (current.get(key) !== state) {
      set({ workItemReadStates: boundedMapSet(current, key, state) });
    }
  },
  moveWorkItem: (itemId, newStatus) => changeWorkItem(itemId, newStatus),
  confirmWorkItemValueContext: async (itemId: string) => {
    try {
      const resp = await fetch(`/api/work-items/${encodeURIComponent(itemId)}/value-context/confirm`, { method: 'POST' });
      if (!resp.ok) {
        let detail = `Confirmation failed (${resp.status})`;
        try {
          const body = await resp.json();
          if (typeof body?.detail === 'string') detail = body.detail;
        } catch { /* keep the status text */ }
        return { ok: false, error: detail };
      }
      const data = await resp.json();
      if (data?.work_item) get().applyWorkItemRecords([data.work_item as WorkItemView]);
      workItemReconciler.invalidate(itemId);
      return { ok: true };
    } catch (e) {
      console.error('Failed to confirm work item value context:', e);
      return { ok: false, error: 'Confirmation request failed' };
    }
  },
  createWorkItem: (item) => postWorkItem('/api/work-items', item),
  // AD-498: Work type and template actions
  fetchWorkTypes: async () => {
    const read = ++_workTypeReadsAsked;
    try {
      const resp = await fetch('/api/work-types');
      if (!resp.ok) return;
      const data = await resp.json();
      // BF-1149: an answer without a list is a failed read, not a vessel that knows no type. Two reads can answer out of
      // order: an answer older than the one last taken is dropped.
      if (!Array.isArray(data.work_types) || read < _workTypeReadTaken) return;
      _workTypeReadTaken = read;
      set({ workTypeDefinitions: data.work_types });
    } catch (e) {
      console.error('Failed to fetch work types:', e);
    }
  },
  fetchWorkTemplates: async () => {
    try {
      const resp = await fetch('/api/templates');
      if (!resp.ok) return;
      const data = await resp.json();
      set({ workTemplates: data.templates || [] });
    } catch (e) {
      console.error('Failed to fetch templates:', e);
    }
  },
  createFromTemplate: (templateId, variables, overrides) => postWorkItem(
    `/api/work-items/from-template/${templateId}`, { variables: variables || {}, overrides: overrides || {} },
  ),
  setShowIntro: (v) => set({ showIntro: v }),
  setShowLegend: (v) => set({ showLegend: v }),
  setShowHistory: (v) => set({ showHistory: v }),
  setPinnedResponse: (v) => set({ pinnedResponse: v }),
  setResponseText: (text) => set({ responseText: text }),
  setResponseVisible: (v) => set({ responseVisible: v }),
  setProcessing: (v) => set({ processing: v }),
  incPendingRequests: () => set((s) => ({ pendingRequests: s.pendingRequests + 1 })),
  decPendingRequests: () => set((s) => ({ pendingRequests: Math.max(0, s.pendingRequests - 1) })),
  triggerInput: (char) => set({ pendingChar: char }),
  consumePendingChar: () => {
    const char = get().pendingChar;
    set({ pendingChar: '' });
    return char;
  },
  setChatDraft: (agentId, text) =>
    set((s) => ({ chatDrafts: { ...s.chatDrafts, [agentId]: text } })),
  consumeChatDraft: (agentId) => {
    const text = get().chatDrafts[agentId] ?? '';
    if (text) {
      set((s) => {
        const next = { ...s.chatDrafts };
        delete next[agentId];
        return { chatDrafts: next };
      });
    }
    return text;
  },
  setSoundEnabled: (v) => {
    set({ soundEnabled: v });
    localStorage.setItem('hxi_sound_enabled', v ? '1' : '0');
    if (v && !soundEngine.initialized) soundEngine.init();
    soundEngine.setMuted(!v);
  },
  setVoiceEnabled: (v) => {
    set({ voiceEnabled: v });
    localStorage.setItem('hxi_voice_enabled', v ? '1' : '0');
  },
  // AD-949: call-scoped mute. No localStorage in v1 — the default-ON store
  // value makes a fresh call audible; persisting the preference is AD-949a.
  setCallAudioEnabled: (v) => {
    set({ callAudioEnabled: v });
  },
  // AD-984a: show/hide the meeting transcript (session-scoped, no localStorage).
  setMeetingChatVisible: (v) => {
    set({ meetingChatVisible: v });
  },
  // AD-952: set/clear the typing agent (progressive group-reply reveal).
  setTypingAgent: (t) => {
    set({ typingAgent: t });
  },
  setWakeWordEnabled: (v) => {
    set({ wakeWordEnabled: v });
    try {
      localStorage.setItem('hxi_wake_word_enabled', v ? '1' : '0');
    } catch {
      // Tier-2 log-and-degrade: localStorage may be unavailable in
      // private-browsing or sandboxed contexts; the in-memory toggle
      // still works for the current session.
    }
  },
  setScanLinesEnabled: (v) => {
    set({ scanLinesEnabled: v });
    const s = get();
    localStorage.setItem('hxi_atmosphere_prefs', JSON.stringify({
      scanLinesEnabled: v, chromaticAberrationEnabled: s.chromaticAberrationEnabled,
      dataRainEnabled: s.dataRainEnabled, atmosphereIntensity: s.atmosphereIntensity,
    }));
  },
  setChromaticAberrationEnabled: (v) => {
    set({ chromaticAberrationEnabled: v });
    const s = get();
    localStorage.setItem('hxi_atmosphere_prefs', JSON.stringify({
      scanLinesEnabled: s.scanLinesEnabled, chromaticAberrationEnabled: v,
      dataRainEnabled: s.dataRainEnabled, atmosphereIntensity: s.atmosphereIntensity,
    }));
  },
  setDataRainEnabled: (v) => {
    set({ dataRainEnabled: v });
    const s = get();
    localStorage.setItem('hxi_atmosphere_prefs', JSON.stringify({
      scanLinesEnabled: s.scanLinesEnabled, chromaticAberrationEnabled: s.chromaticAberrationEnabled,
      dataRainEnabled: v, atmosphereIntensity: s.atmosphereIntensity,
    }));
  },
  setAtmosphereIntensity: (v) => {
    const clamped = Math.max(0, Math.min(1, v));
    set({ atmosphereIntensity: clamped });
    const s = get();
    localStorage.setItem('hxi_atmosphere_prefs', JSON.stringify({
      scanLinesEnabled: s.scanLinesEnabled, chromaticAberrationEnabled: s.chromaticAberrationEnabled,
      dataRainEnabled: s.dataRainEnabled, atmosphereIntensity: clamped,
    }));
  },

  // AD-526b: Recreation Game actions
  challengeAgent: async (agentId: string) => {
    if (!agentId.trim() || get().activeGame?.status === 'in_progress') return;
    await submitGameRequest(set, get, 'challenge', { opponent_agent_id: agentId, game_type: 'tictactoe' });
  },

  makeGameMove: async (position: string) => {
    const game = get().activeGame;
    if (!game || game.status !== 'in_progress' || game.currentPlayer !== 'Captain'
      || !game.validMoves.includes(position)) return;
    await submitGameRequest(set, get, 'move', { game_id: game.gameId, position, revision: game.revision });
  },

  retryGame: async () => {
    const game = get().activeGame;
    if (!game || game.status !== 'in_progress' || game.currentPlayer === 'Captain'
      || game.opponentTurnStatus !== 'recoverable') return;
    await submitGameRequest(set, get, 'retry', { game_id: game.gameId, revision: game.revision });
  },

  forfeitGame: async () => {
    const game = get().activeGame;
    if (!game || game.status !== 'in_progress') return;
    await submitGameRequest(set, get, 'forfeit', { game_id: game.gameId, revision: game.revision });
  },

  refreshActiveGame: async () => {
    const initial = get();
    const hydration = initial.gameHydrationGeneration + 1;
    const connection = initial.gameConnectionGeneration;
    const request = initial.gameRequestGeneration;
    const epoch = initial.gameSnapshotEpoch;
    set({ gameHydrationGeneration: hydration, gameSyncing: true });
    const isCurrent = (): boolean => get().gameHydrationGeneration === hydration
      && get().gameConnectionGeneration === connection && get().gameRequestGeneration === request;
    try {
      const response = await fetch('/api/recreation/active');
      if (!isCurrent()) return;
      if (!response.ok) throw new Error('Active game request failed');
      const data: unknown = await response.json();
      if (!isCurrent()) return;
      if (!isLiveRecord(data) || !('game' in data)) throw new Error('Invalid active game response');
      const game = data.game === null ? null : parseGameSnapshot(data.game);
      if (data.game !== null && !game) throw new Error('Invalid active game snapshot');
      if (get().gameSnapshotEpoch !== epoch && (!game || game.gameId !== get().activeGame?.gameId)) return;
      set(state => ({
        ...reconcileGameSnapshot(state, game, 'active'),
        ...(state.gameError === GAME_REFRESH_ERROR ? { gameError: null } : {}),
      }));
    } catch {
      if (isCurrent()) set({ gameError: GAME_REFRESH_ERROR });
    } finally {
      if (get().gameHydrationGeneration === hydration && get().gameConnectionGeneration === connection) {
        set({ gameSyncing: false });
      }
    }
  },

  refreshBuildQueue: async () => {
    const items = await readBuildQueue();
    if (items !== null) set(buildQueueShown(items));
  },

  closeGame: () => {
    if (get().activeGame?.status === 'in_progress') return;
    set(state => ({ activeGame: null, gameError: null, gamePending: null,
      gameChallengeAgentId: null, gameRequestGeneration: state.gameRequestGeneration + 1,
      gameSnapshotEpoch: state.gameSnapshotEpoch + 1 }));
  },

  setGamePanelPos: (pos) => {
    set({ gamePanelPos: pos });
  },

  // Bill System (AD-618d)
  fetchBillDefinitions: async () => {
    try {
      const res = await fetch('/api/bills/definitions');
      if (res.ok) {
        const data = await res.json();
        set({ billDefinitions: data.definitions ?? [] });
      }
    } catch { /* log-and-degrade */ }
  },

  fetchBillInstances: async (status?: string) => {
    try {
      const url = status ? `/api/bills/instances?status=${status}` : '/api/bills/instances';
      const res = await fetch(url);
      if (res.ok) {
        const data = await res.json();
        set({ billInstances: data.instances ?? [] });
      }
    } catch { /* log-and-degrade */ }
  },

  // BF-1211 (#2034 F504): gives the new instance's id, or the text that the bill's card shows, and does not reject. The headers
  // of an OK answer start the list read, before the body is read: a body that hangs does not keep the list back. The list is
  // not awaited: one that fails or hangs does not hold back the answer.
  activateBill: async (billId: string, context?: Record<string, unknown>) => {
    let sending: Promise<Response>;
    try {
      sending = jsonPost('/api/bills/activate', { bill_id: billId, context: context ?? {} });
    } catch {
      return BILL_NOT_SENT; // thrown before the request, as for a `context` that is not JSON
    }
    let response: Response;
    try {
      response = await sending;
    } catch {
      return billActivation({ ok: false, status: null, body: null });
    }
    if (response.ok) void get().fetchBillInstances();
    return billActivation({ ok: response.ok, status: response.status, body: await readJson(response) });
  },

  selectBillInstance: (instanceId: string | null) => {
    set({ billSelectedInstanceId: instanceId });
  },

  addChatMessage: (role, text, meta) => {
    const msg: ChatMessage = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      role,
      text,
      timestamp: Date.now() / 1000,
      ...(meta?.selfModProposal ? { selfModProposal: meta.selfModProposal } : {}),
      ...(meta?.buildProposal ? { buildProposal: meta.buildProposal } : {}),
      ...(meta?.buildFailureReport ? { buildFailureReport: meta.buildFailureReport } : {}),
      ...(meta?.buildReview ? { buildReview: meta.buildReview } : {}),
      ...(meta?.architectProposal ? { architectProposal: meta.architectProposal } : {}),
      ...(meta?.agent_id ? { agent_id: meta.agent_id } : {}),
      ...(meta?.callsign ? { callsign: meta.callsign } : {}),
    };
    set((s) => {
      const updated = [...s.chatHistory.slice(-49), msg];
      try {
        const serializable = updated.map(m => ({
          id: m.id, role: m.role, text: m.text, timestamp: m.timestamp,
        }));
        localStorage.setItem('hxi_chat_history', JSON.stringify(serializable));
      } catch {}
      return { chatHistory: updated };
    });
  },

  clearAnimationEvent: (key) => set({ [key]: null }),

  // BF-720: the only way a dropped frame leaves a trace.
  recordLiveDrop: (gate, eventType, threadId = null, detail = null) => {
    const record: LiveDropRecord = { gate, eventType, threadId, detail };
    if (import.meta.env.DEV) {
      // eslint-disable-next-line no-console
      console.debug(
        '[live-drop] %s dropped %s (thread=%s, detail=%s)',
        gate, eventType, threadId ?? '-', detail ?? '-',
      );
    }
    set((s) => ({
      liveDropCount: s.liveDropCount + 1,
      liveDrops: [...s.liveDrops.slice(-(LIVE_DROP_LOG_LIMIT - 1)), record],
    }));
  },

  handleEvent: (event: WSEvent) => {
    const frame = parseLiveFrame(event);
    if (frame === null) {
      const unparsedType = isLiveRecord(event) && typeof event.type === 'string'
        ? event.type.slice(0, 128)
        : '<unparsed>';
      const toolFrame = isToolProgressType(unparsedType);
      get().recordLiveDrop(
        'frame_shape', unparsedType, liveFrameThreadId(event),
        toolFrame ? 'tool_progress_shape' : null,
      );
      if (toolFrame) {
        set(s => ({ toolProgress: reduceToolProgress(s.toolProgress, { kind: 'loss', malformed: true }) }));
      }
      return;
    }
    const { type, data, generation, sequence } = frame;
    const authority = get();
    if (type === 'state_snapshot') {
      set({
        liveGeneration: generation,
        liveSequence: sequence,
        toolProgress: reduceToolProgress(authority.toolProgress, { kind: 'snapshot', generation }),
        liveRepairEpoch: authority.liveRepairEpoch + 1,
        liveThreadRefresh: null,
        liveArtifactRefresh: null,
        liveTodoRefresh: null,
      });
      workItemReconciler.observeItemEpoch();
    } else {
      if (authority.liveGeneration === null || authority.liveGeneration !== generation) {
        get().recordLiveDrop(
          'generation', type, liveFrameThreadId(event),
          authority.liveGeneration === null ? 'no_authority' : 'generation_changed',
        );
        return;
      }
      if (type === 'resync_required') {
        set({
          liveSequence: Math.max(authority.liveSequence, sequence),
          liveRepairEpoch: authority.liveRepairEpoch + 1,
          toolProgress: reduceToolProgress(authority.toolProgress, { kind: 'loss' }),
        });
        workItemReconciler.observeItemEpoch();
        void get().refreshActiveGame();
        void get().refreshBuildQueue(); // BF-1155: a queue event can be among the lost ones
        return;
      }
      if (sequence <= authority.liveSequence) {
        get().recordLiveDrop('sequence', type, liveFrameThreadId(event), 'replay_or_stale');
        return;
      }
      set({
        liveSequence: sequence,
        ...(['capability_request_filed', 'capability_request_decided', 'capability_request_fulfilled'].includes(type)
          ? { capabilityApprovalEpoch: authority.capabilityApprovalEpoch + 1 } : {}),
        ...(sequence > authority.liveSequence + 1
          ? {
            liveRepairEpoch: authority.liveRepairEpoch + 1,
            toolProgress: reduceToolProgress(authority.toolProgress, { kind: 'loss' }),
          }
          : {}),
      });
      if (sequence > authority.liveSequence + 1) workItemReconciler.observeItemEpoch();
    }

    const observation = parseToolProgress(type, data);
    if (typeof observation !== 'string') {
      const before = get().toolProgress;
      const after = reduceToolProgress(before, { kind: 'observation', generation, observation, now: Date.now() });
      set({ toolProgress: after });
      if (after.malformed !== before.malformed) {
        get().recordLiveDrop('frame_shape', type, observation.threadId, 'tool_progress_identity');
      }
    }

    switch (type) {
      case 'state_snapshot': {
        const snap = data as unknown as StateSnapshot;
        // Fresh boot: clear persisted chat history
        if (snap.fresh_boot) {
          localStorage.removeItem('hxi_chat_history');
        }
        const agentMap = new Map<string, Agent>();
        for (const a of snap.agents) {
          agentMap.set(a.id, {
            id: a.id,
            agentType: a.agent_type,
            callsign: a.callsign || '',  // BF-013
            displayName: a.display_name || '',
            pool: a.pool,
            state: a.state as Agent['state'],
            confidence: a.confidence,
            trust: a.trust,
            tier: a.tier as Agent['tier'],
            isCrew: (a as any).isCrew ?? false,
            position: [0, 0, 0],
          });
        }
        const connections: Connection[] = snap.connections.map((c) => ({
          source: c.source,
          target: c.target,
          relType: c.rel_type,
          weight: c.weight,
        }));
        const pools: PoolInfo[] = snap.pools.map((p) => ({
          name: p.name,
          agentType: p.agent_type,
          size: p.size,
          targetSize: p.target_size,
        }));
        // Build pool→group reverse map for layout clustering (AD-291, AD-296)
        // Prefer the authoritative pool_to_group from the registry (includes pools
        // not managed by ResourcePool, like red_team). Fall back to deriving from
        // pool_groups health status for backward compatibility.
        let poolToGroup: Record<string, string> = {};
        if (snap.pool_to_group) {
          poolToGroup = snap.pool_to_group;
        } else if (snap.pool_groups) {
          for (const [groupName, groupInfo] of Object.entries(snap.pool_groups)) {
            for (const poolName of Object.keys(groupInfo.pools || {})) {
              poolToGroup[poolName] = groupName;
            }
          }
        }
        const layoutResult = computeLayout(agentMap, poolToGroup, snap.pool_groups);
        set({
          agents: layoutResult.agents,
          groupCenters: layoutResult.groupCenters,
          connections,
          pools,
          poolToGroup,
          poolGroups: snap.pool_groups || {},
          systemMode: snap.system_mode as SystemMode,
          tcN: snap.tc_n,
          routingEntropy: snap.routing_entropy,
          ...(snap.fresh_boot ? { chatHistory: [] } : {}),
        });
        // Hydrate agent tasks from snapshot (AD-316)
        if ((data as any).tasks) {
          const tasks = (data as any).tasks as AgentTaskView[];
          const mcTasks: MissionControlTask[] = tasks.map(t => ({
            id: t.id,
            type: t.type as MissionControlTask['type'],
            title: t.title,
            department: t.department,
            status: t.status as MissionControlTask['status'],
            agent_type: t.agent_type,
            agent_id: t.agent_id,
            started_at: t.started_at,
            completed_at: t.completed_at,
            priority: t.priority,
            ad_number: t.ad_number,
            error: t.error,
            metadata: t.metadata,
          }));
          set({
            agentTasks: tasks.length > 0 ? tasks : null,
            missionControlTasks: mcTasks.length > 0 ? mcTasks : null,
          });
        }
        // Hydrate notifications from snapshot (AD-323)
        if ((data as any).notifications) {
          const notifs = (data as any).notifications as NotificationView[];
          set({ notifications: notifs.length > 0 ? notifs : null });
        }
        // Hydrate ward room channels from snapshot (AD-407c)
        if (Array.isArray((data as any).ward_room_channels)) {
          // BF-1177 (#2034 F425): the snapshot's list is newer than every read that still runs, and it takes the line of a
          // failed read down.
          const wardRoomChannels = usableChannels((data as any).ward_room_channels);
          _channelListReads.counts(_channelListReads.next(), false);
          set({ wardRoomChannels, wardRoomChannelsRead: takenList('channels', wardRoomChannels) });
          get().refreshWardRoomUnread();
        }
        // Hydrate assignments from snapshot (AD-408)
        if ((data as any).assignments) {
          set({ assignments: (data as any).assignments as Assignment[] });
        }
        // Hydrate scheduled tasks from snapshot (Phase 25a)
        if ((data as any).scheduled_tasks) {
          set({ scheduledTasks: (data as any).scheduled_tasks });
        }
        // Hydrate workforce from snapshot (AD-497); #1375: work items upsert and never remove.
        if ((data as any).workforce) {
          const wf = (data as any).workforce;
          const hadTemplates = get().workTemplates !== null;
          set({
            workBookings: wf.bookings?.length ? wf.bookings : null,
            bookableResources: wf.resources?.length ? wf.resources : null,
            // BF-1149: the event stream's snapshot carries no work types, so the list that was read stays. A snapshot that
            // carries a list, also an empty one, replaces it.
            ...(Array.isArray(wf.work_types) ? { workTypeDefinitions: wf.work_types } : {}),
            workTemplates: wf.templates?.length ? wf.templates : null,
          });
          // BF-1208 (#2034 F412): the event stream's snapshot carries no templates, and a board or a Work tab that is open reads
          // them only when it mounts. So a list that was held is read again here. Until the answer, a mount still reads.
          if (hadTemplates && get().workTemplates === null) void get().fetchWorkTemplates();
          workItemReconciler.applySnapshotRows(wf.work_items);
        }
        // AD-526b: Rehydrate active game on page refresh
        set(state => ({ gameConnectionGeneration: state.gameConnectionGeneration + 1,
          gameRequestGeneration: state.gameRequestGeneration + 1,
          gamePending: null, gameChallengeAgentId: null }));
        void get().refreshActiveGame();
        void get().refreshBuildQueue(); // BF-1155: the snapshot carries no build queue
        break;
      }

      case 'crew_session_projection': {
        const projection = parseCrewSessionProjection(data);
        if (projection === null) break;
        // #1375: the hub suppresses native child status frames, so even a projection dropped below re-reads P's scope.
        workItemReconciler.frameScopeChanged(projection.parent_id);
        const current = get();
        const cached = current.crewSessionsByParent.get(projection.parent_id);
        if (
          cached
          && (
            cached.thread_id !== projection.thread_id
            || projection.revision < cached.revision
            || (
              projection.revision === cached.revision
              && projection.session.state !== cached.state
            )
          )
        ) break;
        const ownsDetail = current.liveCrewOwnerParentId === projection.parent_id;
        const crewSessionsByParent = ownsDetail
          ? boundedMapSet(
              current.crewSessionsByParent,
              projection.parent_id,
              projection.session,
            )
          : current.crewSessionsByParent;
        const crewSessionSummariesByThread = boundedMapSet(
          current.crewSessionSummariesByThread,
          projection.thread_id,
          projection.room_summary.session,
        );
        const roomSummariesByThread = boundedMapSet(
          current.roomSummariesByThread,
          projection.thread_id,
          projection.room_summary,
        );
        const liveTodoRefresh = (
          current.liveRailOwner?.threadId === projection.thread_id
          && current.liveRailOwner.parentId === projection.parent_id
        ) ? {
          parentId: projection.parent_id,
          requestId: sequence,
        } : current.liveTodoRefresh;
        // Issue #1375 I2: a crew or room read issued before this write must not overwrite it.
        if (ownsDetail) liveReadFence.observe(`crew:${projection.parent_id}`);
        liveReadFence.observe(`room:${projection.thread_id}`);
        set({
          crewSessionsByParent,
          crewSessionSummariesByThread,
          roomSummariesByThread,
          liveTodoRefresh,
        });
        break;
      }

      case 'chat_thread_message_appended': {
        const message = parseChatThreadMessageAppended(data);
        if (message === null) break;
        const current = get();
        const chatThreads = new Map(current.chatThreads);
        const thread = chatThreads.get(message.thread_id);
        if (thread) {
          chatThreads.set(message.thread_id, {
            ...thread,
            last_active_at: Math.max(thread.last_active_at, message.created_at),
          });
        }
        // BF-703: there are TWO shells, and this gate only knew about one.
        //
        // AgentProfilePanel opens a chat through ``openAgentProfile``, which
        // sets ``activeProfileAgent``. CompactApp does not: it reads
        // ``activeThreadId``, derives the agent FROM the thread, and never
        // touches the profile fields. So in CompactApp ``activeProfileAgent``
        // is null, the profile branch below short-circuits to null, and a
        // background message could never match an open transcript.
        //
        // The effect on the reference vessel: a promoted turn's report was
        // persisted, served by the transcript endpoint, emitted, and delivered
        // over the websocket -- and still never appeared, because this
        // comparison had nothing to compare against. Reopening the chat showed
        // it, which is what made it read like a rendering problem rather than a
        // refresh one.
        //
        // Matching EITHER shell is strictly more permissive than before, so the
        // profile path keeps its exact behaviour; a message for a thread that
        // is not open still matches neither and is still ignored.
        const profileThread = current.activeProfileAgent === null
          ? null
          : current.activeProfileThreadId
            ?? current.threadIdByAgent.get(current.activeProfileAgent)
            ?? null;
        const shellThread = current.activeThreadId ?? null;
        const isOpen = message.thread_id === profileThread
          || message.thread_id === shellThread;
        if (!isOpen) {
          // BF-720: expected for a background thread, but this is also gate 4 --
          // the one BF-703 had to widen -- so it must say so out loud.
          get().recordLiveDrop(
            'thread_not_open', type, message.thread_id, 'no_shell_owns_thread',
          );
        }
        set({
          chatThreads,
          ...(isOpen
            ? {
                liveThreadRefresh: {
                  threadId: message.thread_id,
                  requestId: message.message_id,
                },
              }
            : {}),
        });
        break;
      }

      case 'artifact_version_added': {
        const artifact = parseArtifactVersionAdded(data);
        if (artifact === null) break;
        const owner = get().liveRailOwner;
        if (owner?.threadId === artifact.thread_id) {
          set({
            liveArtifactRefresh: {
              threadId: artifact.thread_id,
              requestId: artifact.artifact_id,
            },
          });
        }
        break;
      }

      case 'agent_state': {
        const d = data as unknown as AgentStateEvent;
        set((s) => {
          const agents = new Map(s.agents);
          const existing = agents.get(d.agent_id);
          if (existing) {
            agents.set(d.agent_id, {
              ...existing,
              state: d.state as Agent['state'],
              confidence: d.confidence,
              trust: d.trust,
            });
          } else {
            // New agent — self-mod bloom!
            const agentType = d.pool.startsWith('designed_') ? d.pool.slice(9) : d.pool;
            const newAgent: Agent = {
              id: d.agent_id,
              agentType,
              callsign: '',
              displayName: '',
              pool: d.pool,
              state: d.state as Agent['state'],
              confidence: d.confidence,
              trust: d.trust,
              tier: 'domain',
              isCrew: false,
              position: [0, 0, 0],
              createdAt: Date.now(),
            };
            agents.set(d.agent_id, newAgent);
          }
          const result = computeLayout(agents, s.poolToGroup, s.poolGroups);
          return { agents: result.agents, groupCenters: result.groupCenters };
        });
        break;
      }

      case 'trust_update': {
        const d = data as unknown as TrustUpdateEvent;
        soundEngine.playTrustPing(d.new_score > (d as any).old_score);
        set((s) => {
          const agents = new Map(s.agents);
          const agent = agents.get(d.agent_id);
          if (agent) {
            agents.set(d.agent_id, { ...agent, trust: d.new_score });
          }
          return { agents };
        });
        break;
      }

      case 'hebbian_update': {
        const d = data as unknown as HebbianUpdateEvent;
        set((s) => {
          const connections = [...s.connections];
          const idx = connections.findIndex(
            (c) => c.source === d.source && c.target === d.target
          );
          if (idx >= 0) {
            connections[idx] = { ...connections[idx], weight: d.weight };
          } else {
            connections.push({
              source: d.source,
              target: d.target,
              relType: d.rel_type,
              weight: d.weight,
            });
          }
          return { connections };
        });
        break;
      }

      case 'consensus': {
        const d = data as unknown as ConsensusEvent;
        soundEngine.playConsensus();
        set({ pendingConsensusFlash: d });
        break;
      }

      case 'system_mode': {
        const d = data as unknown as SystemModeEvent;
        const prev = get().systemMode;
        if (d.mode === 'dreaming' && prev !== 'dreaming') soundEngine.playDreamEnter();
        if (d.mode !== 'dreaming' && prev === 'dreaming') soundEngine.playDreamExit();
        set({ systemMode: d.mode });
        break;
      }

      case 'node_start': {
        soundEngine.playIntentRouting();
        set((s) => {
          const target = data.agent_id as string | undefined;
          const source = data.intent as string | undefined;
          const updates: Partial<typeof s> = {};

          if (target && source) {
            updates.pendingRoutingPulse = { source, target };

            // Flash the target agent
            const agents = new Map(s.agents);
            const agent = agents.get(target);
            if (agent) {
              agents.set(target, { ...agent, activatedAt: Date.now() });
              updates.agents = agents;
            }
          }
          return updates;
        });
        // Also update DAG node status
        set((s) => {
          if (!s.activeDag) return {};
          const nodeId = data.node_id as string;
          return {
            activeDag: s.activeDag.map((n) =>
              n.id === nodeId ? { ...n, status: 'running' as const } : n
            ),
          };
        });
        break;
      }

      case 'node_complete': {
        set((s) => {
          if (!s.activeDag) return {};
          const nodeId = data.node_id as string;
          return {
            activeDag: s.activeDag.map((n) =>
              n.id === nodeId ? { ...n, status: 'completed' as const } : n
            ),
          };
        });
        break;
      }

      case 'node_failed': {
        soundEngine.playError();
        set((s) => {
          if (!s.activeDag) return {};
          const nodeId = data.node_id as string;
          return {
            activeDag: s.activeDag.map((n) =>
              n.id === nodeId ? { ...n, status: 'failed' as const } : n
            ),
          };
        });
        break;
      }

      case 'decompose_complete': {
        const dag = data.dag as { nodes?: Array<{ id: string; intent: string; params?: Record<string, unknown>; depends_on?: string[] }> } | undefined;
        if (dag && dag.nodes) {
          set({
            activeDag: dag.nodes.map((n) => ({
              id: n.id,
              intent: n.intent,
              status: 'pending' as const,
              params: n.params || {},
              dependsOn: n.depends_on || [],
            })),
          });
        }
        break;
      }

      case 'self_mod_failure':
      case 'self_mod_retry_complete': {
        set({ selfModProgress: null });
        const msg = (data.message || data.response || '') as string;
        if (msg) {
          get().addChatMessage('system', msg);
        }
        break;
      }

      case 'self_mod_started':
      case 'self_mod_import_approved': {
        const msg = (data.message || data.response || '') as string;
        if (msg) {
          get().addChatMessage('system', msg);
        }
        break;
      }

      case 'self_mod_progress': {
        const step = data.step as string;
        const current = data.current as number;
        const total = data.total as number;
        const label = (data.step_label || data.message || '') as string;
        set({ selfModProgress: { step, current, total, label } });
        if (label) {
          get().addChatMessage('system', label);
        }
        break;
      }

      case 'self_mod_success': {
        soundEngine.playSelfModSpawn();
        set({ selfModProgress: null });
        // Prefer agent_id for unique bloom targeting; fall back to agent_type
        const bloomTarget = (data.agent_id || data.agent_type) as string | undefined;
        if (bloomTarget) {
          set({ pendingSelfModBloom: bloomTarget });
        }
        const msg = (data.message || '') as string;
        if (msg) {
          get().addChatMessage('system', msg);
        }
        break;
      }

      case 'build_started': {
        const msg = (data.message || '') as string;
        if (msg) {
          get().addChatMessage('system', msg);
        }
        break;
      }

      case 'build_progress': {
        const step = data.step as string;
        const current = data.current as number;
        const total = data.total as number;
        const label = (data.step_label || data.message || '') as string;
        set({ buildProgress: { step, current, total, label } });
        if (label) {
          get().addChatMessage('system', label);
        }
        break;
      }

      case 'build_generated': {
        set({ buildProgress: null });
        const msg = (data.message || '') as string;
        const builderSource = (data.builder_source || 'native') as 'native' | 'visiting';
        const proposal: BuildProposal = {
          build_id: data.build_id as string,
          title: data.title as string,
          description: data.description as string,
          ad_number: data.ad_number as number,
          file_changes: data.file_changes as BuildProposal['file_changes'],
          change_count: data.change_count as number,
          llm_output: data.llm_output as string,
          status: 'review',
          builder_source: builderSource,
        };
        get().addChatMessage('system', msg, { buildProposal: proposal });
        break;
      }

      case 'build_success': {
        soundEngine.playSelfModSpawn();
        set({ buildProgress: null });
        const msg = (data.message || '') as string;
        if (msg) {
          // BF-978 (#1809): the review lists ride as metadata; BuildReviewLists checks their shape when it renders.
          get().addChatMessage('system', msg, { buildReview: { issues: data.review_issues as string[] | undefined, suggestions: data.review_suggestions as string[] | undefined } });
        }
        break;
      }

      case 'build_failure': {
        set({ buildProgress: null });
        const report = data.report as BuildFailureReport | undefined;
        if (report) {
          const summary = report.failure_summary || (data.message as string) || 'Build failed';
          get().addChatMessage('system', summary, { buildFailureReport: report });
        } else {
          // Legacy fallback — no structured report
          const msg = (data.message || '') as string;
          if (msg) get().addChatMessage('system', msg);
        }
        break;
      }

      case 'build_resolved': {
        const msg = (data.message || '') as string;
        if (msg) {
          get().addChatMessage('system', msg);
        }
        break;
      }

      case 'build_queue_update': {
        // Full queue snapshot
        const items = (data.items || []) as BuildQueueItem[];
        noteQueueList();
        set(buildQueueShown(items));
        break;
      }

      case 'build_queue_item': {
        // Single item update — upsert into existing queue
        const item = data.item as BuildQueueItem;
        if (!item) break;
        noteQueueItem(item);
        const current = get().buildQueue || [];
        const idx = current.findIndex(b => b.id === item.id);
        const updated = [...current];
        if (idx >= 0) {
          updated[idx] = item;
        } else {
          updated.push(item);
        }
        // Remove merged/failed items older than 30s (auto-clear)
        const active = updated.filter(
          b => !['merged', 'failed'].includes(b.status)
        );
        const terminal = updated.filter(
          b => ['merged', 'failed'].includes(b.status)
        );
        set(buildQueueShown([...active, ...terminal]));

        // Log status transitions to chat
        if (item.status === 'building') {
          get().addChatMessage('system',
            `Builder started: ${item.title}${item.ad_number ? ` (AD-${item.ad_number})` : ''}`);
        } else if (item.status === 'reviewing') {
          // BF-937 (#1678): a build in review is a candidate branch, not a merge: say so, and where its worktree is kept.
          const kept = item.worktree_path ? ` Candidate branch kept in ${item.worktree_path}.` : '';
          get().addChatMessage('system',
            `Build ready for review: ${item.title}${item.ad_number ? ` (AD-${item.ad_number})` : ''}.${kept}`
            + ' It is not merged: local merge is unavailable, and delivery comes through GitHub (AD-1336).');
        } else if (item.status === 'merged') {
          get().addChatMessage('system',
            `Build merged: ${item.title}${item.ad_number ? ` (AD-${item.ad_number})` : ''} → ${item.commit_hash.slice(0, 7)}`);
        } else if (item.status === 'failed') {
          get().addChatMessage('system',
            `Build failed: ${item.title}${item.ad_number ? ` (AD-${item.ad_number})` : ''} — ${item.error}`);
        }
        break;
      }

      case 'task_created':
      case 'task_updated': {
        const tasks = (data.tasks || []) as AgentTaskView[];
        const mcTasks: MissionControlTask[] = tasks.map(t => ({
          id: t.id,
          type: t.type as MissionControlTask['type'],
          title: t.title,
          department: t.department,
          status: t.status as MissionControlTask['status'],
          agent_type: t.agent_type,
          agent_id: t.agent_id,
          started_at: t.started_at,
          completed_at: t.completed_at,
          priority: t.priority,
          ad_number: t.ad_number,
          error: t.error,
          metadata: t.metadata,
        }));
        set({
          agentTasks: tasks.length > 0 ? tasks : null,
          missionControlTasks: mcTasks.length > 0 ? mcTasks : null,
        });
        break;
      }

      // AD-497 / #1375: work-item frames only invalidate; the record comes from its REST read.
      case 'work_item_status_changed':
      case 'work_item_claimed':
        invalidateWorkItemFrame(data);
        break;

      case 'work_item_created':
      case 'work_item_updated':
      case 'work_item_assigned': {
        invalidateWorkItemFrame(data);
        if (data.booking) {
          const booking = data.booking as BookingView;
          const cBookings = get().workBookings || [];
          const bIdx = cBookings.findIndex(b => b.id === booking.id);
          if (bIdx >= 0) {
            const updated = [...cBookings];
            updated[bIdx] = booking;
            set({ workBookings: updated });
          } else {
            set({ workBookings: [...cBookings, booking] });
          }
        }
        break;
      }

      case 'work_item_deleted': {
        const deletedId = data.work_item_id;
        if (typeof deletedId === 'string') workItemReconciler.frameChanged(deletedId);
        break;
      }

      case 'booking_status_changed': {
        const booking = data.booking as BookingView;
        if (booking) {
          const current = get().workBookings || [];
          const idx = current.findIndex(b => b.id === booking.id);
          if (idx >= 0) {
            const updated = [...current];
            updated[idx] = booking;
            set({ workBookings: updated });
          } else {
            set({ workBookings: [...current, booking] });
          }
        }
        break;
      }

      case 'transporter_decomposed': {
        const chunks = (data.chunks as Array<{ chunk_id: string; description: string; target_file: string }>) || [];
        const fallback = data.fallback as boolean;
        set({
          transporterProgress: {
            phase: 'decomposed',
            chunks: chunks.map(c => ({ ...c, status: 'pending' })),
            waves_completed: 0,
            total_chunks: chunks.length,
            successful: 0,
            failed: 0,
          },
        });
        const suffix = fallback ? ' (fallback)' : '';
        get().addChatMessage('system', `⬡ Transporter: decomposed into ${chunks.length} chunks${suffix}`);
        break;
      }

      case 'transporter_wave_start': {
        const wave = data.wave as number;
        const chunkIds = (data.chunk_ids as string[]) || [];
        const tp = get().transporterProgress;
        if (tp) {
          const updated = tp.chunks.map(c =>
            chunkIds.includes(c.chunk_id) ? { ...c, status: 'executing' } : c
          );
          set({ transporterProgress: { ...tp, chunks: updated } });
        }
        get().addChatMessage('system', `⬡ Wave ${wave}: ${chunkIds.length} chunks executing...`);
        break;
      }

      case 'transporter_chunk_done': {
        const chunkId = data.chunk_id as string;
        const success = data.success as boolean;
        const tp = get().transporterProgress;
        if (tp) {
          const updated = tp.chunks.map(c =>
            c.chunk_id === chunkId ? { ...c, status: success ? 'done' : 'failed' } : c
          );
          set({
            transporterProgress: {
              ...tp,
              chunks: updated,
              successful: success ? tp.successful + 1 : tp.successful,
              failed: success ? tp.failed : tp.failed + 1,
            },
          });
        }
        if (!success) {
          const err = data.error as string;
          get().addChatMessage('system', `⬡ Chunk ${chunkId} failed: ${err}`);
        }
        break;
      }

      case 'transporter_execution_done': {
        const total = data.total_chunks as number;
        const successful = data.successful as number;
        const waves = data.waves as number;
        const tp = get().transporterProgress;
        if (tp) {
          set({ transporterProgress: { ...tp, phase: 'executed', waves_completed: waves } });
        }
        get().addChatMessage('system', `⬡ Matter stream complete: ${successful}/${total} chunks in ${waves} wave(s)`);
        break;
      }

      case 'transporter_assembled': {
        const fileCount = data.file_count as number;
        const tp = get().transporterProgress;
        if (tp) {
          set({ transporterProgress: { ...tp, phase: 'assembled' } });
        }
        get().addChatMessage('system', `⬡ Rematerialized: ${fileCount} file(s) assembled`);
        break;
      }

      case 'transporter_validated': {
        const valid = data.valid as boolean;
        const errCount = (data.errors as Array<unknown>)?.length || 0;
        const warnCount = (data.warnings as Array<unknown>)?.length || 0;
        const tp = get().transporterProgress;
        if (tp) {
          set({ transporterProgress: { ...tp, phase: valid ? 'valid' : 'invalid' } });
        }
        if (valid) {
          get().addChatMessage('system', `⬡ Heisenberg compensator: all checks passed${warnCount > 0 ? ` (${warnCount} warnings)` : ''}`);
        } else {
          get().addChatMessage('system', `⬡ Heisenberg compensator: ${errCount} error(s) detected`);
        }
        // Clear transporter progress after validation
        set({ transporterProgress: null });
        break;
      }

      case 'design_started': {
        const msg = (data.message || '') as string;
        if (msg) {
          get().addChatMessage('system', msg);
        }
        break;
      }

      case 'design_progress': {
        const step = data.step as string;
        const current = data.current as number;
        const total = data.total as number;
        const label = (data.step_label || data.message || '') as string;
        set({ designProgress: { step, current, total, label } });
        if (label) {
          get().addChatMessage('system', label);
        }
        break;
      }

      case 'design_generated': {
        set({ designProgress: null });
        const msg = (data.message || '') as string;
        const proposal: ArchitectProposalView = {
          design_id: data.design_id as string,
          title: data.title as string,
          summary: data.summary as string,
          rationale: data.rationale as string,
          roadmap_ref: data.roadmap_ref as string,
          priority: (data.priority as string || 'medium') as 'high' | 'medium' | 'low',
          dependencies: data.dependencies as string[],
          risks: data.risks as string[],
          build_spec: data.build_spec as ArchitectProposalView['build_spec'],
          llm_output: data.llm_output as string,
          status: 'review',
        };
        get().addChatMessage('system', msg, { architectProposal: proposal });
        break;
      }

      case 'design_success': {
        soundEngine.playSelfModSpawn();
        set({ designProgress: null });
        const msg = (data.message || '') as string;
        if (msg) {
          get().addChatMessage('system', msg);
        }
        break;
      }

      case 'design_failure': {
        set({ designProgress: null });
        const msg = (data.message || '') as string;
        if (msg) {
          get().addChatMessage('system', msg);
        }
        break;
      }

      case 'notification':
      case 'notification_ack':
      case 'notification_snapshot': {
        const notifications = (data.notifications || []) as NotificationView[];
        set({ notifications: notifications.length > 0 ? notifications : null });
        break;
      }

      // Ward Room events (AD-407c, AD-613 debounced)
      case 'ward_room_thread_created': {
        _wardRoomRefreshFlags.threads = true;
        _wardRoomRefreshFlags.unread = true;
        _wardRoomRefreshFlags.dms = true;
        _scheduleWardRoomRefresh(get());
        break;
      }
      case 'ward_room_post_created': {
        const threadId = (data as any).thread_id;
        if (get().wardRoomActiveThread === threadId) {
          _wardRoomRefreshFlags.activeThread = threadId;
        }
        _wardRoomRefreshFlags.threads = true;
        _wardRoomRefreshFlags.unread = true;
        _wardRoomRefreshFlags.dms = true;
        _scheduleWardRoomRefresh(get());
        break;
      }
      case 'ward_room_endorsement':
      case 'ward_room_mod_action':
      case 'ward_room_mention': {
        _wardRoomRefreshFlags.unread = true;
        _scheduleWardRoomRefresh(get());
        break;
      }
      case 'ward_room_thread_updated': {
        _wardRoomRefreshFlags.threads = true;
        _scheduleWardRoomRefresh(get());
        break;
      }

      // Assignment events (AD-408) — log only, canvas integration is Phase 2
      case 'assignment_created':
      case 'assignment_updated':
      case 'assignment_completed': {
        break;
      }

      // Scheduled Task events (Phase 25a)
      case 'scheduled_task_created':
      case 'scheduled_task_updated':
      case 'scheduled_task_cancelled':
      case 'scheduled_task_fired': {
        get().refreshScheduledTasks();
        break;
      }
      case 'scheduled_task_dag_stale': {
        // Surface as notification — stale DAGs need Captain review
        break;
      }

      // AD-526b: Game state updates via WebSocket
      case 'game_update': {
        const game = parseGameSnapshot(data);
        if (game) {
          const state = get();
          if (state.activeGame?.gameId === game.gameId) {
            set(current => reconcileGameSnapshot(current, game, 'event'));
          } else if (game.participants?.includes('Captain') && state.connected
            && !state.gameSyncing && !state.gameTombstones.has(game.gameId)
            && state.activeGame?.status !== 'in_progress'
            && (!state.gameChallengeAgentId || game.opponentAgentId === state.gameChallengeAgentId)) {
            void get().refreshActiveGame();
          }
        }
        break;
      }

      // Bill System events (AD-618d) — refetch on any lifecycle event
      case 'bill_activated':
      case 'bill_step_started':
      case 'bill_step_completed':
      case 'bill_step_failed':
      case 'bill_completed':
      case 'bill_failed':
      case 'bill_cancelled':
      case 'bill_role_assigned': {
        get().fetchBillInstances();
        break;
      }

      // AD-1378 S1-H (#1935): hearing state lives in its own store.
      case 'hearing_mute_changed':
      case 'hearing_listening_changed': {
        applyHearingEvent(type, data);
        break;
      }

      // AD-1378 S2-H (#1935): lesson state lives in its own store.
      case 'lesson_changed':
      case 'lesson_recordings_removed': {
        applyLessonEvent(type, data);
        break;
      }

      default:
        break;
    }
  },
}));

// AD-1312 S3 (S3-D12): a reset unpins the Bridge in memory; the key is already gone, so nothing is written.
onPresentationReset(() => useStore.setState({ bridgePinned: false }));

export const workItemReconciler = bindWorkItemReconciler(new WorkItemReconciler({
  fetch: (url, init) => fetch(url, init),
  fence: liveReadFence,
  apply: records => useStore.getState().applyWorkItemRecords(records),
  remove: ids => useStore.getState().removeWorkItems(ids),
  setMeta: (key, state) => useStore.getState().setWorkItemReadState(key, state),
  cached: () => useStore.getState().workItems ?? [],
}));

/** BF-1146 (#2034 F308): one change of a work item. The item is read again only when the vessel has taken the change. */
async function changeWorkItem(itemId: string, status: string): Promise<WorkItemOutcome> {
  const outcome = await postWorkItem(`/api/work-items/${itemId}/transition`, { status });
  if (outcome.ok) workItemReconciler.invalidate(itemId);
  return outcome;
}

function invalidateWorkItemFrame(data: Record<string, unknown>): void {
  const item = data.work_item;
  if (!isLiveRecord(item) || typeof item.id !== 'string') return;
  workItemReconciler.frameChanged(item.id);
  const parentId = item.parent_id;
  // A legacy room re-reads its own tree; a native room follows its parent's projection instead.
  if (isBoundedLiveId(parentId)) {
    useStore.setState({
      crewParentRefresh: { parentId, stamp: liveReadFence.observe(`crew:${parentId}`) },
    });
  }
}

export { POOL_HUES, GROUP_TINT_HEXES, computeLayout };

// Expose store in dev for console testing (e.g. Glass Bridge mock data)
if (import.meta.env.DEV) {
  (window as any).__store = useStore;
}
