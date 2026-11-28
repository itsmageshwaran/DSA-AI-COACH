import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Search, Play, Code2, CheckCircle2, Circle, Filter, RotateCcw } from 'lucide-react';
import { learningApi } from '../services/learning';
import type { Exercise } from '../services/learning';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Badge } from '../components/ui/Badge';
import { DifficultyBadge, TierBadge } from '../components/ui/DifficultyBadge';
import { Skeleton } from '../components/ui/Skeleton';
import { EmptyState } from '../components/ui/EmptyState';
import { StateBanner } from '../components/ui/StateBanner';
import { cn } from '../lib/utils';

type StatusTab = 'all' | 'todo' | 'completed';
type DifficultyFilter = 'all' | 'easy' | 'medium' | 'hard';

export function ProblemLibraryPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [activeTab, setActiveTab] = useState<StatusTab>('all');
  const [difficultyFilter, setDifficultyFilter] = useState<DifficultyFilter>('all');
  const [conceptFilter, setConceptFilter] = useState<string>('all');
  const [searchQuery, setSearchQuery] = useState(() => searchParams.get('q') || '');
  const [exercises, setExercises] = useState<Exercise[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const qParam = searchParams.get('q') || '';
    setSearchQuery(qParam);
  }, [searchParams]);

  const loadExercises = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await learningApi.getExercises();
      setExercises(data);
    } catch (err: any) {
      setError(err?.message || 'Failed to load exercises from backend.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadExercises();
  }, [loadExercises]);

  const concepts = useMemo(() => {
    const unique = new Set<string>();
    exercises.forEach((ex) => {
      const label = ex.required_concept || ex.concept_name;
      if (label) unique.add(label);
    });
    return Array.from(unique).sort((a, b) => a.localeCompare(b));
  }, [exercises]);

  const filteredExercises = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return exercises.filter((ex) => {
      const conceptLabel = ex.required_concept || ex.concept_name || '';
      const matchesSearch =
        !q ||
        ex.title.toLowerCase().includes(q) ||
        conceptLabel.toLowerCase().includes(q) ||
        (ex.company_tags && ex.company_tags.toLowerCase().includes(q));

      if (!matchesSearch) return false;
      if (activeTab === 'completed' && !ex.is_completed) return false;
      if (activeTab === 'todo' && ex.is_completed) return false;

      if (difficultyFilter !== 'all') {
        const d = (ex.difficulty || 'easy').toLowerCase();
        if (difficultyFilter === 'hard') {
          if (!d.includes('hard') && !d.includes('advanced')) return false;
        } else if (!d.includes(difficultyFilter)) {
          return false;
        }
      }

      if (conceptFilter !== 'all' && conceptLabel !== conceptFilter) {
        return false;
      }

      return true;
    });
  }, [exercises, searchQuery, activeTab, difficultyFilter, conceptFilter]);

  const hasActiveFilters =
    activeTab !== 'all' || difficultyFilter !== 'all' || conceptFilter !== 'all' || searchQuery.trim().length > 0;

  const clearFilters = () => {
    setActiveTab('all');
    setDifficultyFilter('all');
    setConceptFilter('all');
    setSearchQuery('');
    if (searchParams.has('q')) {
      setSearchParams({});
    }
  };

  return (
    <div className="w-full max-w-7xl mx-auto p-4 sm:p-6 lg:p-8 flex flex-col min-w-0 pb-24 animate-fade-in font-sans text-text-primary">
      <header className="mb-6 shrink-0 flex flex-col sm:flex-row sm:items-end justify-between gap-3 border-b border-border pb-5">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-text-primary tracking-tight">Problem Library</h1>
          <p className="text-text-secondary mt-1.5 text-sm max-w-2xl">
            Practice core data structures and algorithms with server-verified test execution and Miss Minutes guidance.
          </p>
        </div>
        {!isLoading && !error && (
          <div className="text-xs font-medium text-text-muted shrink-0">
            Showing <span className="font-bold text-text-primary">{filteredExercises.length}</span> of{' '}
            <span className="font-bold text-text-primary">{exercises.length}</span> problems
          </div>
        )}
      </header>

      {/* Search + Filters */}
      <div className="flex flex-col lg:flex-row gap-3 mb-5 shrink-0">
        <div className="relative flex-1 min-w-0">
          <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-text-muted pointer-events-none" />
          <Input
            type="search"
            aria-label="Filter problems by title, concept, or company tag"
            placeholder="Search by problem, concept, or company..."
            className="pl-9 bg-surface text-sm"
            value={searchQuery}
            onChange={(e) => {
              const val = e.target.value;
              setSearchQuery(val);
              if (!val && searchParams.has('q')) {
                setSearchParams({});
              }
            }}
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1 bg-surface border border-border rounded-lg p-1" role="group" aria-label="Difficulty filter">
            {(['all', 'easy', 'medium', 'hard'] as DifficultyFilter[]).map((diff) => (
              <button
                key={diff}
                type="button"
                onClick={() => setDifficultyFilter(diff)}
                aria-pressed={difficultyFilter === diff}
                className={cn(
                  'px-2.5 py-1.5 rounded-md text-xs font-semibold capitalize transition-colors cursor-pointer focus-ring min-h-[32px]',
                  difficultyFilter === diff
                    ? 'bg-accent-subtle text-accent border border-accent-border'
                    : 'text-text-secondary hover:text-text-primary hover:bg-surface-hover border border-transparent'
                )}
              >
                {diff}
              </button>
            ))}
          </div>

          <div className="relative flex items-center">
            <Filter className="w-3.5 h-3.5 text-text-muted absolute left-2.5 pointer-events-none" />
            <select
              aria-label="Filter by concept"
              value={conceptFilter}
              onChange={(e) => setConceptFilter(e.target.value)}
              className="h-10 pl-8 pr-3 rounded-lg border border-border bg-surface text-xs font-medium text-text-primary focus-ring cursor-pointer"
            >
              <option value="all">All Concepts</option>
              {concepts.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>

          {hasActiveFilters && (
            <Button variant="ghost" size="sm" onClick={clearFilters} className="gap-1.5 text-xs">
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Reset</span>
            </Button>
          )}
        </div>
      </div>

      {/* Status Tabs */}
      <div className="flex border-b border-border mb-5 shrink-0 overflow-x-auto no-scrollbar" role="tablist" aria-label="Completion status filter">
        {[
          { id: 'all' as StatusTab, label: 'All Problems', count: exercises.length },
          { id: 'todo' as StatusTab, label: 'To Do', count: exercises.filter((e) => !e.is_completed).length },
          { id: 'completed' as StatusTab, label: 'Completed', count: exercises.filter((e) => e.is_completed).length },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={cn(
              'px-4 sm:px-5 py-3 text-xs sm:text-sm font-semibold border-b-2 transition-colors whitespace-nowrap flex items-center gap-2 cursor-pointer focus-ring',
              activeTab === tab.id
                ? 'border-accent text-accent'
                : 'border-transparent text-text-secondary hover:text-text-primary hover:border-border-hover'
            )}
          >
            <span>{tab.label}</span>
            <span
              className={cn(
                'text-[11px] px-2 py-0.5 rounded-full font-bold',
                activeTab === tab.id ? 'bg-accent-subtle text-accent' : 'bg-surface-muted text-text-muted'
              )}
            >
              {tab.count}
            </span>
          </button>
        ))}
      </div>

      {/* List */}
      <div className="min-w-0">
        {isLoading ? (
          <div className="space-y-2.5">
            {[1, 2, 3, 4, 5].map((i) => (
              <Skeleton key={i} className="h-20 w-full rounded-xl" />
            ))}
          </div>
        ) : error ? (
          <StateBanner
            tone="error"
            title="Problems unavailable"
            description={error}
            onRetry={loadExercises}
          />
        ) : filteredExercises.length === 0 ? (
          <Card>
            <EmptyState
              icon={Code2}
              title="No matching problems"
              description={
                hasActiveFilters
                  ? 'Try adjusting your search query, difficulty, or concept filter.'
                  : 'No coding problems are currently available.'
              }
              action={
                hasActiveFilters ? (
                  <Button variant="outline" size="sm" onClick={clearFilters}>
                    Clear All Filters
                  </Button>
                ) : undefined
              }
            />
          </Card>
        ) : (
          <Card className="divide-y divide-border overflow-hidden shadow-2xs">
            {filteredExercises.map((exercise) => {
              const conceptText = exercise.required_concept || exercise.concept_name;
              const isVerified =
                exercise.verification_type === 'INTERNAL_EXECUTION' ||
                exercise.verification_type === 'AUTHORIZED_EXTERNAL_VERIFICATION';

              return (
                <div
                  key={exercise.id}
                  className="p-4 sm:px-5 sm:py-4 hover:bg-surface-hover/60 transition-colors flex flex-col sm:flex-row sm:items-center justify-between gap-3.5 min-w-0"
                >
                  <div className="flex items-start gap-3.5 min-w-0 flex-1">
                    <div
                      className={cn(
                        'w-7 h-7 rounded-lg flex items-center justify-center shrink-0 mt-0.5 border',
                        exercise.is_completed
                          ? 'bg-success-subtle text-success border-success/25'
                          : 'bg-surface-muted text-text-muted border-border'
                      )}
                      aria-hidden="true"
                    >
                      {exercise.is_completed ? (
                        <CheckCircle2 className="w-4 h-4" />
                      ) : (
                        <Circle className="w-3.5 h-3.5" />
                      )}
                    </div>

                    <div className="space-y-1 min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Link
                          to={`/workspace/${exercise.id}`}
                          className="font-semibold text-sm sm:text-base text-text-primary hover:text-accent transition-colors truncate focus-ring rounded"
                        >
                          {exercise.title}
                        </Link>
                        <DifficultyBadge difficulty={exercise.difficulty} />
                        <TierBadge tier={exercise.difficulty_tier} />
                        {exercise.is_completed && (
                          <Badge
                            variant="outline"
                            className={cn(
                              'text-[10px] font-semibold',
                              isVerified
                                ? 'bg-success-subtle text-success border-success/25'
                                : 'bg-surface-muted text-text-secondary border-border'
                            )}
                          >
                            {isVerified ? 'Verified' : 'Completed'}
                          </Badge>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-2 text-xs text-text-muted">
                        {conceptText && (
                          <span className="text-text-secondary font-medium truncate max-w-[220px]">
                            {conceptText}
                          </span>
                        )}
                        {conceptText && exercise.company_tags && <span aria-hidden="true">·</span>}
                        {exercise.company_tags && (
                          <span className="truncate max-w-[220px]">{exercise.company_tags}</span>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center justify-between sm:justify-end gap-3 shrink-0 pt-2 sm:pt-0 border-t border-border/50 sm:border-0">
                    <span className="text-xs font-medium text-text-muted sm:hidden">
                      {exercise.is_completed ? 'Completed' : 'To Do'}
                    </span>
                    <Button
                      size="sm"
                      variant={exercise.is_completed ? 'outline' : 'primary'}
                      onClick={() => navigate(`/workspace/${exercise.id}`)}
                      className="gap-1.5"
                    >
                      <Play className="w-3.5 h-3.5 fill-current" />
                      <span>{exercise.is_completed ? 'Review' : 'Solve'}</span>
                    </Button>
                  </div>
                </div>
              );
            })}
          </Card>
        )}
      </div>
    </div>
  );
}
