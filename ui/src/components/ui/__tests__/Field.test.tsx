/**
 * AD-1202 1b: the stacked labelled field. The label is a real `<label for>`, so
 * the control is named by it and a click on it focuses the control; the
 * description and error are linked through `useField`. The checks read the
 * accessibility tree through Testing Library where it can answer; what it cannot
 * (an attribute's absence, the order of the children, the container's layout) is
 * asserted directly.
 */
import { describe, it, expect, afterEach } from 'vitest';
import { render, screen, cleanup } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { Field } from '../Field';

afterEach(() => {
  cleanup();
});

describe('Field', () => {
  it('the label is a label element for the control', () => {
    render(<Field label="Reason (optional)">{control => <input {...control} />}</Field>);

    const label = screen.getByText('Reason (optional)');
    const input = screen.getByLabelText('Reason (optional)');
    expect(label.tagName).toBe('LABEL');
    expect(input.tagName).toBe('INPUT');
    expect(input.id).not.toBe('');
    expect(label).toHaveAttribute('for', input.id);
  });

  it("the control's accessible name is the label text", () => {
    render(<Field label="Ambient volume">{control => <input {...control} type="range" />}</Field>);

    const slider = screen.getByRole('slider', { name: 'Ambient volume' });
    expect(slider).toHaveAccessibleName('Ambient volume');
    expect(slider).toHaveAttribute('aria-labelledby', screen.getByText('Ambient volume').id);
  });

  it('description then error are linked, with aria-invalid', () => {
    const { rerender } = render(
      <Field label="Voice" description="Used for browser speech." error="Pick one">
        {control => <select {...control}><option>Ada</option></select>}
      </Field>,
    );

    const select = screen.getByLabelText('Voice');
    expect(select).toHaveAccessibleDescription('Used for browser speech. Pick one');
    expect(select).toHaveAttribute('aria-invalid', 'true');
    const ids = (select.getAttribute('aria-describedby') ?? '').split(' ');
    expect(ids).toHaveLength(2);
    expect(document.getElementById(ids[0])).toHaveTextContent('Used for browser speech.');
    expect(document.getElementById(ids[1])).toHaveTextContent('Pick one');

    rerender(
      <Field label="Voice" description="Used for browser speech.">
        {control => <select {...control}><option>Ada</option></select>}
      </Field>,
    );
    expect(screen.getByLabelText('Voice')).toHaveAccessibleDescription('Used for browser speech.');
    expect(screen.getByLabelText('Voice')).not.toHaveAttribute('aria-invalid');

    rerender(
      <Field label="Voice" error="Pick one">
        {control => <select {...control}><option>Ada</option></select>}
      </Field>,
    );
    expect(screen.getByLabelText('Voice')).toHaveAccessibleDescription('Pick one');
    expect(screen.getByLabelText('Voice')).toHaveAttribute('aria-invalid', 'true');
  });

  it('no description and no error: no aria-describedby, no aria-invalid, no extra elements', () => {
    const { container, rerender } = render(<Field label="Name">{control => <input {...control} />}</Field>);

    const field = container.firstElementChild as HTMLElement;
    expect(container.children).toHaveLength(1);
    expect(field.children).toHaveLength(2);
    expect(screen.getByLabelText('Name')).not.toHaveAttribute('aria-describedby');
    expect(screen.getByLabelText('Name')).not.toHaveAttribute('aria-invalid');

    rerender(<Field label="Name" description="" error="">{control => <input {...control} />}</Field>);
    expect(container.firstElementChild?.children).toHaveLength(2);   // an empty string is no description and no error
    expect(screen.getByLabelText('Name')).not.toHaveAttribute('aria-describedby');
    expect(screen.getByLabelText('Name')).not.toHaveAttribute('aria-invalid');
  });

  it('stacked order: label, control, description, error; column container', () => {
    const { container, rerender } = render(
      <Field label="Name" description="Shown to the crew" error="Must not be empty">
        {control => <input {...control} />}
      </Field>,
    );

    const field = container.firstElementChild as HTMLElement;
    expect(Array.from(field.children).map(child => child.tagName)).toEqual(['LABEL', 'INPUT', 'DIV', 'DIV']);
    expect(field.children[2]).toHaveTextContent('Shown to the crew');
    expect(field.children[3]).toHaveTextContent('Must not be empty');
    expect(field.style.display).toBe('flex');
    expect(field.style.flexDirection).toBe('column');
    expect(field.style.gap).toBe('4px');

    rerender(
      <Field label="Name" style={{ gap: 12, marginBottom: 8 }}>
        {control => <input {...control} />}
      </Field>,
    );
    expect(container.firstElementChild).toBe(field);
    expect(field.style.display).toBe('flex');
    expect(field.style.gap).toBe('12px');   // the caller's style lands after the layout
    expect(field.style.marginBottom).toBe('8px');
  });

  it('two Fields never share an id', () => {
    render(
      <>
        <Field label="First" description="d1" error="e1">{control => <input {...control} />}</Field>
        <Field label="Second" description="d2" error="e2">{control => <input {...control} />}</Field>
      </>,
    );

    const ids = Array.from(document.querySelectorAll('[id]')).map(el => el.id);
    expect(ids).toHaveLength(8);
    expect(new Set(ids).size).toBe(ids.length);
    expect(screen.getByLabelText('First')).toHaveAccessibleDescription('d1 e1');
    expect(screen.getByLabelText('Second')).toHaveAccessibleDescription('d2 e2');
  });

  it('clicking the label focuses the control; the control carries data-hxi-focus', async () => {
    const user = userEvent.setup();
    render(<Field label="Reason (optional)">{control => <input {...control} />}</Field>);

    const input = screen.getByLabelText('Reason (optional)');
    expect(input).not.toHaveFocus();
    await user.click(screen.getByText('Reason (optional)'));
    expect(input).toHaveFocus();
    expect(input).toHaveAttribute('data-hxi-focus', '');
  });
});
