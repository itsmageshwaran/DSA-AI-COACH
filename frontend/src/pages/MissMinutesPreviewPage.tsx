import { useState } from 'react';
import { MascotSvg } from '../features/companion/MascotSvg';
import { useCharacterPose } from '../features/companion/useCharacterPose';
import { FruitLearningSession } from '../features/companion/FruitLearningSession';
import type { CompanionState } from '../features/companion/types';
import { ThemeToggle } from '../components/ui/ThemeToggle';

export function MissMinutesPreviewPage() {
  const [state, setState] = useState<CompanionState>('greeting');
  const [paused, setPaused] = useState(false);
  const [showRig, setShowRig] = useState(false);
  const pose = useCharacterPose(state, paused);
  const states: CompanionState[] = [
    'greeting',
    'idle',
    'thinking',
    'explaining',
    'pointing',
    'encouragement',
    'celebrating',
    'error',
    'unavailable',
  ];
  return (
    <main className="min-h-screen bg-background text-text-primary p-5 sm:p-10">
      <div className="max-w-5xl mx-auto">
        <header className="flex items-start justify-between gap-4 border-b border-border pb-5 mb-8">
          <div>
            <p className="text-xs text-accent tracking-widest uppercase">
              Character workshop · development only
            </p>
            <h1 className="text-2xl font-semibold tracking-tight mt-2">
              Miss Minutes / Motion & learning
            </h1>
            <p className="text-xs text-text-secondary mt-2">
              Local deterministic preview. No AI requests or student test results.
            </p>
          </div>
          <ThemeToggle size="sm" />
        </header>
        <div className="grid lg:grid-cols-[260px_1fr] gap-8">
          <aside>
            <div className="border border-border bg-surface rounded-lg p-5">
              <div className="flex justify-center" data-preview-state={state}>
                <MascotSvg pose={pose} size={220} showRig={showRig} />
              </div>
              <label htmlFor="preview-state" className="block text-xs mb-2 text-text-secondary">
                Animation state
              </label>
              <select
                id="preview-state"
                value={state}
                onChange={(e) => setState(e.target.value as CompanionState)}
                className="w-full p-2 bg-background border border-border rounded text-sm"
              >
                {states.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
              <button
                className="mt-3 text-xs text-accent p-2 border border-border rounded w-full"
                onClick={() => setPaused((v) => !v)}
                aria-pressed={paused}
              >
                {paused ? 'Resume preview motion' : 'Pause preview motion'}
              </button>
              <label className="flex items-center gap-2 text-xs mt-3">
                <input
                  type="checkbox"
                  checked={showRig}
                  onChange={(event) => setShowRig(event.target.checked)}
                />
                Show wrist and foot anchors
              </label>
              <p className="text-xs text-text-secondary mt-4 leading-relaxed">
                2D vector rig · curved limbs · expression controls · damped pose transitions. System
                reduced motion takes priority.
              </p>
            </div>
          </aside>
          <div className="min-w-0">
            <FruitLearningSession preview />
          </div>
        </div>
      </div>
    </main>
  );
}
