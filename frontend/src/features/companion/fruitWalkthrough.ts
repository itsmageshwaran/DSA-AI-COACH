export type WindowAction = 'expand' | 'shrink' | 'record' | 'finish';
export interface WindowFrame {
  left: number;
  right: number;
  counts: Record<number, number>;
  best: number;
  bestLeft: number;
  bestRight: number;
  action: 'start' | WindowAction;
  focus: number | null;
  explanation: string;
}
export const FRUIT_EXAMPLES = [
  { name: 'The third fruit', fruits: [1, 2, 1, 3, 2, 2] },
  { name: 'A longer window', fruits: [3, 3, 3, 1, 2, 1, 1, 2] },
  { name: 'One fruit type', fruits: [2, 2, 2, 2] },
  { name: 'Single tree', fruits: [1] },
  { name: 'No trees', fruits: [] },
] as const;
export function nextWindowAction(frame: WindowFrame, length: number): WindowAction | null {
  if (frame.action === 'finish') return null;
  if (Object.keys(frame.counts).length > 2) return 'shrink';
  if (frame.action === 'expand' || frame.action === 'shrink') return 'record';
  return frame.right + 1 < length ? 'expand' : 'finish';
}
export function buildFruitWalkthrough(fruits: readonly number[]): WindowFrame[] {
  if (fruits.some((fruit) => !Number.isSafeInteger(fruit)))
    throw new Error('Fruit types must be integers.');
  let left = 0;
  let right = -1;
  let best = 0;
  let bestLeft = 0;
  let bestRight = -1;
  const counts: Record<number, number> = {};
  const frames: WindowFrame[] = [];
  const push = (action: WindowFrame['action'], focus: number | null, explanation: string) => {
    frames.push({
      left,
      right,
      best,
      bestLeft,
      bestRight,
      counts: { ...counts },
      action,
      focus,
      explanation,
    });
  };
  push(
    'start',
    null,
    'Two baskets, one type in each. We are looking for the longest continuous row containing at most two fruit types.',
  );
  while (right + 1 < fruits.length) {
    right++;
    counts[fruits[right]] = (counts[fruits[right]] ?? 0) + 1;
    push(
      'expand',
      right,
      Object.keys(counts).length > 2
        ? 'A third fruit type entered. Our window is temporarily invalid. Remove fruit from the left until only two types remain.'
        : `Tree ${right} enters the window. Count this fruit before deciding whether our two-basket rule still holds.`,
    );
    while (Object.keys(counts).length > 2) {
      const removed = left;
      counts[fruits[left]]--;
      if (counts[fruits[left]] === 0) delete counts[fruits[left]];
      left++;
      push(
        'shrink',
        removed,
        Object.keys(counts).length > 2
          ? 'That fruit type is still present elsewhere. Move left again: removing one tree does not always remove a type.'
          : 'Only two types remain. The window is valid again; now we can compare its length with our best.',
      );
    }
    if (right - left + 1 > best) {
      best = right - left + 1;
      bestLeft = left;
      bestRight = right;
    }
    push(
      'record',
      right,
      `This valid window has ${right - left + 1} trees. Our longest valid window so far has ${best}.`,
    );
  }
  push(
    'finish',
    null,
    `Walkthrough complete: the longest valid row has ${best} trees. This is the example algorithm's result, not a test of your code.`,
  );
  return frames;
}
export const ACTION_LABELS: Record<WindowAction, string> = {
  expand: 'Move right: add a tree',
  shrink: 'Move left: remove a tree',
  record: 'Compare the valid window',
  finish: 'Finish the walkthrough',
};
export function walkthroughHint(frame: WindowFrame, tier: number): string {
  const invalid = Object.keys(frame.counts).length > 2;
  const hints = invalid
    ? [
        'How many distinct fruit types can two baskets hold?',
        'The current window has three types. Keep the right edge where it is and reduce the window from the left.',
        'Decrease the count of fruits[left], delete its entry if the count reaches zero, then increment left. Repeat while there are more than two types.',
      ]
    : [
        'What makes a continuous row valid for two baskets?',
        'Track the frequency of each fruit inside the window, rather than collecting disconnected trees.',
        'For a valid window, compare right - left + 1 with your best length. Each pointer only moves forward, so total pointer movement is linear.',
      ];
  return hints[Math.max(0, Math.min(2, tier))];
}
