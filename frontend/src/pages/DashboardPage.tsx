import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Play,
  CheckCircle2,
  TrendingUp,
  Compass,
  Code2,
  LayoutDashboard,
  Target,
  Zap,
  ArrowRight,
  Trophy,
  CalendarClock,
  RefreshCw,
  History,
} from 'lucide-react';
import { learningApi } from '../services/learning';
import type { ProgressSummary, RecommendationResponse, LearningPath } from '../services/learning';
import { useAuth } from '../features/auth/AuthContext';
import { Button } from '../components/ui/Button';
import { Card, CardContent } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { DifficultyBadge } from '../components/ui/DifficultyBadge';
import { ProgressRing } from '../components/ui/ProgressRing';
import { Skeleton } from '../components/ui/Skeleton';
import { StateBanner } from '../components/ui/StateBanner';
import { MissMinutesMascot } from '../components/miss-minutes/MissMinutesMascot';
import { platformApi } from '../services/platform';
import type { RevisionDigestResponse } from '../services/platform';
import { cn } from '../lib/utils';

interface SavedSessionItem {
  id: string;
  title: string;
  concept?: string;
}

function getSavedSession(userId?: string): SavedSessionItem | null {
  if (!userId) return null;
  try {
    const raw = localStorage.getItem(`dsa_last_problem_${userId}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<SavedSessionItem>;
    return parsed?.id && parsed?.title ? { id: parsed.id, title: parsed.title, concept: parsed.concept } : null;
  } catch {
    return null;
  }
}

export function DashboardPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [metrics, setMetrics] = useState<ProgressSummary | null>(null);
  const [recommendation, setRecommendation] = useState<RecommendationResponse | null>(null);
  const [path, setPath] = useState<LearningPath | null>(null);
  const [revisionDigest, setRevisionDigest] = useState<RevisionDigestResponse | null>(null);
  const [digestFeedback, setDigestFeedback] = useState<{ tone: 'success' | 'error'; text: string } | null>(null);
  const [isRefreshingDigest, setIsRefreshingDigest] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const lastSession = getSavedSession(user?.id);

  const browserTz = typeof Intl !== 'undefined'
    ? (Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC')
    : 'UTC';

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const [progressData, nextProbData, pathData, revData] = await Promise.all([
        learningApi.getProgressSummary(),
        learningApi.getNextProblem().catch(() => null),
        learningApi.getEnrolledPath().catch(() => null),
        platformApi.getRevisionSummary(browserTz).catch(() => null),
      ]);
      setMetrics(progressData);
      setRecommendation(nextProbData);
      setPath(pathData);
      setRevisionDigest(revData);
    } catch (err: any) {
      setLoadError(err?.message || 'Unable to load dashboard summary.');
    } finally {
      setIsLoading(false);
    }
  }, [browserTz]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleGenerateDigest = async () => {
    setIsRefreshingDigest(true);
    setDigestFeedback(null);
    try {
      await platformApi.triggerRevisionDigest(browserTz);
      const refreshed = await platformApi.getRevisionSummary(browserTz);
      setRevisionDigest(refreshed);
      setDigestFeedback({ tone: 'success', text: `Synced revision digest for ${refreshed.timezone}.` });
    } catch (err: any) {
      setDigestFeedback({ tone: 'error', text: err?.message || 'Could not sync daily revision digest.' });
    } finally {
      setIsRefreshingDigest(false);
    }
  };

  const firstName = user?.name?.split(' ')[0] || 'Learner';
  const careerGoal = user?.profile?.career_goal;
  const focusConcept = recommendation?.concept || recommendation?.topic || recommendation?.roadmap_phase;
  const completionPct = Math.round(metrics?.completion_percentage ?? 0);

  if (isLoading) {
    return (
      <div className="p-4 sm:p-6 lg:p-8 max-w-7xl mx-auto space-y-6 min-w-0">
        <Skeleton className="h-28 w-full rounded-2xl" />
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-4">
            <Skeleton className="h-44 w-full rounded-xl" />
            <Skeleton className="h-40 w-full rounded-xl" />
          </div>
          <div className="space-y-4">
            <Skeleton className="h-24 w-full rounded-xl" />
            <Skeleton className="h-24 w-full rounded-xl" />
            <Skeleton className="h-24 w-full rounded-xl" />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="w-full max-w-7xl mx-auto p-4 sm:p-6 lg:p-8 space-y-7 pb-24 font-sans text-text-primary min-w-0 animate-fade-in">
      {loadError && (
        <StateBanner
          tone="error"
          title="Some dashboard metrics could not load"
          description={loadError}
          onRetry={loadData}
        />
      )}

      {/* Header / Greeting */}
      <header className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-border pb-6 min-w-0">
        <div className="space-y-2 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline" className="bg-accent-subtle text-accent border-accent-border text-xs font-semibold gap-1.5 py-1">
              <Target className="w-3.5 h-3.5" />
              {careerGoal || 'DSA Mastery'}
            </Badge>
            {lastSession && (
              <button
                type="button"
                onClick={() => navigate(`/workspace/${lastSession.id}`)}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-surface border border-border hover:border-accent-border text-xs font-medium text-text-secondary hover:text-text-primary transition-colors cursor-pointer focus-ring"
              >
                <History className="w-3.5 h-3.5 text-accent" />
                <span>Resume: {lastSession.title}</span>
              </button>
            )}
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-text-primary">
            Welcome back, {firstName}.
          </h1>
          <p className="text-text-secondary text-sm sm:text-base leading-relaxed">
            {focusConcept
              ? `Current roadmap focus: ${focusConcept}.`
              : 'Pick up your next recommended problem or explore a core concept.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <Button
            variant="outline"
            onClick={() => navigate('/problems')}
            className="flex-1 sm:flex-none"
          >
            Browse Problems
          </Button>
          <Button
            size="lg"
            onClick={() => {
              if (recommendation?.exercise_id) {
                navigate(`/workspace/${recommendation.exercise_id}`);
              } else {
                navigate('/learn');
              }
            }}
            className="flex-1 sm:flex-none gap-2"
          >
            <Play className="w-4 h-4 fill-current" />
            <span>{recommendation?.exercise_id ? 'Continue Learning' : 'Open Roadmap'}</span>
          </Button>
        </div>
      </header>

      {/* Main Grid: 2 cols Main / 1 col Analytics */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 lg:gap-8 min-w-0">
        {/* Main Column */}
        <div className="lg:col-span-2 space-y-7 min-w-0">
          {/* Next Best Action Card */}
          <section aria-labelledby="next-action-heading" className="space-y-3 min-w-0">
            <h2 id="next-action-heading" className="text-xs font-bold tracking-wider text-text-muted uppercase flex items-center gap-2">
              <Compass className="w-4 h-4 text-accent" />
              <span>Next Best Action</span>
            </h2>

            {recommendation ? (
              <Card className="border-l-2 border-l-accent hover:border-border-hover transition-colors overflow-hidden shadow-2xs">
                <CardContent className="p-5 sm:p-6">
                  <div className="flex flex-col gap-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-bold text-accent uppercase tracking-wider">
                        {focusConcept || 'Recommended Practice'}
                      </span>
                      <DifficultyBadge difficulty={recommendation.difficulty} />
                    </div>

                    <div className="flex flex-col sm:flex-row gap-4 sm:items-center justify-between">
                      <div className="flex-1 space-y-2.5 min-w-0">
                        <div className="flex items-center gap-3 min-w-0">
                          <div className="bg-surface-muted text-accent p-2.5 rounded-lg shrink-0 border border-border">
                            <Code2 className="w-5 h-5" />
                          </div>
                          <h3 className="text-lg sm:text-xl font-bold text-text-primary truncate">
                            {recommendation.title}
                          </h3>
                        </div>
                        <div className="flex items-start gap-2 text-xs sm:text-sm text-text-secondary bg-surface-muted/70 p-3 rounded-lg border border-border/70">
                          <Zap className="w-4 h-4 shrink-0 text-accent mt-0.5" />
                          <p className="leading-relaxed">
                            <span className="font-semibold text-text-primary">Why next: </span>
                            {recommendation.reason}
                          </p>
                        </div>
                      </div>

                      <div className="flex flex-col sm:flex-row lg:flex-col gap-2 w-full sm:w-auto shrink-0">
                        <Button
                          onClick={() => {
                            if (recommendation.exercise_id) {
                              navigate(`/workspace/${recommendation.exercise_id}`);
                            } else {
                              navigate('/problems');
                            }
                          }}
                          variant="primary"
                          className="w-full sm:w-auto"
                        >
                          {recommendation.exercise_id ? 'Start Problem' : 'Browse Problems'}
                        </Button>
                        {focusConcept && (
                          <Button
                            onClick={() => {
                              const slug = focusConcept.toLowerCase().replace(/[^a-z0-9]+/g, '-');
                              navigate(`/topics/${slug}`);
                            }}
                            variant="outline"
                            size="sm"
                            className="w-full sm:w-auto"
                          >
                            Study Concept
                          </Button>
                        )}
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ) : (
              <Card className="shadow-2xs">
                <CardContent className="p-6 sm:p-8 flex flex-col sm:flex-row items-center justify-between gap-4">
                  <div className="flex items-center gap-3 text-left">
                    <div className="w-10 h-10 rounded-lg bg-surface-muted border border-border flex items-center justify-center shrink-0">
                      <CheckCircle2 className="w-5 h-5 text-success" />
                    </div>
                    <div>
                      <h3 className="text-base font-bold text-text-primary">No Pending Recommendation</h3>
                      <p className="text-xs text-text-secondary mt-0.5">
                        Explore the roadmap or solve challenges directly from the problem library.
                      </p>
                    </div>
                  </div>
                  <Button onClick={() => navigate('/problems')} variant="outline" size="sm" className="shrink-0">
                    Browse Problems
                  </Button>
                </CardContent>
              </Card>
            )}
          </section>

          {/* Miss Minutes Due Revisions & Scheduled Summary */}
          <section id="revisions" aria-labelledby="revisions-heading" className="space-y-3 min-w-0">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 id="revisions-heading" className="text-xs font-bold tracking-wider text-text-muted uppercase flex items-center gap-2">
                <CalendarClock className="w-4 h-4 text-accent" />
                <span>Due Revisions ({revisionDigest?.timezone || browserTz})</span>
              </h2>
              <Button
                variant="outline"
                size="sm"
                onClick={handleGenerateDigest}
                disabled={isRefreshingDigest}
                className="text-xs"
              >
                <RefreshCw className={cn('w-3.5 h-3.5 mr-1.5', isRefreshingDigest && 'animate-spin')} />
                {isRefreshingDigest ? 'Scheduling...' : 'Sync Daily Digest'}
              </Button>
            </div>

            {digestFeedback && (
              <StateBanner
                tone={digestFeedback.tone}
                title={digestFeedback.tone === 'success' ? 'Revision digest updated' : 'Digest sync failed'}
                description={digestFeedback.text}
                className="p-3"
              />
            )}

            <Card className="border-accent-border bg-surface shadow-2xs">
              <CardContent className="p-5 flex flex-col sm:flex-row gap-4 items-start">
                <MissMinutesMascot
                  mood={revisionDigest && revisionDigest.due_revisions_count > 0 ? 'speaking' : 'idle'}
                  size="md"
                  showMotionToggle
                />
                <div className="flex-1 space-y-2.5 min-w-0">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-bold text-text-primary">
                      {revisionDigest?.due_revisions_count
                        ? `${revisionDigest.due_revisions_count} Spaced-Repetition Concept(s) Due`
                        : 'Spaced-Repetition Queue Clear'}
                    </span>
                    <div className="flex items-center gap-3 text-xs">
                      <button
                        type="button"
                        onClick={() => navigate('/js-lab')}
                        className="font-semibold text-accent hover:underline cursor-pointer focus-ring rounded"
                      >
                        JS Core Lab
                      </button>
                      <a
                        href="/catalog"
                        className="font-semibold text-text-secondary hover:text-text-primary hover:underline focus-ring rounded"
                      >
                        SSR Catalogue
                      </a>
                    </div>
                  </div>

                  {revisionDigest?.due_revisions && revisionDigest.due_revisions.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {revisionDigest.due_revisions.slice(0, 5).map((rev) => (
                        <button
                          type="button"
                          key={rev.concept_id}
                          onClick={() => {
                            const slug = rev.concept_name.toLowerCase().replace(/[^a-z0-9]+/g, '-');
                            navigate(`/topics/${slug}`);
                          }}
                          className="px-2.5 py-1 rounded-md bg-accent-subtle border border-accent-border text-xs font-medium text-accent hover:bg-accent/20 transition-colors cursor-pointer focus-ring"
                        >
                          {rev.concept_name} · {rev.interval_days}d
                        </button>
                      ))}
                    </div>
                  )}

                  {revisionDigest?.summaries && revisionDigest.summaries.length > 0 ? (
                    <p className="text-xs text-text-secondary bg-surface-muted rounded-lg p-3 border border-border leading-relaxed">
                      <strong className="text-text-primary">Scheduled Summary ({revisionDigest.summaries[0].period_key}):</strong>{' '}
                      {revisionDigest.summaries[0].summary_text}
                    </p>
                  ) : (
                    <p className="text-xs text-text-secondary leading-relaxed">
                      No digest has been generated for today yet. Use &ldquo;Sync Daily Digest&rdquo; to compute your timezone-aware revision summary.
                    </p>
                  )}
                </div>
              </CardContent>
            </Card>
          </section>

          {/* Roadmap Progress Overview */}
          <section aria-labelledby="roadmap-heading" className="space-y-3 min-w-0">
            <h2 id="roadmap-heading" className="text-xs font-bold tracking-wider text-text-muted uppercase flex items-center gap-2">
              <LayoutDashboard className="w-4 h-4 text-accent" />
              <span>Roadmap Progress</span>
            </h2>

            {path ? (
              <Card className="hover:border-border-hover transition-colors shadow-2xs">
                <CardContent className="p-5 sm:p-6 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="min-w-0">
                      <h3 className="text-base font-bold text-text-primary">{path.title}</h3>
                      <p className="text-xs text-text-secondary mt-0.5 line-clamp-2">{path.description}</p>
                    </div>
                    <Button variant="outline" size="sm" onClick={() => navigate('/learn')} className="shrink-0">
                      View Roadmap <ArrowRight className="w-3.5 h-3.5 ml-1" />
                    </Button>
                  </div>

                  <div className="space-y-1.5 pt-1">
                    <div className="flex justify-between text-xs font-semibold text-text-secondary">
                      <span>Curriculum Completion</span>
                      <span className="text-text-primary font-bold">{completionPct}%</span>
                    </div>
                    <div className="w-full h-2 bg-surface-muted rounded-full overflow-hidden border border-border">
                      <div
                        className="bg-accent h-full rounded-full transition-all duration-500"
                        style={{ width: `${completionPct}%` }}
                      />
                    </div>
                  </div>
                </CardContent>
              </Card>
            ) : (
              <Card className="shadow-2xs">
                <CardContent className="p-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-text-secondary">
                  <p className="text-sm">Start your personalized roadmap to track phase-by-phase mastery.</p>
                  <Button onClick={() => navigate('/learn')} variant="outline" size="sm" className="shrink-0">
                    Open Roadmap
                  </Button>
                </CardContent>
              </Card>
            )}
          </section>
        </div>

        {/* Right Column: Progress Snapshot */}
        <aside aria-labelledby="snapshot-heading" className="space-y-3 min-w-0">
          <h2 id="snapshot-heading" className="text-xs font-bold tracking-wider text-text-muted uppercase flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-accent" />
            <span>Progress Snapshot</span>
          </h2>

          <div className="grid grid-cols-1 sm:grid-cols-3 lg:grid-cols-1 gap-3.5 min-w-0">
            <Card className="p-5 flex items-center gap-4 hover:border-border-hover transition-colors shadow-2xs">
              <div className="shrink-0">
                <ProgressRing progress={metrics?.completion_percentage ?? 0} size={52} strokeWidth={5} colorClass="text-accent" />
              </div>
              <div className="min-w-0">
                <span className="text-2xl font-bold text-text-primary block leading-none">{completionPct}%</span>
                <span className="text-xs font-semibold text-text-muted uppercase tracking-wider mt-1.5 block">
                  Curriculum Completed
                </span>
              </div>
            </Card>

            <Card className="p-5 flex items-center gap-4 hover:border-border-hover transition-colors shadow-2xs">
              <div className="w-11 h-11 rounded-lg bg-success-subtle text-success flex items-center justify-center shrink-0 border border-success/20">
                <CheckCircle2 className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <span className="text-2xl font-bold text-text-primary block leading-none">
                  {metrics?.total_lessons_completed ?? 0}
                </span>
                <span className="text-xs font-semibold text-text-muted uppercase tracking-wider mt-1.5 block">
                  Lessons Mastered
                </span>
              </div>
            </Card>

            <Card className="p-5 flex items-center gap-4 hover:border-border-hover transition-colors shadow-2xs">
              <div className="w-11 h-11 rounded-lg bg-accent-subtle text-accent flex items-center justify-center shrink-0 border border-accent-border">
                <Trophy className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <span className="text-2xl font-bold text-text-primary block leading-none">
                  {metrics?.average_score != null ? `${Math.round(metrics.average_score)}%` : '—'}
                </span>
                <span className="text-xs font-semibold text-text-muted uppercase tracking-wider mt-1.5 block">
                  Average Score
                </span>
              </div>
            </Card>
          </div>
        </aside>
      </div>
    </div>
  );
}
