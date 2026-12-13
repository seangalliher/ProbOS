/**
 * AD-562: FilterRail — left sidebar filters for KnowledgeBrowserPanel.
 * AD-1312 S2: the fields are named (Field), Directory and Classification are groups of buttons, the notebooks scope lists its
 * authors, and a pressed author keeps focus across the reload that its press starts.
 */
import { useEffect, useMemo, useRef } from 'react';
import type { ReactNode, Ref, RefObject } from 'react';

import { useStore } from '../../store/useStore';
import { Button } from '../ui/Button';
import { Field, FIELD_LABEL_STYLE } from '../ui/Field';
import { Input } from '../ui/Input';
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

export const inputStyle: React.CSSProperties = {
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

// Focus has fallen when its element left the page: document.activeElement is then body (the guard of useFocusReturnOnClose, overlay.ts:159-160, also admits null).
const focusHasFallen = (): boolean => document.activeElement === null || document.activeElement === document.body;

function Chip({ pressed, testId, onPress, ref, children }: { pressed: boolean; testId: string; onPress: () => void; ref?: Ref<HTMLButtonElement>; children: string }) {
  return (
    <Button data-testid={testId} aria-pressed={pressed} onClick={onPress} ref={ref} style={chipStyle(pressed)}>{children}</Button>
  );
}

// What makes a group's container a focus target: a ref to focus it by, no tab stop and the focus ring.
type FocusTarget = { ref: RefObject<HTMLDivElement | null>; tabIndex: -1; 'data-hxi-focus': '' };

// A named group of buttons: `useField` ties the group to its label and, for the Authors group alone, its description and focus target.
function ChipGroup({ label, description, testId, focusTarget, children }: { label: string; description?: string; testId?: string; focusTarget?: FocusTarget; children: ReactNode }) {
  const field = useField({ hasDescription: description !== undefined, hasError: false });
  return (
    <div style={groupStyle}>
      <div id={field.labelId} style={FIELD_LABEL_STYLE}>{label}</div>
      {description !== undefined && <div id={field.descriptionId} style={groupDescriptionStyle}>{description}</div>}
      <div data-testid={testId} {...field.groupProps} {...focusTarget}>{children}</div>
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
// A press on an author reloads the list, which unmounts the pressed button and drops focus to the page, so the group (which
// outlives its buttons) remembers the pressed author in a ref and hands focus back once the read has answered.
function AuthorsGroup({ searchFieldRef }: { searchFieldRef: RefObject<HTMLInputElement | null> }) {
  const author = useStore(s => s.knowledgeBrowserFilters.author);
  const setFilters = useStore(s => s.setKnowledgeBrowserFilters);
  const entries = useStore(s => s.knowledgeBrowserEntries);
  const browseStatus = useStore(s => s.knowledgeBrowserResources.browse.status);
  const authors = useMemo(() => authorsOf(entries), [entries]);
  const remembered = useRef<string | null>(null);
  const groupRef = useRef<HTMLDivElement>(null);
  const buttons = useRef(new Map<string, HTMLButtonElement>());

  // An effect body after every render, never a cleanup (overlay.ts:153-154). Nothing is remembered but by a press, and a memory
  // never outlives the read it waits for nor takes focus from where the user went meanwhile.
  useEffect(() => {
    const name = remembered.current;
    if (name === null) return;
    const listed = authors.length > 0;
    if (!listed && (browseStatus === 'idle' || browseStatus === 'loading')) return;
    remembered.current = null;
    if (!listed) {
      if (focusHasFallen()) searchFieldRef.current?.focus();
      return;
    }
    const target = buttons.current.get(name) ?? groupRef.current;
    if (focusHasFallen()) target?.focus();
  });

  const press = (name: string): void => {
    remembered.current = name;
    setFilters({ author: toggled(author, name) });
  };

  if (authors.length === 0) return null;
  return (
    <ChipGroup label="Authors" description={AUTHORS_DESCRIPTION} testId="knowledge-authors" focusTarget={{ ref: groupRef, tabIndex: -1, 'data-hxi-focus': '' }}>
      {authors.map(({ author: name, count }) => (
        <Chip
          key={name}
          ref={node => { if (node) buttons.current.set(name, node); else buttons.current.delete(name); }}
          pressed={author === name}
          testId={`knowledge-author-${name}`}
          onPress={() => press(name)}
        >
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
        <Input {...control} data-testid={`filter-${field}`} value={value} onChange={e => setFilters({ [field]: e.target.value })} style={inputStyle} />
      )}
    </Field>
  );
}

export default function FilterRail({ searchFieldRef }: { searchFieldRef: RefObject<HTMLInputElement | null> }): React.JSX.Element {
  const directory = useStore(s => s.knowledgeBrowserFilters.directory);

  return (
    <div data-testid="knowledge-filter-rail" style={{ padding: 10 }}>
      {knowledgeScope({ directory }) === 'notebooks' && <AuthorsGroup searchFieldRef={searchFieldRef} />}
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
