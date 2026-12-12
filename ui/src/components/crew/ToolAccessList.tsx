/* AD-1312 S1b: the tools the ship resolves for a crew member, read-only. The quarters' Service tab and Personnel's
 * Service Record show this one list. `null`: the record did not say, which is not the same as no tools. */
const TOOL_ACCESS_NOTE = 'Tools at read access or higher, as the service record resolves them from rank, '
  + 'department and explicit grants. The permission level and the deciding rule are not reported here.';

export function ToolAccessList({ tools }: { tools: string[] | null }): React.JSX.Element {
  if (tools === null) {
    return (
      <div data-testid="tool-access" style={{ fontSize: 11, color: '#555568', padding: '2px 0' }}>
        Tool access not reported.
      </div>
    );
  }
  return (
    <div data-testid="tool-access">
      <div style={{ fontSize: 10, color: '#666680', letterSpacing: 1, margin: '6px 0 4px' }}>
        TOOL ACCESS ({tools.length})
      </div>
      <div style={{ color: '#555568', fontSize: 9, lineHeight: 1.4, marginBottom: 4 }}>{TOOL_ACCESS_NOTE}</div>
      {tools.length === 0 ? (
        <div data-testid="tool-access-empty" style={{ fontSize: 11, color: '#555568', padding: '2px 0' }}>
          No tools at read access or higher were resolved.
        </div>
      ) : (
        tools.map((id) => (
          <div key={id} data-testid={`tool-access-${id}`} style={{ fontSize: 11, color: '#c8c8d4', padding: '2px 0' }}>
            {id}
          </div>
        ))
      )}
    </div>
  );
}
