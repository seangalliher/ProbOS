/** BF-1140 (#2034 F370): the shared renderer of an agent's Markdown. The real component and the real react-markdown,
 *  wrapped only to count how often a text is read. */
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('react-markdown', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-markdown')>();
  return { ...actual, default: vi.fn(actual.default) };
});

import Markdown from 'react-markdown';
import indexHtml from '../../../../index.html?raw';
import { AgentMarkdown } from '../AgentMarkdown';

const REMOTE = 'https://evil.example/p.png?d=1';

beforeEach(() => { vi.mocked(Markdown).mockClear(); });
afterEach(() => { cleanup(); });

describe('BF-1140 images', () => {
  it.each([
    ['inline', `![chart](${REMOTE})`, REMOTE],
    ['full reference', `![chart][pic]\n\n[pic]: ${REMOTE}`, REMOTE],
    ['collapsed reference', `![chart][]\n\n[chart]: ${REMOTE}`, REMOTE],
    ['shortcut reference', `![chart]\n\n[chart]: ${REMOTE}`, REMOTE],
    ['protocol-relative', '![chart](//evil.example/p.png)', '//evil.example/p.png'],
    ['on the vessel', '![chart](/api/attachments/abc)', '/api/attachments/abc'],
  ])('M-1 an image is a link with its alt text: %s', (_form, text, address) => {
    const { container } = render(<AgentMarkdown text={text} />);
    expect(container.querySelector('img')).toBeNull();
    expect(screen.getByRole('link', { name: 'chart' })).toHaveAttribute('href', address);
  });

  it.each([
    ['data', '![chart](data:image/png;base64,AAAA)'],
    ['blob', '![chart](blob:http://localhost/x)'],
    ['javascript', '![chart](javascript:alert(1))'],
  ])('M-2 an image whose address is refused is its alt text alone: %s', (_protocol, text) => {
    const { container } = render(<AgentMarkdown text={text} />);
    expect(container.querySelector('img, a')).toBeNull();
    expect(container).toHaveTextContent(/^chart$/);
  });

  it.each([
    ['an image', `<img src="${REMOTE}" onerror="alert(1)">`],
    ['an image in a sentence', `See <img src="${REMOTE}"> here`],
    ['a script', '<script>alert(1)</script>'],
  ])('M-3 raw HTML stays text: %s', (_kind, text) => {
    const { container } = render(<AgentMarkdown text={text} />);
    expect(container.querySelector('img, script')).toBeNull();
    expect(container.textContent).toBe(text);
  });

  it('M-4 an image without an alt text is a link that says image', () => {
    render(<AgentMarkdown text={`![](${REMOTE})`} />);
    expect(screen.getByRole('link', { name: 'image' })).toHaveAttribute('href', REMOTE);
  });

  it('M-5 an image inside a link is its alt text in that link', () => {
    const { container } = render(<AgentMarkdown text={`[![chart](${REMOTE})](https://docs.example/a)`} />);
    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelectorAll('a')).toHaveLength(1);
    expect(screen.getByRole('link', { name: 'chart' })).toHaveAttribute('href', 'https://docs.example/a');
  });
});

describe('BF-1140 links', () => {
  it('M-6 a link opens in a new tab and tells the page nothing', () => {
    render(<AgentMarkdown text="[web](https://docs.example/a) [mail](mailto:a@docs.example) [vessel](/api/x)" />);
    const links = screen.getAllByRole('link');
    expect(links.map((link) => link.getAttribute('href')))
      .toEqual(['https://docs.example/a', 'mailto:a@docs.example', '/api/x']);
    for (const link of links) {
      expect(link).toHaveAttribute('target', '_blank');
      expect(link).toHaveAttribute('rel', 'noopener noreferrer');
    }
  });

  it.each([
    ['javascript', '[go](javascript:alert(1))'],
    ['data', '[go](data:text/html,x)'],
    ['ftp', '[go](ftp://host.example/a)'],
  ])('M-7 a link whose address is refused is its text alone: %s', (_protocol, text) => {
    const { container } = render(<AgentMarkdown text={text} />);
    expect(container.querySelector('a')).toBeNull();
    expect(container).toHaveTextContent(/^go$/);
  });

  it('M-14 the page asks the browser not to look up the hosts of its links', () => {
    expect(indexHtml).toMatch(/<meta http-equiv="x-dns-prefetch-control" content="off" \/>/);
  });
});

describe('BF-1140 formatting', () => {
  it('M-8 headings, emphasis, code, lists, quotes and rules render, and a list keeps its first number', () => {
    const { container } = render(<AgentMarkdown
      text={'## Plan\n\n**Bold** and *soft*, `code`.\n\n- a\n- b\n\n3. third\n4. fourth\n\n> quoted\n\n---'}
    />);
    expect(screen.getByRole('heading', { level: 2 })).toHaveTextContent('Plan');
    expect(screen.getByText('Bold').tagName).toBe('STRONG');
    expect(screen.getByText('soft').tagName).toBe('EM');
    expect(screen.getByText('code').tagName).toBe('CODE');
    expect(screen.getAllByRole('listitem')).toHaveLength(4);
    expect(container.querySelector('ol')).toHaveAttribute('start', '3');
    expect(container.querySelector('blockquote')).toHaveTextContent('quoted');
    expect(container.querySelector('hr')).not.toBeNull();
  });

  it.each([
    ['a line feed', 'one\ntwo'],
    ['a carriage return and a line feed', 'one\r\ntwo'],
    ['a hard break', 'one  \ntwo'],
    ['inside bold', '**one\ntwo**'],
    ['inside an image', `![one\ntwo](${REMOTE})`],
    ['inside a linked image', `[![one\ntwo](${REMOTE})](https://docs.example/a)`],
  ])('M-9 a line break in a message is one break: %s', (_kind, text) => {
    const { container } = render(<AgentMarkdown text={text} />);
    expect(container.querySelectorAll('p')).toHaveLength(1);
    expect(container.querySelectorAll('br')).toHaveLength(1);
    expect(container.querySelector('p')!.textContent).toBe('one\ntwo');
  });

  it('M-10 a line break in a document flows', () => {
    const { container } = render(<AgentMarkdown text={`one\ntwo ![three\nfour](${REMOTE})`} asDocument />);
    expect(container.querySelectorAll('p')).toHaveLength(1);
    expect(container.querySelector('p')!.textContent).toBe('one\ntwo three\nfour');
    expect(container.querySelectorAll('br')).toHaveLength(0);
  });

  it('M-11 paragraphs are blocks a gap apart, and the bubble around them cannot turn line breaks into blank lines', () => {
    const { container } = render(<div style={{ whiteSpace: 'pre-wrap' }}><AgentMarkdown text={'one\n\ntwo'} /></div>);
    expect(container.querySelectorAll('p')).toHaveLength(2);
    expect(container.querySelectorAll('br')).toHaveLength(0);
    const root = container.querySelector('p')!.parentElement!;
    expect(root.style.whiteSpace).toBe('normal');
    expect(root.style.display).toBe('flex');
  });

  it('M-12 a code block keeps its lines and scrolls in its own box; a code span has the background instead', () => {
    const { container } = render(<AgentMarkdown text={'```py\nfirst\nsecond\n```\n\nand `span`'} />);
    const block = container.querySelector('pre')!;
    expect(block.textContent).toBe('first\nsecond\n');
    expect(block.querySelector('br')).toBeNull();
    expect(block.style.overflowX).toBe('auto');
    expect(block.querySelector('code')!.style.background).toBe('');
    expect(screen.getByText('span').style.background).not.toBe('');
  });

  it('M-13 a mounted text is read again only when it changes', () => {
    const view = render(<AgentMarkdown text="**one**" />);
    expect(Markdown).toHaveBeenCalledTimes(1);
    view.rerender(<AgentMarkdown text="**one**" />);
    expect(Markdown).toHaveBeenCalledTimes(1);
    view.rerender(<AgentMarkdown text="**two**" />);
    expect(Markdown).toHaveBeenCalledTimes(2);
  });
});
