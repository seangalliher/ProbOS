/** BF-1140 (#2034 F370): the shared renderer of Markdown that an agent wrote, on react-markdown.
 *
 *  A model can be led to write an image whose address carries what it knows, and a browser asks for an image as soon as
 *  it is shown. So an image in Markdown becomes a link with its alt text, and its address is asked for by a click. Links
 *  open in a new tab; an address react-markdown refuses (`defaultUrlTransform`) leaves its text alone. Raw HTML stays
 *  text while no plugin parses it: do not add `rehype-raw`. */
import { memo, type CSSProperties, type ReactNode } from 'react';
import Markdown, { type Components, type Options } from 'react-markdown';
import { font } from './tokens';

/** What this file reads of a Markdown syntax-tree node (mdast; its types are not a dependency of ours). */
interface MarkdownNode {
  type: string;
  value?: string;
  alt?: string | null;
  children?: MarkdownNode[];
}

/** Turns each image into a link, and, when `keepBreaks`, each line break inside a text into a hard one. Links do not
 *  nest, so an image inside a link is its words alone. An image's words are treated as any other text. */
function rewrite(node: MarkdownNode, keepBreaks: boolean, inLink = false): void {
  if (!node.children) return;
  const linked = inLink || node.type === 'link' || node.type === 'linkReference';
  node.children = node.children.flatMap((child): MarkdownNode[] => {
    if (child.type === 'image' || child.type === 'imageReference') {
      const words: MarkdownNode = { type: 'text', value: child.alt?.trim() || 'image' };
      const link = { ...child, type: child.type === 'image' ? 'link' : 'linkReference', children: [words] };
      rewrite(link, keepBreaks);
      return linked ? link.children : [link];
    }
    if (keepBreaks && child.type === 'text' && child.value) {
      return child.value.split(/\r\n|\r|\n/).flatMap((value, index): MarkdownNode[] => (
        index === 0 ? [{ type: 'text', value }] : [{ type: 'break' }, { type: 'text', value }]
      ));
    }
    rewrite(child, keepBreaks, linked);
    return [child];
  });
}

const MESSAGE_PLUGINS: Options['remarkPlugins'] = [() => (tree: MarkdownNode) => rewrite(tree, true)];
const DOCUMENT_PLUGINS: Options['remarkPlugins'] = [() => (tree: MarkdownNode) => rewrite(tree, false)];

const LINK = '#88a4c8';
const STRONG = '#f0d0a0';
const CODE_BACKGROUND = 'rgba(240, 176, 96, 0.1)';

/** The page resets every margin and padding (index.html), so the gap is what separates blocks. */
const STACK: CSSProperties = { display: 'flex', flexDirection: 'column', gap: 8 };
/** `white-space` is set here because a chat bubble around this text can be `pre-wrap`, which would show the line breaks
 *  between the blocks as blank lines. */
const ROOT: CSSProperties = { ...STACK, whiteSpace: 'normal', overflowWrap: 'anywhere' };
const LIST: CSSProperties = { margin: 0, paddingLeft: 20 };

const BLOCKS: Components = {
  a: ({ href, title, children }) => (href
    ? <a href={href} title={title} target="_blank" rel="noopener noreferrer" style={{ color: LINK }}>{children}</a>
    : <>{children}</>),
  strong: ({ children }) => <strong style={{ color: STRONG }}>{children}</strong>,
  ul: ({ children }) => <ul style={LIST}>{children}</ul>,
  ol: ({ start, children }) => <ol start={start} style={LIST}>{children}</ol>,
  li: ({ children }) => <li style={{ margin: '2px 0' }}>{children}</li>,
  blockquote: ({ children }) => (
    <blockquote style={{ ...STACK, margin: 0, paddingLeft: 10, borderLeft: '2px solid rgba(136, 164, 200, 0.35)' }}>
      {children}
    </blockquote>
  ),
  hr: () => <hr style={{ width: '100%', margin: 0, border: 'none', borderTop: '1px solid rgba(136, 164, 200, 0.15)' }} />,
  pre: ({ children }) => (
    <pre style={{
      margin: 0, padding: '6px 8px', borderRadius: 4, background: CODE_BACKGROUND, fontFamily: font.mono, fontSize: 12,
      overflowX: 'auto', whiteSpace: 'pre', overflowWrap: 'normal',
    }}>
      {children}
    </pre>
  ),
  // The text of a code block that is not empty ends with a line break; a code span holds none. The box of a block is
  // its `pre`. An empty block takes the look of a span.
  code: ({ children }) => (String(children).endsWith('\n')
    ? <code style={{ fontFamily: 'inherit' }}>{children}</code>
    : <code style={{ background: CODE_BACKGROUND, padding: '1px 4px', borderRadius: 3, fontSize: 12 }}>{children}</code>),
};

function heading(Tag: 'h1' | 'h2' | 'h3' | 'h4' | 'h5' | 'h6', fontSize: number | string) {
  return ({ children }: { children?: ReactNode }) => (
    <Tag style={{ fontSize, margin: 0, color: STRONG }}>{children}</Tag>
  );
}

/** In a message the headings are small; a document keeps the browser's sizes. */
const MESSAGE: Components = {
  ...BLOCKS,
  h1: heading('h1', 15),
  h2: heading('h2', 14),
  h3: heading('h3', 13),
  h4: heading('h4', 'inherit'),
  h5: heading('h5', 'inherit'),
  h6: heading('h6', 'inherit'),
};

interface Props {
  text: string;
  /** A document, not a message: a single line break flows, as Markdown says, and headings keep their sizes. */
  asDocument?: boolean;
}

function AgentMarkdownBody({ text, asDocument = false }: Props) {
  return (
    <div style={ROOT}>
      <Markdown
        remarkPlugins={asDocument ? DOCUMENT_PLUGINS : MESSAGE_PLUGINS}
        components={asDocument ? BLOCKS : MESSAGE}
      >
        {text}
      </Markdown>
    </div>
  );
}

/** Memoized: a crew room renders its rows again on each keystroke, and an instance that stays mounted with the same props
 *  does not read its text again. */
export const AgentMarkdown = memo(AgentMarkdownBody);
