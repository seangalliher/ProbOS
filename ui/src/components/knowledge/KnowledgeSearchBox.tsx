/**
 * AD-1312 S2: the Search field of Ship's Records. Typing sets the draft; Enter or the Search button commits it (one request
 * per commit, never per keystroke). Clear search leaves search mode and puts focus back on the field.
 */
import type { FormEvent, RefObject } from 'react';

import { useStore } from '../../store/useStore';
import { Button } from '../ui/Button';
import { Field } from '../ui/Field';
import { Input } from '../ui/Input';
import { inputStyle } from './FilterRail';
import { KNOWLEDGE_SEARCH_LIMIT } from './knowledgeView';

const SEARCH_DESCRIPTION = `Whole words in a record's text, title, topic, tags, department or author. Up to ${KNOWLEDGE_SEARCH_LIMIT} results, from private, department and ship records.`;

const buttonStyle: React.CSSProperties = {
  padding: '4px 10px',
  border: '1px solid rgba(240,176,96,0.15)',
  borderRadius: 4,
  fontSize: 10,
  letterSpacing: 1,
  color: '#f0b060',
  cursor: 'pointer',
  userSelect: 'none',
};

export default function KnowledgeSearchBox({ inputRef }: { inputRef: RefObject<HTMLInputElement | null> }): React.JSX.Element {
  const draft = useStore(s => s.knowledgeBrowserQuery);
  const searching = useStore(s => s.knowledgeBrowserSearchQuery !== null);
  const setDraft = useStore(s => s.setKnowledgeBrowserQuery);
  const runSearch = useStore(s => s.runKnowledgeSearch);
  const clearSearch = useStore(s => s.clearKnowledgeSearch);

  const submit = (event: FormEvent<HTMLFormElement>): void => {
    event.preventDefault();
    void runSearch();
  };

  // The Clear search button unmounts with the search it clears, so focus moves to the field before it goes.
  const clear = (): void => {
    clearSearch();
    inputRef.current?.focus();
  };

  return (
    <form role="search" data-testid="knowledge-search-form" onSubmit={submit} style={{ padding: '10px 10px 0' }}>
      <Field label="Search" description={SEARCH_DESCRIPTION}>
        {control => (
          <Input {...control} ref={inputRef} type="search" data-testid="knowledge-search-input" value={draft} onChange={e => setDraft(e.target.value)} style={inputStyle} />
        )}
      </Field>
      <div style={{ display: 'flex', gap: 6, marginTop: 6 }}>
        <Button type="submit" data-testid="knowledge-search-submit" style={buttonStyle}>Search</Button>
        {searching && <Button data-testid="knowledge-search-clear" onClick={clear} style={buttonStyle}>Clear search</Button>}
      </div>
    </form>
  );
}
