/**
 * AD-562: FilterRail — left sidebar filters for KnowledgeBrowserPanel.
 * AD-1312 S2: the fields are named (Field), Directory and Classification are groups of buttons, and the notebooks scope
 * lists its authors.
 */
import { useMemo } from 'react';
import type { ReactNode } from 'react';

import { useStore } from '../../store/useStore';
import { Button } from '../ui/Button';
import { Field, FIELD_LABEL_STYLE } from '../ui/Field';
import { color } from '../ui/tokens';
import { useField } from '../ui/useField';
import { authorsOf, knowledgeScope } from './knowledgeView';
import type { KnowledgeBrowserFilters } from './types';

const DIRECTORIES = [
  'captains-log', 'notebooks', 'duty-logs',
  'convergence-reports', 'procedures', 'manuals',
];

const CLASSIFICATIONS = ['private', 'department', 'ship', 'fleet'];

const AUTHORS_DESCRIPTION = 'Counted over all the notes the ship lists in this directory for these filters, whatever you searched for and however many rows the list shows. Press an author again to show everyone.';

const groupStyle: React.CSSProperties = { display: 'flex', flexDirection: 'column', gap: 4, marginTop: 12 };

const groupDescriptionStyle: React.CSSProperties = { fontSize: 10, color: color.textFaint };

const inputStyle: React.CSSProperties = {
  width: '100%',
  padding: '4px 6px',
  background: 'rgba(10,10,18,0.6)',
  border: '1px solid rgba(240,176,96,0.15)',
  borderRadius: 3,
  color: '#cccce0',
  fontFamily: "'JetBrains Mono', monospace",
  fontSize: 11,
  boxSizing: 'border-box',
};

function chipStyle(active: boolean): React.CSSProperties {
  return {
    display: 'inline-block',
    padding: '2px 8px',
    margin: '2px 4px 2px 0',
    border: `1px solid ${active ? '#f0b060' : 'rgba(240,176,96,0.15)'}`,
    borderRadius: 10,
    fontSize: 10,
    color: active ? '#f0b060' : '#8888a0',
    cursor: 'pointer',
    userSelect: 'none',
    background: active ? 'rgba(240,176,96,0.08)' : 'transparent',
  };
}

// Pressing the chip that is already pressed clears the filter.
const toggled = (current: string, value: string): string => (current === value ? '' : value);

function Chip({ pressed, testId, onPress, children }: { pressed: boolean; testId: string; onPress: () => void; children: string }) {
  return (
    <Button data-testid={testId} aria-pressed={pressed} onClick={onPress} style={chipStyle(pressed)}>{children}</Button>
  );
}

// A named group of buttons: `useField` ties the group to its label and, for the Authors group alone, its description.
function ChipGroup({ label, description, testId, children }: { label: string; description?: string; testId?: string; children: ReactNode }) {
  const field = useField({ hasDescription: description !== undefined, hasError: false });
  return (
    <div style={groupStyle}>
      <div id={field.labelId} style={FIELD_LABEL_STYLE}>{label}</div>
      {description !== undefined && <div id={field.descriptionId} style={groupDescriptionStyle}>{description}</div>}
      <div data-testid={testId} {...field.groupProps}>{children}</div>
    </div>
  );
}

function FilterChips({ label, field, idPrefix, values }: { label: string; field: 'directory' | 'classification'; idPrefix: string; values: readonly string[] }) {
  const current = useStore(s => s.knowledgeBrowserFilters[field]);
  const setFilters = useStore(s => s.setKnowledgeBrowserFilters);
  return (
    <ChipGroup label={label}>
      {values.map(value => (
        <Chip key={value} pressed={current === value} testId={`filter-${idPrefix}-${value}`} onPress={() => setFilters({ [field]: toggled(current, value) })}>{value}</Chip>
      ))}
    </ChipGroup>
  );
}

// Mounted for the whole notebooks scope; it draws the group only while the browse list names an author, and nothing otherwise.
function AuthorsGroup() {
  const author = useStore(s => s.knowledgeBrowserFilters.author);
  const setFilters = useStore(s => s.setKnowledgeBrowserFilters);
  const entries = useStore(s => s.knowledgeBrowserEntries);
  const authors = useMemo(() => authorsOf(entries), [entries]);
  if (authors.length === 0) return null;
  return (
    <ChipGroup label="Authors" description={AUTHORS_DESCRIPTION} testId="knowledge-authors">
      {authors.map(({ author: name, count }) => (
        <Chip key={name} pressed={author === name} testId={`knowledge-author-${name}`} onPress={() => setFilters({ author: toggled(author, name) })}>
          {`${name}, ${count} ${count === 1 ? 'note' : 'notes'}`}
        </Chip>
      ))}
    </ChipGroup>
  );
}

type TextFilter = Exclude<keyof KnowledgeBrowserFilters, 'directory' | 'classification'>;

function FilterField({ field, label, description }: { field: TextFilter; label: string; description: string }) {
  const value = useStore(s => s.knowledgeBrowserFilters[field]);
  const setFilters = useStore(s => s.setKnowledgeBrowserFilters);
  return (
    <Field label={label} description={description} style={{ marginTop: 12 }}>
      {control => (
        <input {...control} data-testid={`filter-${field}`} value={value} onChange={e => setFilters({ [field]: e.target.value })} style={inputStyle} />
      )}
    </Field>
  );
}

export default function FilterRail() {
  const directory = useStore(s => s.knowledgeBrowserFilters.directory);

  return (
    <div data-testid="knowledge-filter-rail" style={{ padding: 10, overflowY: 'auto' }}>
      {knowledgeScope({ directory }) === 'notebooks' && <AuthorsGroup />}
      <FilterField field="author" label="Author" description="A callsign, matched exactly: capitalisation counts." />
      <FilterChips label="Directory" field="directory" idPrefix="dir" values={DIRECTORIES} />
      <FilterChips label="Classification" field="classification" idPrefix="class" values={CLASSIFICATIONS} />
      <FilterField field="department" label="Department" description="Matches the whole department name, ignoring case." />
      <FilterField field="tags" label="Tags" description="Comma-separated. A record must hold every tag listed; case is ignored." />
      <FilterField field="since" label="Since" description="Created on or after this date, as YYYY-MM-DD. A record with no created date is not excluded." />
      <FilterField field="until" label="Until" description="Created on or before this date, as YYYY-MM-DD. A record with no created date is not excluded." />
    </div>
  );
}
