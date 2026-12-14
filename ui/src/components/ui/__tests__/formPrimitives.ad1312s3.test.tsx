/**
 * AD-1312 S3 (S3-D1, S3-D18): the shared Input, Select and Range. Each renders one native element with no wrapper. The
 * caller's style lands on the defaults, and border-box and the 24 px width and height floors land last, so no caller can
 * shrink them. A name is required by type (the last case: `npx tsc -b` is its proof). Controls are driven with real
 * user-event, and every style is read back from the rendered element. AD-1312 S4 (S4-D13) adds the Textarea, which follows the
 * same rules.
 */
import { createRef, useState } from 'react';
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, cleanup } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { Field } from '../Field';
import { Input } from '../Input';
import { Range } from '../Range';
import { Select } from '../Select';
import { Textarea } from '../Textarea';
import { useField } from '../useField';

afterEach(() => {
  cleanup();
});

function LabelledInput({ label }: { label: string }) {
  const field = useField({ hasDescription: false, hasError: false });
  return (
    <div>
      <span id={field.labelId}>{label}</span>
      <Input {...field.controlProps} />
    </div>
  );
}

function RankSelect({ onPick }: { onPick: (value: string) => void }) {
  const [value, setValue] = useState('ensign');
  return (
    <Select
      aria-label="Rank"
      value={value}
      onChange={event => {
        setValue(event.target.value);
        onPick(event.target.value);
      }}
    >
      <option value="ensign">Ensign</option>
      <option value="senior">Senior</option>
    </Select>
  );
}

describe('Input', () => {
  it('Input renders exactly one input and no wrapper', () => {
    const { container } = render(<Input aria-label="Name" />);

    expect(container.children).toHaveLength(1);
    const input = container.firstElementChild as HTMLElement;
    expect(input.tagName).toBe('INPUT');
    expect(input).toHaveAttribute('data-hxi-focus', '');
    expect(input).toHaveAttribute('type', 'text');
  });

  it("Input lands the caller's style on the defaults and the floors last", () => {
    const { rerender } = render(
      <Input aria-label="Name" style={{ minHeight: 10, minWidth: 10, boxSizing: 'content-box', width: 180 }} />,
    );

    const input = screen.getByRole('textbox', { name: 'Name' });
    expect(input.style.minHeight).toBe('24px');
    expect(input.style.minWidth).toBe('24px');
    expect(input.style.boxSizing).toBe('border-box');
    expect(input.style.width).toBe('180px');
    expect(input.style.maxWidth).toBe('100%');

    rerender(<Input aria-label="Name" style={{ maxWidth: 320 }} />);
    expect(screen.getByRole('textbox', { name: 'Name' }).style.maxWidth).toBe('320px');   // the default yields to the caller
  });

  it('Input keeps the role of its type', () => {
    const roles = [['text', 'textbox'], ['number', 'spinbutton'], ['search', 'searchbox']] as const;

    for (const [type, role] of roles) {
      const { unmount } = render(<Input type={type} aria-label={`A ${type} field`} />);

      const input = screen.getByRole(role, { name: `A ${type} field` });
      expect(input).toHaveAttribute('type', type);
      unmount();
    }
  });

  it('Input is named through Field and through useField, keeps native disabled, and forwards its ref', () => {
    const field = render(<Field label="Reason">{control => <Input {...control} />}</Field>);

    const named = screen.getByLabelText('Reason');
    expect(named.tagName).toBe('INPUT');
    expect(screen.getByText('Reason')).toHaveAttribute('for', named.id);
    field.unmount();

    const hook = render(<LabelledInput label="Search things" />);
    expect(screen.getByRole('textbox', { name: 'Search things' })).toHaveAccessibleName('Search things');
    hook.unmount();

    const disabled = render(<Input aria-label="Locked" disabled />);
    expect(screen.getByRole('textbox', { name: 'Locked' })).toBeDisabled();
    disabled.unmount();

    const ref = createRef<HTMLInputElement>();
    render(<Input aria-label="With ref" ref={ref} />);
    expect(ref.current).toBe(screen.getByRole('textbox', { name: 'With ref' }));
  });
});

describe('Select', () => {
  it('Select renders one select with its options, controlled, with the same floors and names', async () => {
    const user = userEvent.setup();
    const onPick = vi.fn();
    const controlled = render(<RankSelect onPick={onPick} />);

    expect(controlled.container.children).toHaveLength(1);
    const select = screen.getByRole('combobox', { name: 'Rank' });
    expect(select.tagName).toBe('SELECT');
    expect(select).toHaveAttribute('data-hxi-focus', '');
    expect(screen.getAllByRole('option')).toHaveLength(2);
    expect(select).toHaveValue('ensign');
    await user.selectOptions(select, 'senior');
    expect(onPick).toHaveBeenCalledTimes(1);
    expect(onPick).toHaveBeenCalledWith('senior');
    expect(select).toHaveValue('senior');
    controlled.unmount();

    const hostile = render(
      <Select aria-label="Hostile" style={{ minHeight: 10, minWidth: 10, boxSizing: 'content-box' }}>
        <option value="a">A</option>
      </Select>,
    );
    const styled = screen.getByRole('combobox', { name: 'Hostile' });
    expect(styled.style.minHeight).toBe('24px');
    expect(styled.style.minWidth).toBe('24px');
    expect(styled.style.boxSizing).toBe('border-box');
    expect(styled.style.maxWidth).toBe('100%');
    hostile.unmount();

    const field = render(
      <Field label="Voice">{control => <Select {...control}><option value="ada">Ada</option></Select>}</Field>,
    );
    expect(screen.getByLabelText('Voice').tagName).toBe('SELECT');
    expect(screen.getByRole('combobox', { name: 'Voice' })).toHaveAccessibleName('Voice');
    field.unmount();

    render(<Select aria-label="Locked" disabled><option value="a">A</option></Select>);
    expect(screen.getByRole('combobox', { name: 'Locked' })).toBeDisabled();
  });
});

describe('Range', () => {
  it('Range renders one range input from numeric min, max and step, and a type passed through a cast is ignored', () => {
    const plain = render(<Range aria-label="Level" min={0} max={1} step={0.05} />);

    expect(plain.container.children).toHaveLength(1);
    const slider = screen.getByRole('slider', { name: 'Level' });
    expect(slider.tagName).toBe('INPUT');
    expect(slider).toHaveAttribute('type', 'range');
    expect(slider).toHaveAttribute('min', '0');
    expect(slider).toHaveAttribute('max', '1');
    expect(slider).toHaveAttribute('step', '0.05');
    plain.unmount();

    render(<Range aria-label="Level" min={0} max={1} step={0.05} {...({ type: 'text' } as object)} />);
    expect(screen.getByRole('slider', { name: 'Level' })).toHaveAttribute('type', 'range');
  });

  it('Range lands the floors last and passes aria-valuetext', () => {
    const hostile = render(
      <Range
        aria-label="Level"
        min={0}
        max={1}
        step={0.05}
        aria-valuetext="40%"
        style={{ minHeight: 10, minWidth: 10, boxSizing: 'content-box', maxWidth: 240 }}
      />,
    );

    const slider = screen.getByRole('slider', { name: 'Level' });
    expect(slider.style.minHeight).toBe('24px');
    expect(slider.style.minWidth).toBe('24px');
    expect(slider.style.boxSizing).toBe('border-box');
    expect(slider.style.maxWidth).toBe('240px');
    expect(slider).toHaveAttribute('aria-valuetext', '40%');
    hostile.unmount();

    render(<Field label="Ambient volume">{control => <Range {...control} min={0} max={1} step={0.05} />}</Field>);
    expect(screen.getByRole('slider', { name: 'Ambient volume' })).toHaveAccessibleName('Ambient volume');
  });
});

describe('the name and the numbers are required by type', () => {
  it('a field without a name, and a Range without min, max or step, is a type error', () => {
    // Never called: `npx tsc -b` is the proof. Each line below would render a field with no name or no numbers.
    const typeErrors = (): React.JSX.Element[] => [
      // @ts-expect-error a name is required
      <Input />,
      // @ts-expect-error a name is required
      <Select />,
      // @ts-expect-error min, max and step are required
      <Range aria-label="x" min={0} max={1} />,
    ];

    expect(typeof typeErrors).toBe('function');
  });
});

describe('Range', () => {
  it('Range with no style from the caller keeps the default maxWidth of 100%', () => {
    render(<Range aria-label="Level" min={0} max={1} step={0.05} />);

    const slider = screen.getByRole('slider', { name: 'Level' });
    // Premise: the style is applied (the floor is there), so a default that is missing is missing from the element.
    expect(slider.style.minWidth).toBe('24px');
    expect(slider.style.maxWidth).toBe('100%');
  });
});

describe('Textarea', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('6.11-1 Textarea renders one textarea and no wrapper, and the floors land last over a hostile style', () => {
    const { container } = render(
      <Textarea aria-label="Notes" style={{ minHeight: 10, minWidth: 10, boxSizing: 'content-box' }} />,
    );

    expect(container.children).toHaveLength(1);
    const area = screen.getByRole('textbox', { name: 'Notes' });
    expect(area).toBe(container.firstElementChild);
    expect(area.tagName).toBe('TEXTAREA');
    expect(area).toHaveAttribute('data-hxi-focus', '');
    expect(area.style.minHeight).toBe('24px');
    expect(area.style.minWidth).toBe('24px');
    expect(area.style.boxSizing).toBe('border-box');
    expect(area.style.maxWidth).toBe('100%');   // the default, kept because the caller's style names none
  });
});
