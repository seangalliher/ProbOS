/**
 * AD-1202 1a: field accessibility wiring. A Settings field's label is a `div`
 * next to its control, which a screen reader announces as unlabelled. `useField`
 * ties them with `aria-labelledby`/`aria-describedby`, so no element and no
 * pixel changes. The checks read the accessibility tree through Testing Library
 * where it can answer (a control's name, its description, a group's name); what
 * it cannot, such as an attribute's absence, the order of the ids and the shape
 * of the returned props, is asserted directly.
 */
import { describe, it, expect, afterEach } from 'vitest';
import { render, renderHook, screen, cleanup } from '@testing-library/react';

import { useField } from '../useField';

afterEach(() => {
  cleanup();
});

function TextField({ label = 'Name', description, error }: { label?: string; description?: string; error?: string }) {
  const field = useField({ hasDescription: description !== undefined, hasError: error !== undefined });
  return (
    <div>
      <div id={field.labelId}>{label}</div>
      <input {...field.controlProps} />
      {description !== undefined && <div id={field.descriptionId}>{description}</div>}
      {error !== undefined && <div id={field.errorId}>{error}</div>}
    </div>
  );
}

describe('useField', () => {
  it('a control named by its label', () => {
    render(<TextField label="Camera name" />);

    const input = screen.getByLabelText('Camera name');
    expect(input.tagName).toBe('INPUT');
    expect(screen.getByRole('textbox', { name: 'Camera name' })).toBe(input);
  });

  it('description linked', () => {
    render(<TextField description="Shown to the crew" />);

    expect(screen.getByLabelText('Name')).toHaveAccessibleDescription('Shown to the crew');
  });

  it('error linked after the description, with aria-invalid', () => {
    const { rerender } = render(<TextField description="Shown to the crew" error="Must not be empty" />);

    const input = screen.getByLabelText('Name');
    expect(input).toHaveAccessibleDescription('Shown to the crew Must not be empty');
    expect(input).toHaveAttribute('aria-invalid', 'true');
    const ids = (input.getAttribute('aria-describedby') ?? '').split(' ');
    expect(ids).toHaveLength(2);
    expect(document.getElementById(ids[0])).toHaveTextContent('Shown to the crew');
    expect(document.getElementById(ids[1])).toHaveTextContent('Must not be empty');

    rerender(<TextField error="Must not be empty" />);
    expect(screen.getByLabelText('Name')).toHaveAccessibleDescription('Must not be empty');
    expect(screen.getByLabelText('Name')).toHaveAttribute('aria-invalid', 'true');
  });

  it('no description and no error: no aria-describedby, no aria-invalid', () => {
    render(<TextField />);

    const input = screen.getByLabelText('Name');
    expect(input).not.toHaveAttribute('aria-describedby');
    expect(input).not.toHaveAttribute('aria-invalid');

    const { result } = renderHook(() => useField({ hasDescription: false, hasError: false }));
    expect(result.current.descriptionId).toBeUndefined();
    expect(result.current.errorId).toBeUndefined();
    expect(result.current.controlProps).toStrictEqual({ 'aria-labelledby': result.current.labelId });
    expect(result.current.groupProps).toStrictEqual({ role: 'group', 'aria-labelledby': result.current.labelId });
  });

  it('group props name a set of option buttons', () => {
    function Voices() {
      const field = useField({ hasDescription: true, hasError: false });
      return (
        <div>
          <div id={field.labelId}>Voice</div>
          <div {...field.groupProps}>
            <button type="button">Ada</button>
            <button type="button">Ben</button>
          </div>
          <div id={field.descriptionId}>Pick one</div>
        </div>
      );
    }
    render(<Voices />);

    const group = screen.getByRole('group', { name: 'Voice' });
    expect(group).toHaveAccessibleDescription('Pick one');
    expect(group).not.toHaveAttribute('aria-invalid');
  });

  it('two fields never share an id', () => {
    render(
      <>
        <TextField label="First" description="d1" error="e1" />
        <TextField label="Second" description="d2" error="e2" />
      </>,
    );

    const ids = Array.from(document.querySelectorAll('[id]')).map(el => el.id);
    expect(ids).toHaveLength(6);
    expect(new Set(ids).size).toBe(ids.length);
    expect(screen.getByLabelText('First')).toHaveAccessibleDescription('d1 e1');
    expect(screen.getByLabelText('Second')).toHaveAccessibleDescription('d2 e2');
  });
});
