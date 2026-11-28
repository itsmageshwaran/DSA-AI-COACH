import { useEffect, useState } from 'react';
import { Pause, Play } from 'lucide-react';
import { cn } from '../../lib/utils';

export type MissMinutesMood = 'idle' | 'thinking' | 'speaking' | 'alert' | 'celebrating';

interface MissMinutesMascotProps {
  mood?: MissMinutesMood;
  size?: 'sm' | 'md' | 'lg';
  statusText?: string;
  showMotionToggle?: boolean;
  className?: string;
}

const MOOD_STATUS_LABELS: Record<MissMinutesMood, string> = {
  idle: 'Miss Minutes is ready to help',
  thinking: 'Miss Minutes is inspecting your code and tools',
  speaking: 'Miss Minutes shared Socratic guidance',
  alert: 'Miss Minutes flagged an issue to review',
  celebrating: 'Miss Minutes celebrates your breakthrough',
};

export function MissMinutesMascot({
  mood = 'idle',
  size = 'md',
  statusText,
  showMotionToggle = false,
  className,
}: MissMinutesMascotProps) {
  const [prefersReduced, setPrefersReduced] = useState(false);
  const [motionPaused, setMotionPaused] = useState(false);

  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return;
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    setPrefersReduced(mq.matches);
    const handler = (e: MediaQueryListEvent) => setPrefersReduced(e.matches);
    mq.addEventListener('change', handler);
    return () => mq.removeEventListener('change', handler);
  }, []);

  const animate = !prefersReduced && !motionPaused;
  const pxSize = size === 'sm' ? 32 : size === 'lg' ? 64 : 44;

  const ringClass = cn(
    'relative inline-flex items-center justify-center rounded-full shrink-0 transition-transform duration-300',
    mood === 'thinking' && animate && 'animate-pulse',
    mood === 'celebrating' && animate && 'scale-105',
    className
  );

  const label = statusText || MOOD_STATUS_LABELS[mood];

  return (
    <div className="inline-flex items-center gap-2">
      <div className={ringClass} role="img" aria-label={label}>
        <svg
          width={pxSize}
          height={pxSize}
          viewBox="0 0 64 64"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className="drop-shadow-xs"
        >
          {/* Outer retro orange bezel */}
          <circle
            cx="32"
            cy="32"
            r="28"
            fill={mood === 'alert' ? '#DC2626' : '#F97316'}
            stroke="#EA580C"
            strokeWidth="3"
          />
          {/* Inner warm dial */}
          <circle cx="32" cy="32" r="22" fill="#FFF7ED" stroke="#FDBA74" strokeWidth="1.5" />

          {/* Hour ticks */}
          <line x1="32" y1="12" x2="32" y2="15" stroke="#EA580C" strokeWidth="2" strokeLinecap="round" />
          <line x1="32" y1="49" x2="32" y2="52" stroke="#EA580C" strokeWidth="2" strokeLinecap="round" />
          <line x1="12" y1="32" x2="15" y2="32" stroke="#EA580C" strokeWidth="2" strokeLinecap="round" />
          <line x1="49" y1="32" x2="52" y2="32" stroke="#EA580C" strokeWidth="2" strokeLinecap="round" />

          {/* Expressive Eyes */}
          {mood === 'celebrating' ? (
            <>
              <path d="M21 26 Q24 22 27 26" stroke="#1E293B" strokeWidth="2.4" strokeLinecap="round" fill="none" />
              <path d="M37 26 Q40 22 43 26" stroke="#1E293B" strokeWidth="2.4" strokeLinecap="round" fill="none" />
            </>
          ) : (
            <>
              <ellipse cx="24" cy="25" rx="3" ry={mood === 'thinking' ? '2.2' : '3.4'} fill="#1E293B" />
              <ellipse cx="40" cy="25" rx="3" ry={mood === 'thinking' ? '2.2' : '3.4'} fill="#1E293B" />
              <circle cx="25" cy="24" r="1" fill="#FFFFFF" />
              <circle cx="41" cy="24" r="1" fill="#FFFFFF" />
            </>
          )}

          {/* Expressive Mouth */}
          {mood === 'alert' ? (
            <path d="M25 41 Q32 36 39 41" stroke="#1E293B" strokeWidth="2.2" strokeLinecap="round" fill="none" />
          ) : mood === 'thinking' ? (
            <line x1="27" y1="39" x2="37" y2="39" stroke="#1E293B" strokeWidth="2.2" strokeLinecap="round" />
          ) : (
            <path d="M23 36 Q32 44 41 36" stroke="#1E293B" strokeWidth="2.3" strokeLinecap="round" fill="none" />
          )}

          {/* Clock Hands */}
          <g
            style={{
              transformOrigin: '32px 32px',
              animation: mood === 'thinking' && animate ? 'spin 2.4s linear infinite' : undefined,
            }}
          >
            <line x1="32" y1="32" x2="32" y2="19" stroke="#EA580C" strokeWidth="2.2" strokeLinecap="round" />
            <line x1="32" y1="32" x2="42" y2="32" stroke="#C2410C" strokeWidth="2" strokeLinecap="round" />
            <circle cx="32" cy="32" r="2.2" fill="#9A3412" />
          </g>
        </svg>
      </div>

      {showMotionToggle && (
        <button
          type="button"
          onClick={() => setMotionPaused(p => !p)}
          aria-pressed={motionPaused}
          aria-label={motionPaused ? 'Resume mascot animations' : 'Pause mascot animations'}
          title={motionPaused ? 'Resume animations' : 'Pause animations'}
          className="p-1 rounded-md border border-border bg-surface-muted hover:bg-surface-hover text-text-muted hover:text-text-primary transition-colors cursor-pointer"
        >
          {motionPaused ? <Play className="w-3 h-3" /> : <Pause className="w-3 h-3" />}
        </button>
      )}
      <span className="sr-only" aria-live="polite">
        {label}
      </span>
    </div>
  );
}
