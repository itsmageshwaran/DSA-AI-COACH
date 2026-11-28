import { useEffect, useState } from 'react';
import Editor, { loader } from '@monaco-editor/react';
import { RefreshCw } from 'lucide-react';
import { Button } from './Button';

interface CodeEditorProps {
  value: string;
  onChange: (value: string | undefined) => void;
  language?: string;
  theme?: 'vs-dark' | 'vs';
}

export function CodeEditor({
  value,
  onChange,
  language = 'python',
  theme = 'vs-dark',
}: CodeEditorProps) {
  const [monacoReady, setMonacoReady] = useState(false);
  const [fallbackActive, setFallbackActive] = useState(false);
  const [retryKey, setRetryKey] = useState(0);

  useEffect(() => {
    if (monacoReady || fallbackActive) return;

    let cancelled = false;
    const timer = window.setTimeout(() => {
      if (!cancelled) {
        setFallbackActive(true);
      }
    }, 2500);

    loader
      .init()
      .catch(() => {
        if (!cancelled) {
          setFallbackActive(true);
        }
      });

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [monacoReady, fallbackActive, retryKey]);

  const handleRetryMonaco = () => {
    setMonacoReady(false);
    setFallbackActive(false);
    setRetryKey((k) => k + 1);
  };

  if (fallbackActive && !monacoReady) {
    return (
      <div className="h-full w-full flex flex-col bg-background">
        <div className="px-3 py-1.5 bg-surface-muted/60 border-b border-border flex items-center justify-between gap-2 text-[11px] text-text-secondary">
          <span>Offline / Fallback code editor active (CDN rich editor unavailable).</span>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleRetryMonaco}
            className="h-6 px-2 text-[11px] gap-1"
          >
            <RefreshCw className="w-3 h-3" />
            <span>Retry Editor</span>
          </Button>
        </div>
        <textarea
          aria-label="Python code editor"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Tab') {
              e.preventDefault();
              const target = e.currentTarget;
              const start = target.selectionStart;
              const end = target.selectionEnd;
              const next = `${value.slice(0, start)}    ${value.slice(end)}`;
              onChange(next);
              requestAnimationFrame(() => {
                target.selectionStart = target.selectionEnd = start + 4;
              });
            }
          }}
          spellCheck={false}
          autoCapitalize="off"
          autoComplete="off"
          autoCorrect="off"
          className="flex-1 w-full resize-none bg-background text-text-primary font-mono text-[13.5px] leading-[1.65] p-4 focus:outline-none focus-ring custom-scrollbar"
        />
      </div>
    );
  }

  return (
    <Editor
      key={retryKey}
      height="100%"
      defaultLanguage={language}
      theme={theme}
      value={value}
      onChange={onChange}
      onMount={() => setMonacoReady(true)}
      loading={
        <div className="h-full w-full flex flex-col items-center justify-center gap-2 text-xs text-text-muted bg-background">
          <span>Loading code editor...</span>
        </div>
      }
      options={{
        minimap: { enabled: false },
        fontSize: 13.5,
        fontFamily: "'JetBrains Mono', 'Fira Code', 'Cascadia Code', monospace",
        lineHeight: 1.65,
        padding: { top: 14, bottom: 14 },
        scrollBeyondLastLine: false,
        smoothScrolling: true,
        cursorBlinking: 'smooth',
        cursorSmoothCaretAnimation: 'on',
        formatOnPaste: true,
        roundedSelection: true,
        wordWrap: 'on',
      }}
    />
  );
}
