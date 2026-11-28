import { Badge } from './Badge';
import { cn } from '../../lib/utils';

interface DifficultyBadgeProps {
  difficulty?: string | null;
  className?: string;
}

export function DifficultyBadge({ difficulty, className }: DifficultyBadgeProps) {
  const raw = (difficulty || 'easy').trim();
  const normalized = raw.toLowerCase();

  let toneClass = 'bg-surface-muted text-text-secondary border-border';
  if (normalized.includes('easy')) {
    toneClass = 'bg-success-subtle text-success border-success/25';
  } else if (normalized.includes('medium')) {
    toneClass = 'bg-warning-subtle text-warning border-warning/30';
  } else if (normalized.includes('hard') || normalized.includes('advanced')) {
    toneClass = 'bg-error-subtle text-error border-error/25';
  }

  return (
    <Badge
      variant="outline"
      className={cn('text-[11px] font-semibold capitalize shrink-0', toneClass, className)}
    >
      {raw.replace(/_/g, ' ')}
    </Badge>
  );
}

interface TierBadgeProps {
  tier?: string | null;
  className?: string;
}

export function TierBadge({ tier, className }: TierBadgeProps) {
  if (!tier) return null;
  const normalized = tier.toLowerCase();

  const toneClass =
    normalized === 'basic'
      ? 'bg-success-subtle text-success border-success/25'
      : normalized === 'intermediate'
        ? 'bg-accent-subtle text-accent border-accent-border'
        : 'bg-error-subtle text-error border-error/25';

  return (
    <Badge
      variant="outline"
      className={cn('text-[10px] font-semibold capitalize shrink-0', toneClass, className)}
    >
      {tier}
    </Badge>
  );
}
