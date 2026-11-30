import { useEffect, useRef, useState } from 'react';
import { getCompanionPose } from './animationMath';
import type { CompanionPose, CompanionState } from './types';
import { useReducedMotion } from './useReducedMotion';

export function useCharacterPose(
  state: CompanionState,
  paused = false,
  cue = 0,
  gazeX?: number,
  gazeY = 0.7,
): CompanionPose {
  const reduced = useReducedMotion();
  const [visible, setVisible] = useState(() => !document.hidden);
  const [pose, setPose] = useState(() => getCompanionPose(state, 0, true));
  const current = useRef(pose);
  const elapsed = useRef(0);
  useEffect(() => {
    const onVisibility = () => setVisible(!document.hidden);
    document.addEventListener('visibilitychange', onVisibility);
    return () => document.removeEventListener('visibilitychange', onVisibility);
  }, []);
  useEffect(() => {
    elapsed.current = 0;
    if (paused || !visible) return;
    if (reduced) {
      const still = getCompanionPose(state, 0, true);
      if (gazeX !== undefined) {
        still.pupilOffsetX = gazeX;
        still.pupilOffsetY = gazeY;
      }
      current.current = still;
      setPose(still);
      return;
    }
    let frame = 0;
    let previous = 0;
    let lastPaint = 0;
    const tick = (now: number) => {
      const dt = previous ? Math.min(now - previous, 64) : 16;
      previous = now;
      elapsed.current += dt;
      if (now - lastPaint >= 1000 / 30) {
        const target = getCompanionPose(state, elapsed.current, false);
        if (gazeX !== undefined) {
          target.pupilOffsetX = gazeX;
          target.pupilOffsetY = gazeY;
        }
        const blend = 1 - Math.exp(-Math.min(now - lastPaint, 64) / 95);
        const next = { ...target };
        for (const key of Object.keys(target) as (keyof CompanionPose)[]) {
          if (typeof target[key] === 'number') {
            (next as unknown as Record<string, unknown>)[key] =
              Number(current.current[key]) +
              (Number(target[key]) - Number(current.current[key])) * blend;
          }
        }
        current.current = next;
        setPose(next);
        lastPaint = now;
      }
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [state, paused, reduced, visible, cue, gazeX, gazeY]);
  return pose;
}
