/** AD-1021 (completion): MonacoSurface — the lazy-loaded @monaco-editor/react
 *  (MIT) engine wrapper. The ONLY module importing monaco-editor, so the heavy
 *  core is confined to the dynamic-import boundary (CodeWorkstation lazy-imports
 *  this file) and the `monaco-vendor` Vite chunk — never the main HXI bundle.
 *  Self-hosted (local-first: NO CDN loader) via loader.config({ monaco }).
 *  Viewer/scratch only: NO LSP, NO IntelliSense, NO file tree, NO extensions.
 */
import { Editor, loader } from '@monaco-editor/react';
import * as monaco from 'monaco-editor';
// monaco-editor 0.56+ exports "./*" as "./esm/vs/*.js", so the worker is "monaco-editor/editor/editor.worker".
import EditorWorker from 'monaco-editor/editor/editor.worker?worker';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
(self as any).MonacoEnvironment = { getWorker: () => new EditorWorker() };
// BF-1008 batch F: every worker label gets the generic editor worker and this surface has no IntelliSense,
// so switch off the worker-backed language features before any model exists (otherwise each provider's
// request rejects with "Missing requestHandler or method"). typescript/javascript/css/html colour is Monarch;
// JSON's tokenizer is a mode feature, so it stays on.
monaco.typescript.typescriptDefaults.setModeConfiguration({});
monaco.typescript.javascriptDefaults.setModeConfiguration({});
monaco.css.cssDefaults.setModeConfiguration({});
monaco.html.htmlDefaults.setModeConfiguration({});
monaco.json.jsonDefaults.setModeConfiguration({ tokens: true });
loader.config({ monaco });

export interface MonacoSurfaceProps {
  value: string;
  language: string;
  readOnly: boolean;
  onChange?: (value: string) => void;
}

export default function MonacoSurface({ value, language, readOnly, onChange }: MonacoSurfaceProps): React.ReactElement {
  return (
    <div data-testid="workstation-monaco" style={{ height: '100%', minHeight: 0 }}>
      <Editor
        value={value}
        language={language}
        theme="vs-dark"
        height="100%"
        onChange={(v) => onChange?.(v ?? '')}
        options={{ readOnly, minimap: { enabled: false }, scrollBeyondLastLine: false, fontSize: 12, fontFamily: "'JetBrains Mono', monospace", wordWrap: 'on', automaticLayout: true }}
      />
    </div>
  );
}
