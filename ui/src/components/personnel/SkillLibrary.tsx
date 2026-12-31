/**
 * AD-898: Skill Library management view — the admin console for AD-895.
 *
 * The writable skill-definition library surface: browse and filter the
 * definitions (`GET /api/skills/definitions`), create (`POST`), edit (`PUT`),
 * and retire (`DELETE`) a definition. Destructive retire is gated behind an
 * explicit two-step confirm, and the AD-895 server-side guards (duplicate,
 * dangling-prerequisite, built-in protected, in-use protected) are surfaced
 * inline rather than swallowed.
 *
 * Thin UI over the governed AD-895 endpoints — no new consensus gate; the
 * validation and protection model lives behind the HTTP surface.
 *
 * HXI compliance: stroke-only chrome, amber accents, no emoji.
 */

import { useCallback, useRef, useState } from 'react';

import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { ResourceStatus } from '../ui/ResourceStatus';
import { Select } from '../ui/Select';
import { Textarea } from '../ui/Textarea';
import { sendWrite, unconfirmedNote } from '../bridge/bridgeWrites';
import { isObject, isOptionalText, usePanelRead } from './crewReads';
import { definitionWrites, useCrewWrites } from './crewWrites';

interface SkillDef {
  skill_id: string;
  name: string;
  category: string;
  description: string;
  domain: string;
  prerequisites: string[];
  decay_rate_days: number;
  origin: string;
}

// The row and the form show each of these; an object where text belongs would throw while it renders. So would a category named like
// a property of every object (`constructor`): its label is not text.
function isDefinition(member: unknown): boolean {
  return isObject(member)
    && [member.skill_id, member.name, member.category].every((text) => typeof text === 'string')
    && isOptionalText(CATEGORY_LABELS[String(member.category)])
    && isOptionalText(member.description) && isOptionalText(member.domain)
    && (member.prerequisites === undefined || member.prerequisites === null || Array.isArray(member.prerequisites));
}

function isDefinitionsPayload(payload: unknown): payload is { definitions: SkillDef[] } {
  return isObject(payload) && Array.isArray(payload.definitions) && payload.definitions.every(isDefinition);
}

interface DraftForm {
  skill_id: string;
  name: string;
  category: string;
  description: string;
  domain: string;
  prerequisites: string;
  decay_rate_days: number;
  /** The origin of the skill that is edited, as the list gave it, if that is text. A new skill has none: the vessel gives it one. */
  origin?: string;
}

const CATEGORIES = ['pcc', 'role', 'acquired'];

const CATEGORY_LABELS: Record<string, string> = {
  pcc: 'Professional Core',
  role: 'Role',
  acquired: 'Acquired',
};

const EMPTY_FORM: DraftForm = {
  skill_id: '',
  name: '',
  category: 'role',
  description: '',
  domain: '*',
  prerequisites: '',
  decay_rate_days: 14,
};

const chipStyle = (color: string): React.CSSProperties => ({
  fontSize: 10,
  fontFamily: "'JetBrains Mono', monospace",
  letterSpacing: 0.5,
  color,
  background: 'transparent',
  border: `1px solid ${color}`,
  borderRadius: 3,
  padding: '3px 8px',
  cursor: 'pointer',
});

const fieldStyle: React.CSSProperties = {
  width: '100%',
  boxSizing: 'border-box',
  fontFamily: "'JetBrains Mono', monospace",
  fontSize: 11,
  color: '#c8c8d4',
  background: 'rgba(255,255,255,0.04)',
  border: '1px solid rgba(240,176,96,0.2)',
  borderRadius: 4,
  padding: '5px 8px',
};

export default function SkillLibrary() {
  const [filterCategory, setFilterCategory] = useState('');
  const { state: read, refresh, retry } = usePanelRead(
    filterCategory ? `/api/skills/definitions?category=${encodeURIComponent(filterCategory)}` : '/api/skills/definitions',
    isDefinitionsPayload,
  );
  const definitions = read.data?.definitions ?? null;
  const panelRef = useRef<HTMLDivElement>(null);
  useCrewWrites(definitionWrites, refresh);
  const [mode, setMode] = useState<'create' | 'edit' | null>(null);
  const [form, setForm] = useState<DraftForm>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  // BF-1182 (#2034 F339): a Create or Save is in flight. Each control that sends, closes or replaces the form is pending meanwhile,
  // so the answer meets the form it was sent from.
  const [saving, setSaving] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const openCreate = useCallback(() => {
    setForm(EMPTY_FORM);
    setFormError(null);
    setMode('create');
  }, []);

  const openEdit = useCallback((d: SkillDef) => {
    setForm({
      skill_id: d.skill_id,
      name: d.name,
      category: d.category,
      description: d.description,
      domain: d.domain,
      prerequisites: (d.prerequisites || []).join(', '),
      decay_rate_days: d.decay_rate_days,
      // `isDefinition` does not check it, and the route takes whatever it gets.
      origin: typeof d.origin === 'string' ? d.origin : undefined,
    });
    setFormError(null);
    setMode('edit');
  }, []);

  const closeForm = useCallback(() => {
    setMode(null);
    setFormError(null);
  }, []);

  const submitForm = useCallback(async () => {
    if (!form.name.trim()) {
      setFormError('Name is required.');
      return;
    }
    if (mode === 'create' && !form.skill_id.trim()) {
      setFormError('Skill ID is required.');
      return;
    }
    setFormError(null);
    const prerequisites = form.prerequisites
      .split(',')
      .map(p => p.trim())
      .filter(Boolean);
    const payload = {
      skill_id: form.skill_id.trim(),
      name: form.name.trim(),
      category: form.category,
      description: form.description,
      domain: form.domain.trim() || '*',
      prerequisites,
      decay_rate_days: form.decay_rate_days,
      origin: form.origin,
    };
    const url =
      mode === 'create'
        ? '/api/skills/definitions'
        : `/api/skills/definitions/${encodeURIComponent(form.skill_id)}`;
    const method = mode === 'create' ? 'POST' : 'PUT';
    setSaving(true);
    const answer = await sendWrite(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    setSaving(false);
    // The registry changes its list before the database write, so an error can follow a stored change.
    if (!answer.ok) {
      setFormError(mode === 'create'
        ? unconfirmedNote(answer, 'Create', 'The skill may still have been created.')
        : unconfirmedNote(answer, 'Save', 'The skill may still have been saved.'));
      return;
    }
    closeForm();
    await refresh();
  }, [form, mode, closeForm, refresh]);

  const retire = async (skillId: string): Promise<void> => {
    await definitionWrites.send({
      key: skillId,
      url: `/api/skills/definitions/${encodeURIComponent(skillId)}`,
      method: 'DELETE',
      name: 'Retire',
      what: 'skill',
      done: 'retired',
      says: (body) => body.deleted === true,
    });
    setConfirmDeleteId((current) => (current === skillId ? null : current));
  };

  return (
    <div ref={panelRef} data-testid="skill-library" style={{ fontFamily: "'JetBrains Mono', monospace" }}>
      {/* Header — filter + new */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 12 }}>
        <span style={{ fontSize: 11, letterSpacing: 1.5, fontWeight: 700, color: '#f0b060' }}>
          SKILL LIBRARY
        </span>
        <Select
          data-testid="skill-filter-category"
          aria-label="Filter by category"
          value={filterCategory}
          onChange={e => setFilterCategory(e.target.value)}
          style={{ ...fieldStyle, width: 'auto' }}
        >
          <option value="">All categories</option>
          {CATEGORIES.map(c => (
            <option key={c} value={c}>
              {CATEGORY_LABELS[c]}
            </option>
          ))}
        </Select>
        <Button
          type="button"
          data-testid="skill-new"
          pending={saving} onClick={openCreate}
          style={{ ...chipStyle('#f0b060'), marginLeft: 'auto' }}
        >
          New Skill
        </Button>
      </div>

      {/* Definition list */}
      <ResourceStatus label="Skill definitions" state={read} onRetry={() => retry(panelRef.current)} />
      {definitions === null ? null : definitions.length === 0 ? (
        <div style={{ fontSize: 11, color: '#666680' }}>No skill definitions.</div>
      ) : (
        definitions.map(d => {
          const builtin = d.origin === 'built_in';
          const write = definitionWrites.get(d.skill_id);
          return (
            <div
              key={d.skill_id}
              data-testid={`skill-row-${d.skill_id}`}
              style={{
                border: '1px solid rgba(255,255,255,0.06)',
                borderRadius: 4,
                padding: '8px 10px',
                margin: '6px 0',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                <span style={{ fontSize: 12, color: '#c8c8d4' }}>{d.name}</span>
                <span style={{ fontSize: 9, letterSpacing: 1, color: '#8888a0' }}>
                  {(CATEGORY_LABELS[d.category] || d.category).toUpperCase()}
                </span>
              </div>
              {d.description && (
                <div style={{ fontSize: 10, color: '#8888a0', marginTop: 4, whiteSpace: 'pre-wrap' }}>
                  {d.description.length > 240 ? `${d.description.slice(0, 240)}\u2026` : d.description}
                </div>
              )}
              <div style={{ display: 'flex', gap: 8, marginTop: 6, alignItems: 'center' }}>
                <span style={{ fontSize: 9, color: '#666680' }}>{d.domain}</span>
                {builtin && (
                  <span style={{ fontSize: 9, color: '#50b0a0', letterSpacing: 1 }}>BUILT-IN</span>
                )}
                <Button
                  type="button"
                  data-testid={`skill-edit-${d.skill_id}`}
                  pending={saving} onClick={() => openEdit(d)}
                  style={{ ...chipStyle('#8888a0'), marginLeft: 'auto' }}
                >
                  Edit
                </Button>
                {confirmDeleteId === d.skill_id ? (
                  <Button
                    type="button"
                    data-testid={`skill-delete-confirm-${d.skill_id}`}
                    pending={write.busy}
                    onClick={() => { void retire(d.skill_id); }}
                    style={chipStyle('#d05050')}
                  >
                    Confirm retire
                  </Button>
                ) : (
                  <Button
                    type="button"
                    data-testid={`skill-delete-${d.skill_id}`}
                    pending={write.busy}
                    onClick={() => setConfirmDeleteId(d.skill_id)}
                    style={chipStyle('#d05050')}
                  >
                    Retire
                  </Button>
                )}
              </div>
              {write.text && (
                <div
                  role="status"
                  data-testid={`skill-row-error-${d.skill_id}`}
                  style={{ fontSize: 10, color: '#d05050', marginTop: 6, overflowWrap: 'anywhere' }}
                >
                  {write.text}
                </div>
              )}
            </div>
          );
        })
      )}

      {/* Create / Edit form */}
      {mode && (
        <div
          data-testid="skill-form"
          style={{
            marginTop: 14,
            border: '1px solid rgba(240,176,96,0.25)',
            borderRadius: 6,
            padding: 12,
          }}
        >
          <div style={{ fontSize: 10, color: '#8888a0', letterSpacing: 1, marginBottom: 8 }}>
            {mode === 'create' ? 'NEW SKILL DEFINITION' : 'EDIT SKILL DEFINITION'}
          </div>
          {mode === 'create' && (
            <Input
              data-testid="skill-form-id"
              aria-label="skill_id"
              value={form.skill_id}
              onChange={e => setForm({ ...form, skill_id: e.target.value })}
              placeholder="skill_id"
              style={{ ...fieldStyle, marginBottom: 6 }}
            />
          )}
          <Input
            data-testid="skill-form-name"
            aria-label="Name"
            value={form.name}
            onChange={e => setForm({ ...form, name: e.target.value })}
            placeholder="Name"
            style={{ ...fieldStyle, marginBottom: 6 }}
          />
          <Select
            data-testid="skill-form-category"
            aria-label="Category"
            value={form.category}
            onChange={e => setForm({ ...form, category: e.target.value })}
            style={{ ...fieldStyle, marginBottom: 6 }}
          >
            {CATEGORIES.map(c => (
              <option key={c} value={c}>
                {CATEGORY_LABELS[c]}
              </option>
            ))}
          </Select>
          <Textarea
            data-testid="skill-form-description"
            aria-label="Description"
            value={form.description}
            onChange={e => setForm({ ...form, description: e.target.value })}
            placeholder="Description"
            rows={2}
            style={{ ...fieldStyle, marginBottom: 6, resize: 'vertical' }}
          />
          <Input
            data-testid="skill-form-domain"
            aria-label="Domain (* for all)"
            value={form.domain}
            onChange={e => setForm({ ...form, domain: e.target.value })}
            placeholder="Domain (* for all)"
            style={{ ...fieldStyle, marginBottom: 6 }}
          />
          <Input
            data-testid="skill-form-prerequisites"
            aria-label="Prerequisites (comma-separated skill_ids)"
            value={form.prerequisites}
            onChange={e => setForm({ ...form, prerequisites: e.target.value })}
            placeholder="Prerequisites (comma-separated skill_ids)"
            style={{ ...fieldStyle, marginBottom: 8 }}
          />
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            <Button
              type="button"
              data-testid="skill-form-submit"
              pending={saving} onClick={submitForm}
              style={chipStyle('#f0b060')}
            >
              {mode === 'create' ? 'Create' : 'Save'}
            </Button>
            <Button
              type="button"
              data-testid="skill-form-cancel"
              pending={saving} onClick={closeForm}
              style={chipStyle('#8888a0')}
            >
              Cancel
            </Button>
          </div>
          {formError && (
            <div data-testid="skill-form-error" style={{ fontSize: 10, color: '#d05050', marginTop: 6 }}>
              {formError}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
