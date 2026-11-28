import React from 'react';
import { AlertTriangle, CheckCircle2, Info, Loader2, RefreshCw, ServerOff } from 'lucide-react';
import { cn } from '../../lib/utils';
import { Button } from './Button';

export type BannerTone = 'loading' | 'empty' | 'error' | 'unavailable' | 'success' | 'info';

interface StateBannerProps {
  tone: BannerTone;
  title: string;
  description?: string;
  onRetry?: () => void;
  retryLabel?: string;
  action?: React.ReactNode;
  className?: string;
}

const TONE_STYLES: Record<BannerTone, { container: string; icon: string; Component: typeof Info }> = {
  loading: {
    container: 'bg-surface border-border text-text-primary',
    icon: 'text-accent',
    Component: Loader2,
  },
  empty: {
    container: 'bg-surface border-border text-text-primary',
    icon: 'text-text-muted',
    Component: Info,
  },
  info: {
    container: 'bg-accent-subtle/60 border-accent-border text-text-primary',
    icon: 'text-accent',
    Component: Info,
  },
  success: {
    container: 'bg-success-subtle border-success/25 text-text-primary',
    icon: 'text-success',
    Component: CheckCircle2,
  },
  unavailable: {
    container: 'bg-warning-subtle border-warning/30 text-text-primary',
    icon: 'text-warning',
    Component: ServerOff,
  },
  error: {
    container: 'bg-error-subtle border-error/30 text-text-primary',
    icon: 'text-error',
    Component: AlertTriangle,
  },
};

export function StateBanner({
  tone,
  title,
  description,
  onRetry,
  retryLabel = 'Retry',
  action,
  className,
}: StateBannerProps) {
  const style = TONE_STYLES[tone];
  const Icon = style.Component;
  const role = tone === 'error' || tone === 'unavailable' ? 'alert' : 'status';

  return (
    <div
      role={role}
      className={cn(
        'rounded-xl border p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3',
        style.container,
        className
      )}
    >
      <div className="flex items-start gap-3 min-w-0">
        <Icon
          className={cn(
            'w-5 h-5 shrink-0 mt-0.5',
            style.icon,
            tone === 'loading' && 'animate-spin'
          )}
          aria-hidden="true"
        />
        <div className="min-w-0 space-y-0.5">
          <p className="text-sm font-semibold text-text-primary">{title}</p>
          {description && (
            <p className="text-xs text-text-secondary leading-relaxed break-words">{description}</p>
          )}
        </div>
      </div>

      {(onRetry || action) && (
        <div className="flex items-center gap-2 shrink-0">
          {action}
          {onRetry && (
            <Button variant="outline" size="sm" onClick={onRetry} className="gap-1.5">
              <RefreshCw className="w-3.5 h-3.5" />
              <span>{retryLabel}</span>
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
