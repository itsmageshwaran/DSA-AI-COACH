import { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  RotateCcw,
  Pause,
  Play,
  Lightbulb,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { MascotSvg } from './MascotSvg';
import { useCharacterPose } from './useCharacterPose';
import {
  ACTION_LABELS,
  buildFruitWalkthrough,
  FRUIT_EXAMPLES,
  nextWindowAction,
  walkthroughHint,
} from './fruitWalkthrough';
import type { WindowAction } from './fruitWalkthrough';
import type { CompanionState } from './types';
import './learningSession.css';
import { CoachMarkdown } from '../../components/ui/CoachMarkdown';
import type { Message } from '../auth/useTutorWebSocket';

interface SessionProgress {
  version: 1;
  example: number;
  step: number;
  hints: number;
  answered: boolean;
  correct: boolean | null;
  reflection: string;
}
export interface FruitCoachContext {
  lesson: 'fruit_into_baskets';
  intent: 'hint' | 'explanation_check';
  fruits: number[];
  left: number;
  right: number;
  action: 'start' | WindowAction;
  reflection: string;
}
interface Props {
  userId?: string;
  problemId?: string;
  language?: string;
  onReview?: () => void;
  onHint?: (context: FruitCoachContext) => void;
  coachError?: string | null;
  coachReply?: Message;
  coachContextLabel?: string;
  onReconnect?: () => void;
  coachStatus?: string;
  busy?: boolean;
  preview?: boolean;
}
const initialProgress: SessionProgress = {
  version: 1,
  example: 0,
  step: 0,
  hints: 0,
  answered: false,
  correct: null,
  reflection: '',
};
function restoreProgress(key: string | null): SessionProgress {
  try {
    const p = key ? JSON.parse(localStorage.getItem(key) ?? 'null') : null;
    if (
      p?.version !== 1 ||
      !Number.isInteger(p.example) ||
      p.example < 0 ||
      p.example >= FRUIT_EXAMPLES.length
    )
      return { ...initialProgress };
    const length = buildFruitWalkthrough(FRUIT_EXAMPLES[p.example].fruits).length;
    return {
      version: 1,
      example: p.example,
      step: Number.isInteger(p.step) ? Math.max(0, Math.min(length - 1, p.step)) : 0,
      hints: Number.isInteger(p.hints) ? Math.max(0, Math.min(3, p.hints)) : 0,
      answered: p.answered === true,
      correct: typeof p.correct === 'boolean' ? p.correct : null,
      reflection: typeof p.reflection === 'string' ? p.reflection.slice(0, 1200) : '',
    };
  } catch {
    return { ...initialProgress };
  }
}
export function FruitLearningSession(props: Props) {
  const storageKey =
    props.userId && props.problemId && !props.preview
      ? `miss_minutes_v1:${props.userId}:${props.problemId}:${props.language ?? 'python'}`
      : null;
  return <FruitSessionBody key={storageKey ?? 'preview'} {...props} storageKey={storageKey} />;
}
function FruitSessionBody({
  storageKey,
  onReview,
  onHint,
  coachStatus,
  coachError,
  coachReply,
  coachContextLabel,
  onReconnect,
  busy,
  preview,
}: Props & { storageKey: string | null }) {
  const [progress, setProgress] = useState(() => restoreProgress(storageKey));
  const [paused, setPaused] = useState(false);
  const [minimized, setMinimized] = useState(false);
  const [showExplanation, setShowExplanation] = useState(false);
  const [saveError, setSaveError] = useState(false);
  const [feedbackStep, setFeedbackStep] = useState<number | null>(null);
  const [replaying, setReplaying] = useState(false);
  const [pageVisible, setPageVisible] = useState(() => !document.hidden);
  const focusRef = useRef<HTMLDivElement | null>(null);
  const characterRef = useRef<HTMLDivElement | null>(null);
  const [gaze, setGaze] = useState<{ x: number; y: number } | null>(null);
  const fruits = FRUIT_EXAMPLES[progress.example].fruits;
  const frames = useMemo(() => buildFruitWalkthrough(fruits), [fruits]);
  const frame = frames[progress.step];
  const nextAction = nextWindowAction(frame, fruits.length);
  const invalid = Object.keys(frame.counts).length > 2;
  const done = frame.action === 'finish';
  const windowLength = Math.max(0, frame.right - frame.left + 1);
  const lessonState: CompanionState =
    progress.correct === false
      ? 'thinking'
      : progress.correct === true
        ? 'encouragement'
        : done
          ? 'celebrating'
          : progress.step === 0
            ? 'greeting'
            : invalid
              ? 'pointing'
              : 'explaining';
  const state: CompanionState =
    feedbackStep !== progress.step
      ? lessonState
      : busy
        ? 'thinking'
        : coachError
          ? 'unavailable'
          : coachReply
            ? 'explaining'
            : lessonState;
  const pose = useCharacterPose(
    state,
    paused || minimized,
    progress.step,
    frame.focus === null ? undefined : gaze?.x,
    gaze?.y,
  );
  useEffect(() => {
    const updateGaze = () => {
      const target = focusRef.current?.getBoundingClientRect();
      const character = characterRef.current?.getBoundingClientRect();
      if (!target || !character) {
        setGaze(null);
        return;
      }
      setGaze({
        x: Math.max(
          -0.8,
          Math.min(0.8, (target.x + target.width / 2 - character.x - character.width / 2) / 200),
        ),
        y: Math.max(
          -0.8,
          Math.min(
            0.8,
            (target.y + target.height / 2 - character.y - character.height * 0.42) / 200,
          ),
        ),
      });
    };
    updateGaze();
    const resize = new ResizeObserver(updateGaze);
    if (characterRef.current) resize.observe(characterRef.current);
    window.addEventListener('resize', updateGaze);
    return () => {
      resize.disconnect();
      window.removeEventListener('resize', updateGaze);
    };
  }, [progress.step, progress.example, minimized]);
  useEffect(() => {
    if (!storageKey) return;
    try {
      localStorage.setItem(storageKey, JSON.stringify(progress));
      setSaveError(false);
    } catch {
      setSaveError(true);
    }
  }, [progress, storageKey]);
  useEffect(() => {
    const update = () => {
      setPageVisible(!document.hidden);
      if (document.hidden) setReplaying(false);
    };
    document.addEventListener('visibilitychange', update);
    return () => document.removeEventListener('visibilitychange', update);
  }, []);
  useEffect(() => {
    focusRef.current?.scrollIntoView({ behavior: 'instant', block: 'nearest', inline: 'nearest' });
  }, [progress.step]);
  useEffect(() => {
    if (!replaying || paused || !pageVisible || done) return;
    const timer = setTimeout(
      () =>
        setProgress((p) => ({
          ...p,
          step: Math.min(frames.length - 1, p.step + 1),
          answered: false,
          correct: null,
        })),
      1900,
    );
    return () => clearTimeout(timer);
  }, [replaying, paused, pageVisible, done, progress.step, frames.length]);
  const navigateStep = (direction: number) => {
    setReplaying(false);
    setProgress((p) => ({
      ...p,
      step: Math.max(0, Math.min(frames.length - 1, p.step + direction)),
      answered: false,
      correct: null,
    }));
  };
  const requestContext = (): FruitCoachContext => ({
    lesson: 'fruit_into_baskets',
    intent: done ? 'explanation_check' : 'hint',
    fruits: [...fruits],
    left: frame.left,
    right: frame.right,
    action: frame.action,
    reflection: done ? progress.reflection : '',
  });
  const choose = (action: WindowAction) =>
    setProgress((p) => ({ ...p, answered: true, correct: action === nextAction }));
  const explanation = progress.answered
    ? progress.correct
      ? `Exactly. ${nextAction === 'shrink' ? 'We must restore the two-type rule before measuring.' : nextAction === 'record' ? 'Measure only after the window is valid.' : nextAction === 'expand' ? 'Explore the next tree without moving backwards.' : 'Every tree has been considered.'}`
      : `Take another look. ${invalid ? 'There are three types in the window, so it is not ready to measure.' : frame.action === 'expand' || frame.action === 'shrink' ? 'The window is valid. Compare its length before expanding again.' : 'Consider whether there is another tree to explore.'}`
    : frame.explanation;
  return (
    <section className="mm-session" aria-label="Fruit Into Baskets guided session">
      <div className="mm-session-heading">
        <div>
          <span className="mm-eyebrow">LEARN WITH MISS MINUTES</span>
          <h2>Two baskets. One moving window.</h2>
        </div>
        <span className="mm-source">Deterministic walkthrough</span>
      </div>
      <p className="mm-intro">
        Pick a continuous row of trees. Each basket holds one fruit type, with no limit on quantity.
        How long can the row be?
      </p>
      <div className="mm-example-row">
        <label htmlFor="mm-example">Example</label>
        <select
          id="mm-example"
          value={progress.example}
          onChange={(e) => {
            setReplaying(false);
            setFeedbackStep(null);
            setShowExplanation(false);
            setProgress({ ...initialProgress, example: Number(e.target.value) });
          }}
        >
          {FRUIT_EXAMPLES.map((e, i) => (
            <option key={e.name} value={i}>
              {e.name}
            </option>
          ))}
        </select>
        <span>
          Step {progress.step + 1} / {frames.length}
        </span>
      </div>
      <div className="mm-teaching-stage">
        <div className={`mm-character-column ${minimized ? 'mm-minimized' : ''}`}>
          <button
            className="mm-text-button"
            onClick={() => {
              setMinimized((v) => !v);
              setReplaying(false);
            }}
            aria-expanded={!minimized}
          >
            {minimized ? 'Show Miss Minutes' : 'Minimize character'}
          </button>
          {!minimized && (
            <>
              <div ref={characterRef} className="mm-character" data-character-state={state}>
                <MascotSvg pose={pose} size={190} />
              </div>
              <button
                className="mm-motion-control"
                onClick={() => {
                  setPaused((v) => !v);
                  setReplaying(false);
                }}
                aria-pressed={paused}
              >
                {paused ? <Play size={13} /> : <Pause size={13} />}
                {paused ? 'Resume motion' : 'Pause motion'}
              </button>
            </>
          )}
        </div>
        <div className="mm-speech" aria-live="polite" aria-atomic="true">
          <span className="mm-speaker">
            Miss Minutes{' '}
            <span>· {done ? 'reflection' : invalid ? 'watch the window' : 'your guide'}</span>
          </span>
          <p>{explanation}</p>
          {!done && (
            <span className="mm-speech-footer">
              {invalid ? 'Three types → shrink from the left' : 'At most two types → valid window'}
            </span>
          )}
        </div>
      </div>
      <p id="mm-pointer-legend" className="mm-pointer-key">
        L = left edge. R = right edge. Shaded trees form the current window.
      </p>
      <div
        aria-describedby="mm-pointer-legend"
        className="mm-array-scroll"
        tabIndex={0}
        role="region"
        aria-label="Fruit trees and window pointers"
      >
        <div className="mm-array" style={{ minWidth: Math.max(220, fruits.length * 58) }}>
          {fruits.length === 0 && (
            <p className="mm-empty">No trees to visit. The answer is zero.</p>
          )}
          {fruits.map((fruit, i) => (
            <div
              key={i}
              ref={frame.focus === i ? focusRef : undefined}
              className={`mm-tree ${i >= frame.left && i <= frame.right ? 'in-window' : ''} ${invalid ? 'invalid-window' : ''} ${frame.focus === i ? 'focused' : ''}`}
              aria-label={`Tree ${i}, fruit ${fruit}${i >= frame.left && i <= frame.right ? ', in window' : ''}${frame.focus === i ? ', current action' : ''}`}
            >
              <span className="mm-pointer">
                {frame.left === i && frame.right === i
                  ? 'L · R'
                  : frame.left === i && frame.right >= 0
                    ? 'L'
                    : frame.right === i
                      ? 'R'
                      : '\u00a0'}
              </span>
              <div className={`mm-fruit fruit-${fruit}`}>
                <svg viewBox="0 0 32 32" aria-hidden="true">
                  <path
                    d="M16 10C8 2 2 11 5 21c2 8 7 9 11 6 5 3 10 0 11-7C30 10 24 3 16 10Z"
                    fill="currentColor"
                  />
                  <path
                    d="M16 10c-1-5 1-7 4-8M18 7c5 0 7-3 7-5-4 0-7 2-7 5Z"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                  />
                </svg>
                <b>{fruit}</b>
              </div>
              <span className="mm-index">{i}</span>
            </div>
          ))}
        </div>
      </div>
      <div className="mm-window-summary">
        <div>
          <span>Inside the window</span>
          <strong>
            {windowLength} {windowLength === 1 ? 'tree' : 'trees'}
          </strong>
        </div>
        <div>
          <span>Fruit types</span>
          <strong className={invalid ? 'mm-warning' : ''}>
            {Object.keys(frame.counts).length} / 2
          </strong>
        </div>
        <div>
          <span>Best valid length</span>
          <strong data-testid="mm-best">{frame.best}</strong>
        </div>
      </div>
      <div className="mm-counts" aria-label="Fruit frequencies">
        {Object.entries(frame.counts).map(([fruit, count]) => (
          <span key={fruit}>
            Type {fruit} <b>× {count}</b>
          </span>
        ))}
        {Object.keys(frame.counts).length === 0 && <span>Baskets are empty</span>}
      </div>
      <div className="mm-timeline">
        <div style={{ width: `${(progress.step / (frames.length - 1)) * 100}%` }} />
      </div>
      <div className="mm-navigation">
        <button onClick={() => navigateStep(-1)} disabled={progress.step === 0}>
          <ArrowLeft size={15} />
          Back
        </button>
        <button
          onClick={() => {
            setReplaying(false);
            setFeedbackStep(null);
            setShowExplanation(false);
            setProgress((p) => ({ ...initialProgress, example: p.example }));
          }}
        >
          <RotateCcw size={14} />
          Reset
        </button>
        <button
          onClick={() => {
            setReplaying((v) => !v);
            if (done) setProgress((p) => ({ ...p, step: 0, answered: false, correct: null }));
          }}
          disabled={paused}
        >
          {replaying && !done ? <Pause size={14} /> : <Play size={14} />}
          {replaying && !done ? 'Stop replay' : 'Replay'}
        </button>
        <button className="mm-primary" disabled={done} onClick={() => navigateStep(1)}>
          Next
          <ArrowRight size={15} />
        </button>
      </div>
      {!done ? (
        <div className="mm-prediction">
          <h3>What should happen next?</h3>
          <p>Choose a move, then advance when you are ready.</p>
          <div className="mm-choices">
            {(Object.keys(ACTION_LABELS) as WindowAction[]).map((action) => (
              <button key={action} onClick={() => choose(action)} disabled={replaying && !done}>
                {ACTION_LABELS[action]}
              </button>
            ))}
          </div>
          <button
            className="mm-text-button mm-hint-button"
            onClick={() => setProgress((p) => ({ ...p, hints: Math.min(3, p.hints + 1) }))}
          >
            <Lightbulb size={14} />
            {progress.hints ? `Next clue (${progress.hints}/3 shown)` : 'A small clue'}
          </button>
          {progress.hints > 0 && (
            <p className="mm-hint" aria-live="polite">
              {walkthroughHint(frame, progress.hints - 1)}
            </p>
          )}
        </div>
      ) : (
        <div className="mm-reflection">
          <h3>Now explain the idea.</h3>
          <p>Why do we shrink in a while loop, and why is the total work O(n) rather than O(n²)?</p>
          <label htmlFor="mm-reflection">Your explanation</label>
          <textarea
            id="mm-reflection"
            maxLength={1200}
            value={progress.reflection}
            onChange={(e) => setProgress((p) => ({ ...p, reflection: e.target.value }))}
            placeholder="Try explaining it in your own words…"
          />
          <button
            className="mm-text-button"
            onClick={() => setShowExplanation((v) => !v)}
            aria-expanded={showExplanation}
            disabled={!progress.reflection.trim()}
          >
            {showExplanation ? <ChevronUp size={14} /> : <ChevronDown size={14} />}Compare with the
            explanation
          </button>
          {showExplanation && (
            <p className="mm-hint">
              One removal may leave all three types present, so keep shrinking until a type
              disappears. Both pointers only move forward; each tree enters and leaves at most once.
              Time is O(n), and the count map holds at most three types during this algorithm: O(1)
              auxiliary space. This is a reference explanation, not an AI assessment of your answer.
            </p>
          )}
        </div>
      )}
      {!preview && (
        <div className="mm-ai-actions">
          <h3>Take it to your code</h3>
          <p>
            The walkthrough illustrates the example algorithm. Code review uses your current editor
            and authenticated coaching session.
          </p>
          <div className="mm-navigation">
            <button
              onClick={() => {
                setFeedbackStep(progress.step);
                onHint?.(requestContext());
              }}
              disabled={
                !onHint ||
                busy ||
                coachStatus !== 'connected' ||
                (done && !progress.reflection.trim())
              }
            >
              {done
                ? 'Check my explanation with AI'
                : coachError
                  ? 'Try coaching again'
                  : 'Ask for a coaching hint'}
            </button>
            <button
              onClick={() => {
                setFeedbackStep(progress.step);
                onReview?.();
              }}
              disabled={!onReview || busy || coachStatus !== 'connected'}
            >
              Review my code
            </button>
          </div>
          <small role={coachError ? 'status' : undefined}>
            {coachError
              ? 'AI coaching unavailable. You can retry here; this walkthrough remains available.'
              : busy
                ? 'Preparing coaching…'
                : coachStatus === 'connected'
                  ? 'Connection ready. Provider availability is checked when you request coaching.'
                  : 'AI coaching is disconnected. The walkthrough remains available.'}
          </small>
          {coachStatus !== 'connected' && onReconnect && (
            <button
              className="mm-text-button"
              onClick={onReconnect}
              disabled={coachStatus === 'connecting'}
            >
              {coachStatus === 'connecting' ? 'Connecting coach...' : 'Reconnect coach'}
            </button>
          )}
          {coachContextLabel && (
            <section
              className="mm-coach-feedback"
              aria-label="AI coaching feedback"
              aria-live="polite"
              aria-busy={!!busy}
            >
              <h4>Miss Minutes coaching</h4>
              <p className="mm-coach-context">{coachContextLabel}</p>
              {coachError ? (
                <p role="status">AI coaching is unavailable. Walkthrough remains usable.</p>
              ) : busy && !coachReply ? (
                <p role="status">Miss Minutes is considering your question...</p>
              ) : coachReply?.structured ? (
                <dl>
                  <dt>What I notice</dt>
                  <dd>{coachReply.structured.observation}</dd>
                  <dt>Think about this</dt>
                  <dd>{coachReply.structured.key_question}</dd>
                  <dt>A small hint</dt>
                  <dd>{coachReply.structured.hint}</dd>
                  {!!coachReply.structured.sources?.length && (
                    <>
                      <dt>Sources</dt>
                      <dd>{coachReply.structured.sources.join(', ')}</dd>
                    </>
                  )}
                </dl>
              ) : coachReply ? (
                <CoachMarkdown content={coachReply.text} />
              ) : (
                <p>Waiting for coaching. You can continue exploring the example.</p>
              )}
              <small>
                This feedback concerns the request above. The walkthrough does not run or grade your
                editor code.
              </small>
            </section>
          )}
        </div>
      )}
      <p className="mm-storage-note">
        {preview
          ? 'Internal preview · progress is not saved.'
          : saveError
            ? 'Browser storage is unavailable. Keep this tab open to retain progress.'
            : storageKey
              ? 'Walkthrough position, clues and reflection saved on this device for your account.'
              : 'Progress is temporary in this preview.'}
      </p>
    </section>
  );
}
