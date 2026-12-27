/** BF-1143 (#2034 F279): the line that says a Ward Room write was not taken. It can repeat his words or carry an answer, so
 *  it wraps, keeps their lines, and scrolls in its own box when it is long. */
export function UnsentLine({ text, testId }: { text: string; testId: string }) {
  return (
    <div
      role="status"
      data-testid={testId}
      style={{
        flex: '1 1 100%',
        minWidth: 0,
        maxHeight: 96,
        overflowY: 'auto',
        whiteSpace: 'pre-wrap',
        overflowWrap: 'anywhere',
        color: '#f0b060',
        fontSize: 11,
      }}
    >
      {text}
    </div>
  );
}
