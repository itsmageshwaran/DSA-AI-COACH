import { useState } from 'react';
import { Play, CheckCircle2, XCircle, Sparkles, ShieldCheck, RotateCcw, Code2 } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { MissMinutesMascot } from '../components/miss-minutes/MissMinutesMascot';
import type { MissMinutesMood } from '../components/miss-minutes/MissMinutesMascot';
import { formatInlineText } from '../lib/inlineMarkdown';
import { cn } from '../lib/utils';

interface JsConceptLesson {
  id: 'closures' | 'callbacks-vs-promises' | 'async-await' | 'event-loop' | 'hoisting';
  title: string;
  tag: string;
  summary: string;
  code: string;
  choices: string[];
  correctOutput: string;
  explanation: string;
  missMinutesTip: string;
}

const JS_LESSONS: JsConceptLesson[] = [
  {
    id: 'closures',
    title: 'Closures & Loop Scoping',
    tag: 'Lexical Scope',
    summary: 'Functions retain references to their lexical environment even after the outer function returns. Notice how var (function-scoped) differs from let (block-scoped per iteration).',
    code: `function buildCounters() {
  const fns = [];
  for (var i = 0; i < 3; i++) {
    fns.push(() => i);
  }
  return fns.map(fn => fn());
}
console.log(buildCounters().join(","));`,
    choices: ['0,1,2', '3,3,3', '0,0,0', 'undefined,undefined,undefined'],
    correctOutput: '3,3,3',
    explanation: 'Because `var i` is function-scoped, all three arrow closures capture the exact same `i` binding. After the loop exits, `i` is `3`, so every call returns `3`. Switching `var` to `let` creates a fresh binding per iteration and logs `0,1,2`.',
    missMinutesTip: 'Think about *when* the closure reads `i`—not when it was created, but when `fn()` is invoked!',
  },
  {
    id: 'callbacks-vs-promises',
    title: 'Callbacks vs Promises',
    tag: 'Async Control Flow',
    summary: 'Promises invert control back to the caller, guarantee single resolution, and schedule `.then()` handlers as microtasks rather than synchronous callbacks.',
    code: `function withCallback(cb) {
  cb("cb-sync");
}
const p = new Promise(resolve => {
  console.log("executor");
  resolve("promise-then");
});
withCallback(v => console.log(v));
p.then(v => console.log(v));
console.log("end");`,
    choices: [
      'executor | cb-sync | end | promise-then',
      'cb-sync | executor | promise-then | end',
      'executor | promise-then | cb-sync | end',
      'executor | cb-sync | promise-then | end',
    ],
    correctOutput: 'executor | cb-sync | end | promise-then',
    explanation: 'The Promise executor runs synchronously (`executor`), `withCallback` invokes its callback synchronously (`cb-sync`), `console.log("end")` finishes the call stack, and only then does the microtask queue run `p.then` (`promise-then`).',
    missMinutesTip: 'Notice how synchronous callbacks execute immediately on the stack, whereas Promise `.then()` ALWAYS waits for the current synchronous turn to finish.',
  },
  {
    id: 'async-await',
    title: 'async / await Execution Order',
    tag: 'Coroutines & Microtasks',
    summary: 'An `async` function runs synchronously up to its first `await`, then suspends the rest of the function body as a microtask continuation.',
    code: `async function task() {
  console.log("A");
  await Promise.resolve();
  console.log("B");
}
console.log("1");
task();
console.log("2");`,
    choices: ['1 | A | B | 2', '1 | A | 2 | B', 'A | 1 | 2 | B', '1 | 2 | A | B'],
    correctOutput: '1 | A | 2 | B',
    explanation: '`1` logs first. Calling `task()` runs synchronously until `await`, logging `A` and suspending `task` (`B` goes to the microtask queue). Control returns to the caller, logging `2`, then the microtask resumes `task` to log `B`.',
    missMinutesTip: 'Everything *after* `await` behaves just like being wrapped inside `.then(...)`!',
  },
  {
    id: 'event-loop',
    title: 'Event Loop: Microtasks vs Macrotasks',
    tag: 'Task Queues',
    summary: 'After every synchronous script/task, the JS event loop drains the entire microtask queue (`Promise.then`, `queueMicrotask`) before picking the next macrotask (`setTimeout`).',
    code: `console.log("sync-1");
setTimeout(() => console.log("timeout"), 0);
Promise.resolve()
  .then(() => console.log("micro-1"))
  .then(() => console.log("micro-2"));
console.log("sync-2");`,
    choices: [
      'sync-1 | sync-2 | timeout | micro-1 | micro-2',
      'sync-1 | sync-2 | micro-1 | micro-2 | timeout',
      'sync-1 | micro-1 | sync-2 | timeout | micro-2',
      'sync-1 | sync-2 | micro-1 | timeout | micro-2',
    ],
    correctOutput: 'sync-1 | sync-2 | micro-1 | micro-2 | timeout',
    explanation: 'Synchronous logs run first (`sync-1`, `sync-2`). Before the event loop moves to the `setTimeout` macrotask (`timeout`), it drains all microtasks (`micro-1`, then chained `micro-2`).',
    missMinutesTip: 'Microtasks always cut in line ahead of `setTimeout(..., 0)`!',
  },
  {
    id: 'hoisting',
    title: 'Hoisting & Temporal Dead Zone',
    tag: 'Creation Phase',
    summary: 'Declarations are hoisted during compilation: `var` initializes to `undefined`, function declarations hoist with their body, and `let`/`const` stay in the Temporal Dead Zone (TDZ) until initialized.',
    code: `console.log(typeof a);
console.log(greet());
try {
  console.log(b);
} catch (err) {
  console.log(err.name);
}
var a = 10;
let b = 20;
function greet() { return "hi"; }`,
    choices: [
      'undefined | hi | ReferenceError',
      'number | hi | undefined',
      'ReferenceError | hi | ReferenceError',
      'undefined | TypeError | undefined',
    ],
    correctOutput: 'undefined | hi | ReferenceError',
    explanation: '`var a` is hoisted and initialized to `undefined`. `function greet` is fully hoisted, returning `"hi"`. `let b` is hoisted into the TDZ, so reading it before `let b = 20` throws `ReferenceError`.',
    missMinutesTip: 'Function declarations bring their body along; `let` and `const` stay uninitialized in the TDZ until their line executes.',
  },
];

/**
 * Pre-registered, trusted JS lesson demonstrators mapped strictly by lesson ID.
 * Never compiles or evaluates arbitrary user strings, and runs inside an opaque
 * null-origin sandboxed iframe (sandbox="allow-scripts", without allow-same-origin).
 */
const TRUSTED_LESSON_BODIES: Record<JsConceptLesson['id'], string> = {
  closures: `
    function buildCounters() {
      const fns = [];
      for (var i = 0; i < 3; i++) {
        fns.push(() => i);
      }
      return fns.map(fn => fn());
    }
    console.log(buildCounters().join(","));
  `,
  'callbacks-vs-promises': `
    function withCallback(cb) {
      cb("cb-sync");
    }
    const p = new Promise(resolve => {
      console.log("executor");
      resolve("promise-then");
    });
    withCallback(v => console.log(v));
    p.then(v => console.log(v));
    console.log("end");
  `,
  'async-await': `
    async function task() {
      console.log("A");
      await Promise.resolve();
      console.log("B");
    }
    console.log("1");
    task();
    console.log("2");
  `,
  'event-loop': `
    console.log("sync-1");
    setTimeout(() => console.log("timeout"), 0);
    Promise.resolve()
      .then(() => console.log("micro-1"))
      .then(() => console.log("micro-2"));
    console.log("sync-2");
  `,
  hoisting: `
    console.log(typeof a);
    console.log(greet());
    try {
      console.log(b);
    } catch (err) {
      console.log(err.name);
    }
    var a = 10;
    let b = 20;
    function greet() { return "hi"; }
  `,
};

/**
 * Execute only a pre-registered trusted JS concept lesson inside an ephemeral
 * opaque-origin <iframe sandbox="allow-scripts"> (no allow-same-origin, no eval/Function).
 */
function runTrustedLessonInSandbox(
  lessonId: JsConceptLesson['id']
): Promise<{ output: string; error: string | null }> {
  return new Promise((resolve) => {
    const trustedSnippet = Object.prototype.hasOwnProperty.call(TRUSTED_LESSON_BODIES, lessonId)
      ? TRUSTED_LESSON_BODIES[lessonId]
      : null;
    if (!trustedSnippet) {
      resolve({ output: '', error: `Untrusted or unknown lesson identifier: ${String(lessonId)}` });
      return;
    }

    const runId = `jslab_${Date.now()}_${Math.random().toString(36).slice(2)}`;
    const iframe = document.createElement('iframe');
    iframe.setAttribute('sandbox', 'allow-scripts');
    iframe.style.display = 'none';
    iframe.srcdoc = `<!DOCTYPE html><html><body><script>
      (async function() {
        const logs = [];
        const console = {
          log: (...args) => logs.push(args.map(v => typeof v === 'object' ? JSON.stringify(v) : String(v)).join(' ')),
          error: (...args) => logs.push('ERR: ' + args.map(String).join(' '))
        };
        try {
          ${trustedSnippet}
          setTimeout(() => {
            window.parent.postMessage({ runId: ${JSON.stringify(runId)}, output: logs.join(' | '), error: null }, '*');
          }, 50);
        } catch (err) {
          window.parent.postMessage({
            runId: ${JSON.stringify(runId)},
            output: logs.join(' | '),
            error: err && err.message ? err.message : String(err)
          }, '*');
        }
      })();
    ${'</scr' + 'ipt>'}</body></html>`;

    const cleanup = () => {
      window.removeEventListener('message', onMessage);
      if (iframe.parentNode) {
        iframe.parentNode.removeChild(iframe);
      }
    };

    const timer = window.setTimeout(() => {
      cleanup();
      resolve({ output: '', error: 'Execution timed out in isolated null-origin sandbox (1500ms limit).' });
    }, 1500);

    const onMessage = (e: MessageEvent) => {
      if (e.source !== iframe.contentWindow) return;
      const data = e.data as { runId?: string; output?: string; error?: string | null } | null;
      if (!data || data.runId !== runId) return;
      window.clearTimeout(timer);
      cleanup();
      resolve({ output: data.output ?? '', error: data.error ?? null });
    };

    window.addEventListener('message', onMessage);
    document.body.appendChild(iframe);
  });
}

export function JsLabPage() {
  const [activeId, setActiveId] = useState<JsConceptLesson['id']>('closures');
  const [selectedChoice, setSelectedChoice] = useState<string>('');
  const [isRunning, setIsRunning] = useState(false);
  const [result, setResult] = useState<{
    observedOutput: string;
    predicted: string;
    matched: boolean;
    error: string | null;
  } | null>(null);
  const [completedIds, setCompletedIds] = useState<string[]>([]);

  const lesson = JS_LESSONS.find(l => l.id === activeId) ?? JS_LESSONS[0];

  const handleSelectLesson = (id: JsConceptLesson['id']) => {
    setActiveId(id);
    setSelectedChoice('');
    setResult(null);
  };

  const handleRunPrediction = async () => {
    if (!selectedChoice) return;
    setIsRunning(true);
    const exec = await runTrustedLessonInSandbox(lesson.id);
    const matched = !exec.error && exec.output.trim() === selectedChoice.trim();
    setResult({
      observedOutput: exec.output,
      predicted: selectedChoice,
      matched,
      error: exec.error,
    });
    if (matched && !completedIds.includes(lesson.id)) {
      setCompletedIds(prev => [...prev, lesson.id]);
    }
    setIsRunning(false);
  };

  const mascotMood: MissMinutesMood = isRunning
    ? 'thinking'
    : result
      ? result.matched
        ? 'celebrating'
        : 'alert'
      : 'idle';

  return (
    <div className="w-full max-w-6xl mx-auto p-4 sm:p-6 lg:p-8 space-y-6 pb-24 font-sans text-text-primary">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-border pb-5">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline" className="bg-accent-subtle text-accent border-accent-border">
              <ShieldCheck className="w-3.5 h-3.5 mr-1" />
              Null-Origin Iframe Sandbox
            </Badge>
            <span className="text-xs text-text-muted font-medium">
              {completedIds.length} / {JS_LESSONS.length} Mastered
            </span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">JavaScript Core Interactive Lab</h1>
          <p className="text-sm text-text-secondary max-w-2xl">
            Predict console output before executing curated snippets inside an isolated null-origin iframe sandbox.
          </p>
        </div>

        <div className="flex items-center gap-3 bg-surface border border-border rounded-xl px-4 py-2.5 shadow-2xs shrink-0">
          <MissMinutesMascot mood={mascotMood} size="md" showMotionToggle />
          <div className="text-xs max-w-[240px]">
            <p className="font-bold text-text-primary">Miss Minutes Tip</p>
            <p className="text-text-secondary leading-snug">{formatInlineText(lesson.missMinutesTip)}</p>
          </div>
        </div>
      </div>

      {/* Topic Selector */}
      <div className="flex flex-wrap gap-2" role="tablist" aria-label="JavaScript concept modules">
        {JS_LESSONS.map((item) => {
          const done = completedIds.includes(item.id);
          const isSelected = activeId === item.id;
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={isSelected}
              onClick={() => handleSelectLesson(item.id)}
              className={cn(
                'px-3.5 py-2 rounded-lg text-xs font-semibold border transition-colors flex items-center gap-1.5 cursor-pointer focus-ring min-h-[38px]',
                isSelected
                  ? 'bg-accent-subtle text-accent border-accent-border shadow-2xs'
                  : 'bg-surface border-border text-text-secondary hover:text-text-primary hover:border-border-hover'
              )}
            >
              {done && <CheckCircle2 className="w-3.5 h-3.5 text-success shrink-0" />}
              <span>{item.title}</span>
            </button>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Code Snippet */}
        <Card className="border-border bg-surface shadow-2xs">
          <CardHeader className="pb-3 border-b border-border">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="text-base flex items-center gap-2">
                <Code2 className="w-4 h-4 text-accent" />
                {lesson.title}
              </CardTitle>
              <Badge variant="outline" className="text-[11px]">{lesson.tag}</Badge>
            </div>
            <p className="text-xs text-text-secondary pt-1 leading-relaxed">{formatInlineText(lesson.summary)}</p>
          </CardHeader>
          <CardContent className="pt-4">
            <pre className="p-4 rounded-xl bg-surface-muted border border-border text-xs font-mono text-text-primary overflow-x-auto leading-relaxed">
              <code>{lesson.code}</code>
            </pre>
          </CardContent>
        </Card>

        {/* Prediction & Isolated Execution */}
        <Card className="border-border bg-surface shadow-2xs">
          <CardHeader className="pb-3 border-b border-border">
            <CardTitle className="text-base flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-accent" />
              Step 1: Predict Console Output
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-4 space-y-4">
            <div className="space-y-2" role="radiogroup" aria-label="Predicted output choices">
              {lesson.choices.map((choice) => (
                <button
                  key={choice}
                  type="button"
                  role="radio"
                  aria-checked={selectedChoice === choice}
                  onClick={() => setSelectedChoice(choice)}
                  className={cn(
                    'w-full text-left px-3.5 py-2.5 rounded-lg border text-xs font-mono transition-colors cursor-pointer focus-ring min-h-[40px]',
                    selectedChoice === choice
                      ? 'border-accent bg-accent-subtle text-text-primary font-semibold'
                      : 'border-border bg-surface-muted/60 text-text-secondary hover:border-border-hover hover:text-text-primary'
                  )}
                >
                  {choice}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2">
              <Button
                onClick={handleRunPrediction}
                disabled={!selectedChoice || isRunning}
                isLoading={isRunning}
                className="flex-1"
              >
                {!isRunning && <Play className="w-4 h-4 mr-2" />}
                {isRunning ? 'Running in Sandbox...' : 'Lock Prediction & Run'}
              </Button>
              {result && (
                <Button variant="outline" onClick={() => setResult(null)} aria-label="Clear prediction result">
                  <RotateCcw className="w-4 h-4" />
                </Button>
              )}
            </div>

            {result && (
              <div
                role="status"
                className={cn(
                  'p-4 rounded-xl border space-y-2 text-xs',
                  result.matched
                    ? 'bg-success-subtle border-success/30 text-text-primary'
                    : 'bg-error-subtle border-error/30 text-text-primary'
                )}
              >
                <div className="flex items-center gap-2 font-bold text-sm">
                  {result.matched ? (
                    <>
                      <CheckCircle2 className="w-4 h-4 text-success" />
                      <span>Prediction Matched Sandbox Output</span>
                    </>
                  ) : (
                    <>
                      <XCircle className="w-4 h-4 text-error" />
                      <span>Output Differed from Prediction</span>
                    </>
                  )}
                </div>
                <div className="font-mono bg-surface border border-border rounded-lg p-2.5 text-text-primary space-y-1">
                  <div>Observed: {result.error ? `Error: ${result.error}` : result.observedOutput}</div>
                  <div className="text-text-muted">Predicted: {result.predicted}</div>
                </div>
                <p className="text-text-secondary leading-relaxed pt-1">{formatInlineText(lesson.explanation)}</p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
