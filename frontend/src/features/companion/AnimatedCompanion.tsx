import React, { useState, useEffect, useRef } from 'react';
import { X, Minimize2, Maximize2, Sparkles, MessageSquareQuote, CheckCircle2, AlertCircle } from 'lucide-react';
import type { CompanionState } from './types';
import { useCharacterPose } from './useCharacterPose';
import { MascotSvg } from './MascotSvg';

import type { SocraticCoachingData } from '../auth/useTutorWebSocket';
import { cn } from '../../lib/utils';

export interface AnimatedCompanionProps {
  state: CompanionState;
  latestCoaching?: SocraticCoachingData | null;
  onOpenCoach: () => void;
  className?: string;
  problemTitle?: string;
  compact?: boolean;
}

export const AnimatedCompanion: React.FC<AnimatedCompanionProps> = ({
  state,
  latestCoaching,
  onOpenCoach,
  className = '',
  problemTitle,
  compact = false
}) => {
  const [motionPaused, setMotionPaused] = useState(false);

  // Persistence of user preference: minimized or hidden
  const [isMinimized, setIsMinimized] = useState<boolean>(() => {
    try {
      return localStorage.getItem('dsa_mascot_minimized') === 'true';
    } catch {
      return false;
    }
  });

  const [isHidden, setIsHidden] = useState<boolean>(() => {
    try {
      return localStorage.getItem('dsa_mascot_hidden') === 'true';
    } catch {
      return false;
    }
  });

  const displayMinimized = isMinimized || compact;

  // Track speech bubble visibility
  const [bubbleDismissed, setBubbleDismissed] = useState(false);
  const prevCoachingRef = useRef<SocraticCoachingData | null | undefined>(null);

  // When new structured coaching arrives, show the speech bubble
  useEffect(() => {
    if (latestCoaching && latestCoaching !== prevCoachingRef.current) {
      setBubbleDismissed(false);
      prevCoachingRef.current = latestCoaching;
    }
  }, [latestCoaching]);

  // Sync preference changes to localStorage
  const handleToggleMinimize = (e: React.MouseEvent) => {
    e.stopPropagation();
    setIsMinimized(prev => {
      const next = !prev;
      try {
        localStorage.setItem('dsa_mascot_minimized', String(next));
      } catch {}
      return next;
    });
  };

  const handleHide = (e: React.MouseEvent) => {
    e.stopPropagation();
    setIsHidden(true);
    try {
      localStorage.setItem('dsa_mascot_hidden', 'true');
    } catch {}
  };

  const handleUnhide = () => {
    setIsHidden(false);
    try {
      localStorage.setItem('dsa_mascot_hidden', 'false');
    } catch {}
  };

  const currentPose = useCharacterPose(state, motionPaused || displayMinimized || isHidden);

  // If completely hidden by user preference, provide a subtle unobtrusive reopen pill
  if (isHidden) {
    return (
      <aside aria-label="DSA Mascot Companion Dock">
        <button
          onClick={handleUnhide}
          className="fixed bottom-16 right-3 sm:bottom-4 sm:right-4 z-40 px-3 py-1.5 rounded-full bg-amber-500 hover:bg-amber-600 text-stone-900 font-semibold text-xs shadow-lg flex items-center gap-1.5 transition-all motion-reduce:transition-none cursor-pointer border border-amber-400 focus:outline-none focus:ring-2 focus:ring-amber-500"
          title="Restore Miss Minutes Mascot"
        >
          <Sparkles className="w-3.5 h-3.5" />
          <span>Show Companion</span>
        </button>
      </aside>
    );
  }

  // State badge styling
  const getStateBadge = () => {
    switch (state) {
      case 'thinking':
        return { label: 'Thinking...', color: 'bg-amber-500/20 text-amber-700 dark:text-amber-300 border-amber-500/30' };
      case 'explaining':
        return { label: 'Explaining', color: 'bg-blue-500/20 text-blue-700 dark:text-blue-300 border-blue-500/30' };
      case 'celebrating':
        return { label: 'Passed!', color: 'bg-emerald-500/20 text-emerald-700 dark:text-emerald-300 border-emerald-500/30' };
      case 'unavailable':
        return { label: 'AI unavailable', color: 'bg-rose-500/20 text-rose-700 dark:text-rose-300 border-rose-500/30' };
      case 'greeting':
        return { label: 'Hey y\'all!', color: 'bg-orange-500/20 text-orange-700 dark:text-orange-300 border-orange-500/30' };
      case 'idle':
      default:
        return { label: 'Ready to Help', color: 'bg-stone-500/20 text-stone-700 dark:text-stone-300 border-stone-500/30' };
    }
  };

  const stateBadge = getStateBadge();

  return (
    <aside
      aria-label="Interactive DSA Mascot Companion"
      className={cn(
        "fixed z-40 transition-all duration-300 motion-reduce:transition-none select-none",
        // Positioned bottom-right, clearing mobile bottom bars (bottom-16 on small screen, bottom-5 on desktop)
        "bottom-16 right-3 sm:bottom-5 sm:right-5",
        className
      )}
    >
      <div className="relative flex flex-col items-end">
        {!displayMinimized && <button className="text-[10px] text-text-secondary bg-surface border border-border rounded px-2 py-1 mb-1 focus-ring" onClick={() => setMotionPaused(v => !v)} aria-pressed={motionPaused}>{motionPaused ? 'Resume motion' : 'Pause motion'}</button>}
        {/* Responsive Speech Bubble (shows validated coaching observation or status) */}
        {!displayMinimized && !bubbleDismissed && (state === 'explaining' || state === 'celebrating' || state === 'unavailable' || state === 'greeting') && (
          <div
            className="mb-2 max-w-[280px] sm:max-w-[340px] bg-surface-elevated/95 dark:bg-stone-900/95 backdrop-blur-md border border-border dark:border-stone-800 rounded-2xl p-3 shadow-xl animate-in fade-in slide-in-from-bottom-2 duration-200 cursor-pointer text-text-primary"
            role="region"
            aria-label="Mascot Coaching Message"
          >
            <div className="flex items-center justify-between pb-1.5 border-b border-border/50 text-[11px] font-semibold text-text-secondary">
              <span className="flex items-center gap-1.5 text-amber-700 dark:text-amber-400">
                <Sparkles className="w-3.5 h-3.5" />
                <span>Miss Minutes</span>
              </span>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setBubbleDismissed(true);
                }}
                className="text-text-muted hover:text-text-primary p-0.5 rounded transition-colors"
                title="Dismiss bubble"
                aria-label="Dismiss speech bubble"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="pt-2 text-xs leading-relaxed">
              {state === 'celebrating' ? (
                <div className="flex items-start gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-bold text-emerald-700 dark:text-emerald-400">All Tests Passed!</p>
                    <p className="text-text-secondary text-[11px] mt-0.5">
                      Magnificent work! Your algorithm handled all test cases with precision!
                    </p>
                  </div>
                </div>
              ) : state === 'unavailable' ? (
                <div className="flex items-start gap-2">
                  <AlertCircle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-bold text-rose-700 dark:text-rose-400">Coaching unavailable</p>
                    <p className="text-text-secondary text-[11px] mt-0.5">
                      Coaching is unavailable. Continue working or retry from the Coach tab.
                    </p>
                  </div>
                </div>
              ) : state === 'explaining' && latestCoaching ? (
                <div className="space-y-1.5">
                  <div className="flex items-center gap-1 text-[11px] font-semibold text-blue-700 dark:text-blue-400">
                    <MessageSquareQuote className="w-3 h-3" />
                    <span>Observation:</span>
                  </div>
                  <p className="text-text-primary line-clamp-3 font-medium">
                    {latestCoaching.observation}
                  </p>
                  <button type="button" onClick={onOpenCoach} className="text-[10px] text-amber-700 dark:text-amber-400 pt-1 font-semibold flex w-full items-center justify-between focus-visible:outline-2">
                    <span>Open hint & question</span>
                    <span>&rarr;</span>
                  </button>
                </div>
              ) : (
                <p className="text-text-secondary text-[11px]">
                  Hey y'all! Stuck on {problemTitle || 'this problem'}? Click me for Socratic coaching!
                </p>
              )}
            </div>

            {/* Bubble Tail pointer */}
            <div className="absolute -bottom-2 right-10 w-4 h-4 bg-surface-elevated/95 dark:bg-stone-900/95 border-r border-b border-border dark:border-stone-800 transform rotate-45" />
          </div>
        )}

        {/* Mascot Character Container */}
        <div className="group relative flex flex-col items-center">
          {/* Controls Bar */}
          <div className="absolute -top-7 right-2 flex items-center gap-1 bg-surface-elevated/90 dark:bg-stone-900/90 backdrop-blur-xs border border-border/80 dark:border-stone-800 rounded-full px-1.5 py-0.5 shadow-xs opacity-100 sm:opacity-0 group-hover:opacity-100 focus-within:opacity-100 transition-opacity motion-reduce:transition-none z-10">
            {!compact && <button
              onClick={handleToggleMinimize}
              className="text-text-muted hover:text-text-primary p-0.5 rounded transition-colors"
              title={displayMinimized ? "Expand Mascot" : "Minimize Mascot"}
              aria-label={displayMinimized ? "Expand Mascot" : "Minimize Mascot"}
            >
              {displayMinimized ? <Maximize2 className="w-3 h-3" /> : <Minimize2 className="w-3 h-3" />}
            </button>}
            <button
              onClick={handleHide}
              className="text-text-muted hover:text-text-primary p-0.5 rounded transition-colors"
              title="Hide Mascot"
              aria-label="Hide Mascot"
            >
              <X className="w-3 h-3" />
            </button>
          </div>

          {/* Keep one SVG mounted while its dock closes around the clock face. */}
          <div
            onClick={onOpenCoach}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                onOpenCoach();
              }
            }}
            tabIndex={0}
            role="button"
            aria-label={`DSA AI Coach Mascot: ${stateBadge.label}. Click to open coaching session.`}
            data-companion-mini={displayMinimized}
            className={cn(
              "relative flex items-center justify-center overflow-hidden rounded-full cursor-pointer focus:outline-none focus:ring-2 focus:ring-amber-500 transition-[width,height,background-color,border-color,box-shadow] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none",
              displayMinimized
                ? "w-12 h-12 bg-surface-elevated border border-border shadow-md"
                : "w-[135px] h-[170px] border border-transparent"
            )}
          >
            <div
              className="absolute left-1/2 top-1/2 transition-transform duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none"
              style={{
                transform: displayMinimized
                  ? 'translate(-50%, calc(-50% + 5px)) rotate(360deg) scale(0.5)'
                  : 'translate(-50%, -50%) rotate(0deg) scale(1)',
              }}
            >
              <div
                className="transition-[clip-path] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none"
                style={{ clipPath: displayMinimized ? 'circle(34px at 50% 41.5%)' : 'circle(100% at 50% 41.5%)' }}
              >
                <MascotSvg pose={currentPose} size={135} />
              </div>
            </div>
            <span
              className={cn(
                "absolute bottom-0 left-1/2 -translate-x-1/2 whitespace-nowrap px-2.5 py-0.5 rounded-full text-[10px] font-bold border backdrop-blur-xs tracking-wide shadow-xs transition-opacity duration-150 motion-reduce:transition-none",
                displayMinimized ? "opacity-0 pointer-events-none" : "opacity-100",
                stateBadge.color
              )}
              aria-hidden={displayMinimized}
            >
              {stateBadge.label}
            </span>
            <span className={cn(
              "absolute bottom-0 right-0 w-3.5 h-3.5 rounded-full border-2 border-surface pointer-events-none transition-opacity duration-150 motion-reduce:transition-none",
              displayMinimized ? "opacity-100 delay-300 motion-reduce:delay-0" : "opacity-0 delay-0",
              state === 'celebrating' ? 'bg-emerald-500' :
              state === 'thinking' ? 'bg-amber-500' :
              state === 'explaining' ? 'bg-blue-500' :
              state === 'unavailable' ? 'bg-rose-500' : 'bg-orange-500'
            )} />
          </div>
        </div>
      </div>
    </aside>
  );
};
