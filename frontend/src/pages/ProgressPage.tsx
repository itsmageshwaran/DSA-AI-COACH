import { useCallback, useEffect, useState } from 'react';
import {
  Target,
  TrendingUp,
  Brain,
  Trophy,
  Star,
  ArrowUpRight,
  CheckCircle2,
  Lock,
  Database,
  Upload,
  Trash2,
  Search,
  CreditCard,
  FileText,
} from 'lucide-react';
import { learningApi } from '../services/learning';
import type { ConceptMasteryResponse, ProgressSummary, AchievementResponse, LearningPath } from '../services/learning';
import { platformApi } from '../services/platform';
import type { AnalyticsSummary, MongoSession, StudyImportItem } from '../services/platform';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Skeleton } from '../components/ui/Skeleton';
import { StateBanner } from '../components/ui/StateBanner';
import { useAuth } from '../features/auth/AuthContext';
import { cn } from '../lib/utils';

function masteryBarClass(pct: number): string {
  if (pct >= 80) return 'bg-success';
  if (pct >= 50) return 'bg-accent';
  if (pct >= 25) return 'bg-warning';
  return 'bg-error';
}

function masteryLabel(pct: number): { text: string; className: string; badgeClass: string } {
  if (pct >= 80) {
    return { text: 'Mastered', className: 'text-success', badgeClass: 'bg-success-subtle text-success border-success/25' };
  }
  if (pct >= 50) {
    return { text: 'Proficient', className: 'text-accent', badgeClass: 'bg-accent-subtle text-accent border-accent-border' };
  }
  if (pct >= 25) {
    return { text: 'Learning', className: 'text-warning', badgeClass: 'bg-warning-subtle text-warning border-warning/30' };
  }
  return { text: 'Beginner', className: 'text-error', badgeClass: 'bg-error-subtle text-error border-error/25' };
}

export function ProgressPage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState<ProgressSummary | null>(null);
  const [concepts, setConcepts] = useState<ConceptMasteryResponse[]>([]);
  const [achievements, setAchievements] = useState<AchievementResponse[]>([]);
  const [path, setPath] = useState<LearningPath | null>(null);
  const [coreError, setCoreError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const [mongoSummary, setMongoSummary] = useState<AnalyticsSummary | null>(null);
  const [mongoSessions, setMongoSessions] = useState<MongoSession[]>([]);
  const [mongoError, setMongoError] = useState<string | null>(null);
  const [isMongoLoading, setIsMongoLoading] = useState(true);

  const [studyImports, setStudyImports] = useState<StudyImportItem[]>([]);
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [noteQuery, setNoteQuery] = useState('');
  const [hasSearchedNotes, setHasSearchedNotes] = useState(false);
  const [noteMatches, setNoteMatches] = useState<Array<{ id: string; text: string; score: number }>>([]);

  const [subscription, setSubscription] = useState<{ billing_mode: string; plan: string } | null>(null);
  const [checkoutResult, setCheckoutResult] = useState<{ tone: 'info' | 'error'; text: string } | null>(null);

  const loadExtraPanels = useCallback(async () => {
    setIsMongoLoading(true);
    try {
      const [mSum, mSess] = await Promise.all([
        platformApi.getAnalyticsSummary(),
        platformApi.listAnalyticsSessions(),
      ]);
      setMongoSummary(mSum);
      setMongoSessions(mSess);
      setMongoError(null);
    } catch (err: any) {
      setMongoError(err?.message || 'MongoDB analytics unavailable');
    } finally {
      setIsMongoLoading(false);
    }

    platformApi.listStudyImports().then(setStudyImports).catch(() => {});
    platformApi.getSubscription().then(setSubscription).catch(() => {});
  }, []);

  const loadCoreData = useCallback(async () => {
    setIsLoading(true);
    setCoreError(null);
    try {
      const [summaryData, conceptsData, achievementsData, pathData] = await Promise.all([
        learningApi.getProgressSummary(),
        learningApi.getConceptMastery(),
        learningApi.getAchievements(),
        learningApi.getEnrolledPath().catch(() => null),
      ]);
      setSummary(summaryData);
      setConcepts(conceptsData);
      setAchievements(achievementsData);
      setPath(pathData);
    } catch (err: any) {
      setCoreError(err?.message || 'Failed to load progress data.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCoreData();
    loadExtraPanels();
  }, [loadCoreData, loadExtraPanels]);

  const handleCreateDemoMongoSession = async () => {
    setMongoError(null);
    try {
      const created = await platformApi.createAnalyticsSession('demo_two_sum', 'Arrays', 'easy');
      await platformApi.appendAnalyticsEvent(created.id, { event_type: 'hint_requested', hint_tier: 1, duration_ms: 900 });
      await platformApi.appendAnalyticsEvent(created.id, { event_type: 'code_run', passed: true, duration_ms: 350 });
      await platformApi.updateSessionFeedback(created.id, 5, true, 'Logged from Progress Analytics');
      await loadExtraPanels();
    } catch (err: any) {
      setMongoError(err?.message || 'MongoDB unavailable');
    }
  };

  const handleDeleteMongoSession = async (id: string) => {
    try {
      await platformApi.deleteAnalyticsSession(id);
      await loadExtraPanels();
    } catch (err: any) {
      setMongoError(err?.message || 'Delete failed');
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadStatus('Uploading and indexing note...');
    setUploadError(null);
    try {
      const created = await platformApi.uploadStudyNote(file);
      setUploadStatus(`Indexed "${created.parsed_title}" (${created.chunk_count} chunk(s))`);
      const updated = await platformApi.listStudyImports();
      setStudyImports(updated);
    } catch (err: any) {
      setUploadStatus(null);
      setUploadError(err?.message || 'Upload rejected');
    } finally {
      e.target.value = '';
    }
  };

  const handleSearchNotes = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!noteQuery.trim()) return;
    setHasSearchedNotes(true);
    try {
      const res = await platformApi.searchPersonalNotes(noteQuery.trim(), 3);
      setNoteMatches(res);
    } catch {
      setNoteMatches([]);
    }
  };

  const handleSandboxCheckout = async () => {
    setCheckoutResult(null);
    try {
      const res = await platformApi.createCheckout('PRO');
      setCheckoutResult({
        tone: 'info',
        text: `Checkout initialized (${res.mode}): session ${res.session_id}`,
      });
    } catch (err: any) {
      setCheckoutResult({
        tone: 'error',
        text: err?.message || 'Checkout unavailable',
      });
    }
  };

  if (isLoading) {
    return (
      <div className="p-4 sm:p-6 lg:p-8 max-w-7xl mx-auto space-y-6">
        <Skeleton className="h-24 w-full rounded-2xl" />
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-28 rounded-xl" />)}
        </div>
        <Skeleton className="h-64 w-full rounded-xl" />
      </div>
    );
  }

  const overallMastery = concepts.length > 0
    ? Math.round(concepts.reduce((acc, curr) => acc + (curr.mastery_percentage ?? 0), 0) / concepts.length)
    : 0;

  const totalProblemsSolved = summary?.total_lessons_completed ?? 0;
  const careerGoal = user?.profile?.career_goal || 'DSA Mastery';
  const strengths = concepts.filter((c) => (c.mastery_percentage ?? 0) >= 70);
  const focusAreas = concepts.filter((c) => (c.mastery_percentage ?? 0) < 70);

  return (
    <div className="w-full max-w-7xl mx-auto p-4 sm:p-6 lg:p-8 space-y-8 animate-fade-in pb-24 font-sans text-text-primary min-w-0">
      {coreError && (
        <StateBanner
          tone="error"
          title="Could not load progress summary"
          description={coreError}
          onRetry={loadCoreData}
        />
      )}

      {/* Header */}
      <header className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-border pb-6">
        <div className="space-y-1.5 min-w-0">
          <Badge variant="outline" className="bg-accent-subtle text-accent border-accent-border text-xs font-semibold gap-1.5 py-1">
            <Target className="w-3.5 h-3.5" />
            {careerGoal} Track
          </Badge>
          <h1 className="text-2xl sm:text-3xl font-bold text-text-primary tracking-tight">
            Progress &amp; Learning Analytics
          </h1>
          <p className="text-text-secondary text-sm max-w-2xl leading-relaxed">
            Inspect verified mastery metrics, MongoDB session telemetry, personal study imports, and subscription status.
          </p>
        </div>

        {path && (
          <div className="flex flex-col sm:items-end bg-surface p-3.5 rounded-xl border border-border shrink-0 shadow-2xs">
            <span className="text-xs font-semibold text-text-secondary mb-1.5">Roadmap Completion</span>
            <div className="flex items-center gap-3">
              <div className="w-36 sm:w-44 h-2 bg-surface-muted rounded-full overflow-hidden border border-border">
                <div
                  className="h-full bg-accent rounded-full transition-all duration-500"
                  style={{ width: `${summary?.completion_percentage ?? 0}%` }}
                />
              </div>
              <span className="text-sm font-bold text-text-primary w-10 text-right">
                {Math.round(summary?.completion_percentage ?? 0)}%
              </span>
            </div>
          </div>
        )}
      </header>

      {/* 4-Card Summary Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 min-w-0">
        <Card className="p-5 flex items-center gap-4 shadow-2xs">
          <div className="w-11 h-11 bg-accent-subtle text-accent rounded-lg flex items-center justify-center shrink-0 border border-accent-border">
            <Target className="w-5 h-5" />
          </div>
          <div>
            <p className="text-2xl font-bold text-text-primary leading-none">{totalProblemsSolved}</p>
            <p className="text-text-secondary font-medium text-xs mt-1">Lessons Completed</p>
          </div>
        </Card>

        <Card className="p-5 flex items-center gap-4 shadow-2xs">
          <div className="w-11 h-11 bg-success-subtle text-success rounded-lg flex items-center justify-center shrink-0 border border-success/25">
            <Trophy className="w-5 h-5" />
          </div>
          <div>
            <p className="text-2xl font-bold text-text-primary leading-none">{achievements?.length ?? 0}</p>
            <p className="text-text-secondary font-medium text-xs mt-1">Achievements Unlocked</p>
          </div>
        </Card>

        <Card className="p-5 flex items-center gap-4 shadow-2xs">
          <div className="w-11 h-11 bg-warning-subtle text-warning rounded-lg flex items-center justify-center shrink-0 border border-accent-border">
            <TrendingUp className="w-5 h-5" />
          </div>
          <div>
            <p className="text-2xl font-bold text-text-primary leading-none">
              {summary?.average_score != null ? `${Math.round(summary.average_score)}%` : '—'}
            </p>
            <p className="text-text-secondary font-medium text-xs mt-1">Average Score</p>
          </div>
        </Card>

        <Card className="p-5 flex items-center gap-4 border-accent-border shadow-2xs">
          <div className="w-11 h-11 bg-accent-subtle text-accent rounded-lg flex items-center justify-center shrink-0 border border-accent-border">
            <Brain className="w-5 h-5" />
          </div>
          <div>
            <p className="text-2xl font-bold text-accent leading-none">{overallMastery}%</p>
            <p className="text-text-secondary font-medium text-xs mt-1">Overall Mastery</p>
          </div>
        </Card>
      </div>

      {/* Topic Mastery + Insights */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 sm:gap-8 min-w-0">
        <div className="lg:col-span-2 space-y-4 min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-bold text-text-primary flex items-center gap-2">
              <Brain className="w-5 h-5 text-accent" />
              <span>Topic Mastery</span>
            </h2>
            <Badge variant="outline" className="text-xs font-semibold">
              {concepts.length} Concept{concepts.length !== 1 ? 's' : ''}
            </Badge>
          </div>

          <Card className="divide-y divide-border overflow-hidden shadow-2xs">
            {concepts.length > 0 ? (
              concepts.map((concept, idx) => {
                const pct = Math.round(concept.mastery_percentage ?? 0);
                const label = masteryLabel(pct);
                const barClass = masteryBarClass(pct);
                return (
                  <div key={idx} className="p-4 sm:p-5 hover:bg-surface-hover/40 transition-colors">
                    <div className="flex items-center justify-between gap-3 mb-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="font-semibold text-text-primary text-sm sm:text-base truncate">
                          {concept.concept_name ?? '—'}
                        </span>
                        <span className={cn('hidden sm:inline text-[10px] font-bold uppercase tracking-wide px-2 py-0.5 rounded-full border', label.badgeClass)}>
                          {label.text}
                        </span>
                      </div>
                      <span className={cn('text-sm font-bold shrink-0', label.className)}>{pct}%</span>
                    </div>

                    <div className="w-full h-2.5 bg-surface-muted rounded-full overflow-hidden border border-border">
                      <div className={cn('h-full rounded-full transition-all duration-500', barClass)} style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                );
              })
            ) : (
              <div className="p-10 text-center text-text-secondary flex flex-col items-center">
                <div className="w-11 h-11 bg-surface-muted border border-border rounded-xl flex items-center justify-center mb-3">
                  <Brain className="w-5 h-5 text-text-muted" />
                </div>
                <h3 className="text-sm font-bold text-text-primary mb-1">No Mastery Data Yet</h3>
                <p className="text-xs text-text-muted max-w-sm">
                  Complete verified coding exercises to populate concept mastery percentages.
                </p>
              </div>
            )}
          </Card>
        </div>

        <div className="space-y-4 min-w-0">
          <h2 className="text-lg font-bold text-text-primary flex items-center gap-2">
            <ArrowUpRight className="w-5 h-5 text-success" />
            <span>Learning Insights</span>
          </h2>

          <Card className="p-5 space-y-3 shadow-2xs">
            <h3 className="font-bold text-sm text-text-primary flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-success" />
              <span>Verified Strengths (&ge;70%)</span>
            </h3>
            {strengths.length > 0 ? (
              <ul className="space-y-2">
                {strengths.map((c, i) => (
                  <li key={i} className="flex items-center justify-between text-xs sm:text-sm font-medium text-text-secondary">
                    <span className="truncate">{c.concept_name ?? '—'}</span>
                    <span className="text-success font-bold shrink-0">{Math.round(c.mastery_percentage ?? 0)}%</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-text-muted">Complete more exercises to build verified strengths.</p>
            )}
          </Card>

          <Card className="p-5 space-y-3 shadow-2xs">
            <h3 className="font-bold text-sm text-text-primary flex items-center gap-2">
              <Target className="w-4 h-4 text-warning" />
              <span>Focus Areas (&lt;70%)</span>
            </h3>
            {focusAreas.length > 0 ? (
              <ul className="space-y-2">
                {focusAreas.map((c, i) => (
                  <li key={i} className="flex items-center justify-between text-xs sm:text-sm font-medium text-text-secondary">
                    <span className="truncate">{c.concept_name ?? '—'}</span>
                    <span className="text-warning font-bold shrink-0">{Math.round(c.mastery_percentage ?? 0)}%</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-text-muted">No focus areas flagged.</p>
            )}
          </Card>
        </div>
      </div>

      {/* Achievements */}
      <section className="space-y-4 min-w-0">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-text-primary flex items-center gap-2">
            <Trophy className="w-5 h-5 text-accent" />
            <span>Achievements &amp; Milestones</span>
          </h2>
          <span className="text-xs text-text-muted font-medium">{achievements?.length ?? 0} Unlocked</span>
        </div>

        {(achievements?.length ?? 0) > 0 ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {achievements.map((achievement, idx) => {
              const isUnlocked = Boolean(achievement?.earned_at);
              const earnedDate = isUnlocked && achievement.earned_at
                ? (() => {
                    try {
                      return new Date(achievement.earned_at).toLocaleDateString();
                    } catch {
                      return null;
                    }
                  })()
                : null;

              return (
                <Card
                  key={idx}
                  className={cn(
                    'p-4 sm:p-5 flex items-start gap-3.5 transition-colors shadow-2xs',
                    isUnlocked ? 'border-accent-border' : 'opacity-65'
                  )}
                >
                  <div
                    className={cn(
                      'w-10 h-10 rounded-lg flex items-center justify-center shrink-0 border',
                      isUnlocked
                        ? 'bg-accent-subtle text-accent border-accent-border'
                        : 'bg-surface-muted text-text-muted border-border'
                    )}
                  >
                    {isUnlocked ? <Star className="w-5 h-5" /> : <Lock className="w-5 h-5" />}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-start justify-between gap-2 mb-1">
                      <h3 className="font-bold text-sm text-text-primary truncate">
                        {achievement?.name || achievement?.title || 'Achievement'}
                      </h3>
                      {isUnlocked && (
                        <Badge variant="success" className="text-[10px]">Unlocked</Badge>
                      )}
                    </div>
                    <p className="text-xs text-text-secondary leading-relaxed line-clamp-2">
                      {achievement?.description ?? ''}
                    </p>
                    {earnedDate && (
                      <span className="text-[11px] font-medium text-text-muted block mt-1.5">
                        Earned {earnedDate}
                      </span>
                    )}
                  </div>
                </Card>
              );
            })}
          </div>
        ) : (
          <Card className="p-8 text-center text-text-secondary shadow-2xs">
            <Trophy className="w-6 h-6 text-text-muted mx-auto mb-2" />
            <h3 className="text-sm font-bold text-text-primary mb-1">No Achievements Unlocked Yet</h3>
            <p className="text-xs text-text-muted max-w-sm mx-auto">
              Solve problems and complete roadmap phases to unlock milestones.
            </p>
          </Card>
        )}
      </section>

      {/* MongoDB Learning-Session Analytics */}
      <section className="space-y-4 min-w-0">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-bold text-text-primary flex items-center gap-2">
            <Database className="w-5 h-5 text-success" />
            <span>MongoDB Learning-Session Analytics</span>
          </h2>
          <Button variant="outline" size="sm" onClick={handleCreateDemoMongoSession} className="text-xs">
            Log Sample Session
          </Button>
        </div>

        {isMongoLoading ? (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Skeleton className="h-44 rounded-xl" />
            <Skeleton className="h-44 rounded-xl" />
          </div>
        ) : mongoError ? (
          <StateBanner
            tone="unavailable"
            title="MongoDB analytics unavailable"
            description={`${mongoError}. Ensure MongoDB is running to record and aggregate session documents.`}
            onRetry={loadExtraPanels}
          />
        ) : mongoSummary ? (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card className="p-5 space-y-3 shadow-2xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-text-muted">Aggregation Summary</span>
                <Badge variant="success">{mongoSummary.mongo_status}</Badge>
              </div>
              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="p-3 rounded-lg bg-surface-muted border border-border">
                  <div className="text-xl font-bold">{mongoSummary.total_sessions}</div>
                  <div className="text-[11px] text-text-muted">Sessions</div>
                </div>
                <div className="p-3 rounded-lg bg-surface-muted border border-border">
                  <div className="text-xl font-bold">{mongoSummary.total_events}</div>
                  <div className="text-[11px] text-text-muted">Events</div>
                </div>
                <div className="p-3 rounded-lg bg-surface-muted border border-border">
                  <div className="text-xl font-bold">{mongoSummary.avg_feedback_rating ?? '—'}</div>
                  <div className="text-[11px] text-text-muted">Avg Rating</div>
                </div>
              </div>
              {mongoSummary.by_concept.length > 0 && (
                <div className="space-y-1.5 pt-1">
                  {mongoSummary.by_concept.map((b) => (
                    <div key={b.concept} className="flex items-center justify-between text-xs p-2.5 rounded-lg bg-surface-muted/70 border border-border">
                      <span className="font-semibold text-text-primary">{b.concept}</span>
                      <span className="text-text-secondary">
                        {b.total_events} events · {b.hint_requests} hints · {b.passed_runs}/{b.code_runs} passed
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card className="p-5 space-y-3 shadow-2xs">
              <span className="text-xs font-bold uppercase tracking-wider text-text-muted block">
                Recent Session Documents
              </span>
              {mongoSessions.length === 0 ? (
                <p className="text-xs text-text-muted py-4">
                  No session documents recorded yet. Interact with Miss Minutes or log a session above.
                </p>
              ) : (
                <div className="space-y-2 max-h-56 overflow-y-auto custom-scrollbar">
                  {mongoSessions.map((s) => (
                    <div key={s.id} className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-surface-muted/70 border border-border text-xs">
                      <div className="min-w-0">
                        <div className="font-semibold text-text-primary truncate">{s.concept} ({s.difficulty})</div>
                        <div className="text-[11px] text-text-muted">
                          {s.event_count} events {s.embedded_feedback ? `· Rating ${s.embedded_feedback.rating}/5` : ''}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleDeleteMongoSession(s.id)}
                        aria-label={`Delete analytics session for ${s.concept}`}
                        className="p-1.5 rounded-md text-text-muted hover:text-error hover:bg-error-subtle transition-colors cursor-pointer focus-ring"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        ) : null}
      </section>

      {/* Study Notes Import & Plan Billing */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 min-w-0">
        <Card className="p-5 space-y-4 shadow-2xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold flex items-center gap-2 text-text-primary">
                <Upload className="w-4 h-4 text-accent" />
                <span>Study Notes &amp; Imports</span>
              </h2>
              <p className="text-[11px] text-text-muted mt-0.5">Supports .md, .txt, and .json (max 512 KB)</p>
            </div>
            <label className="inline-flex items-center justify-center h-9 px-3 rounded-lg bg-primary hover:bg-primary-hover text-text-inverse text-xs font-semibold cursor-pointer transition-colors focus-within:ring-2 focus-within:ring-ring">
              <span>Upload Note</span>
              <input type="file" accept=".md,.txt,.json" onChange={handleFileUpload} className="sr-only" />
            </label>
          </div>

          {uploadStatus && <StateBanner tone="success" title="Upload indexed" description={uploadStatus} className="p-3" />}
          {uploadError && <StateBanner tone="error" title="Upload rejected" description={uploadError} className="p-3" />}

          <form onSubmit={handleSearchNotes} className="flex gap-2">
            <Input
              type="search"
              aria-label="Search uploaded study notes"
              value={noteQuery}
              onChange={(e) => setNoteQuery(e.target.value)}
              placeholder="Search your imported notes..."
              className="flex-1 h-9 text-xs bg-background"
            />
            <Button type="submit" variant="secondary" size="sm" className="gap-1.5">
              <Search className="w-3.5 h-3.5" />
              <span>Search</span>
            </Button>
          </form>

          {hasSearchedNotes && noteMatches.length === 0 && (
            <p className="text-xs text-text-muted">No matching chunks found in your uploaded notes.</p>
          )}

          {noteMatches.length > 0 && (
            <div className="space-y-2">
              {noteMatches.map((m) => (
                <div key={m.id} className="p-2.5 rounded-lg bg-accent-subtle/50 border border-accent-border text-xs">
                  <div className="font-mono text-[10px] text-accent mb-0.5">Score: {m.score}</div>
                  <p className="line-clamp-2 text-text-primary">{m.text}</p>
                </div>
              ))}
            </div>
          )}

          {studyImports.length === 0 ? (
            <div className="p-4 rounded-lg bg-surface-muted/50 border border-border text-xs text-text-muted flex items-center gap-2">
              <FileText className="w-4 h-4 shrink-0" />
              <span>No study notes uploaded yet. Upload notes to scope RAG retrieval cleanly to your account.</span>
            </div>
          ) : (
            <div className="space-y-1.5 max-h-40 overflow-y-auto custom-scrollbar">
              {studyImports.map((imp) => (
                <div key={imp.id} className="flex items-center justify-between p-2.5 rounded-lg bg-surface-muted/60 border border-border text-xs">
                  <span className="truncate font-medium text-text-primary">
                    {imp.parsed_title} <span className="text-text-muted">({imp.original_filename})</span>
                  </span>
                  <button
                    type="button"
                    aria-label={`Delete uploaded file ${imp.original_filename}`}
                    onClick={async () => {
                      await platformApi.deleteStudyImport(imp.id);
                      setStudyImports(await platformApi.listStudyImports());
                    }}
                    className="p-1.5 rounded-md text-text-muted hover:text-error hover:bg-error-subtle cursor-pointer focus-ring"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5 space-y-4 shadow-2xs flex flex-col justify-between">
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-bold flex items-center gap-2 text-text-primary">
                <CreditCard className="w-4 h-4 text-accent" />
                <span>Plan &amp; Sandbox Billing</span>
              </h2>
              <Badge variant="outline" className="border-accent-border bg-accent-subtle text-accent">
                {subscription ? `${subscription.plan} · ${subscription.billing_mode}` : 'FREE'}
              </Badge>
            </div>
            <p className="text-xs text-text-secondary leading-relaxed">
              Upgrade via sandbox checkout to test server-side plan entitlements. No live charges occur in mock or sandbox mode.
            </p>
          </div>

          <div className="space-y-3">
            <Button onClick={handleSandboxCheckout} variant="outline" size="sm">
              Launch PRO Sandbox Checkout
            </Button>
            {checkoutResult && (
              <StateBanner
                tone={checkoutResult.tone}
                title={checkoutResult.tone === 'info' ? 'Sandbox Checkout Session' : 'Checkout Unavailable'}
                description={checkoutResult.text}
                className="p-3 font-mono text-xs"
              />
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
