import { useState, useRef, useEffect, useMemo, useCallback, lazy, Suspense } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  Play,
  Send,
  CheckCircle2,
  XCircle,
  Loader2,
  Code2,
  Terminal,
  BookOpen,
  Lightbulb,
  ExternalLink,
  Sparkles,
  ShieldAlert,
  Clock,
  Wrench,
  ThumbsUp,
  ThumbsDown,
  RotateCcw,
  Maximize2,
  Minimize2,
  RefreshCw,
} from 'lucide-react';
import { CodeEditor } from '../components/ui/CodeEditor';
import { executionApi, isExecutionPassed } from '../services/execution';
import type { ExecutionResult, ExecutionSubmitResponse } from '../services/execution';
import { learningApi } from '../services/learning';
import { platformApi } from '../services/platform';
import { useCompanionBridge } from '../services/useCompanionBridge';
import { useTutorWebSocket } from '../features/auth/useTutorWebSocket';
import { MissMinutesMascot } from '../components/miss-minutes/MissMinutesMascot';
import type { MissMinutesMood } from '../components/miss-minutes/MissMinutesMascot';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { DifficultyBadge, TierBadge } from '../components/ui/DifficultyBadge';
import { CoachMarkdown } from '../components/ui/CoachMarkdown';
import { formatInlineText } from '../lib/inlineMarkdown';
import { PostSubmissionModal } from '../components/ui/PostSubmissionModal';
import { StateBanner } from '../components/ui/StateBanner';
import { ThemeToggle } from '../components/ui/ThemeToggle';
import { useTheme } from '../features/theme/ThemeContext';
import { useAuth } from '../features/auth/AuthContext';
import { AnimatedCompanion } from '../features/companion';
import type { CompanionState } from '../features/companion';
import type { SocraticCoachingData } from '../features/auth/useTutorWebSocket';
import { cn } from '../lib/utils';

const FruitLearningSession = lazy(() => import('../features/companion/FruitLearningSession').then(module => ({ default: module.FruitLearningSession })));

type RightTab = 'tests' | 'coach' | 'hints';
type MobileSection = 'problem' | 'editor' | 'tests' | 'hints' | 'coach';

interface ParsedSampleCase {
  input: unknown;
  expected: unknown;
}

function parsePublicExamples(rawCases: unknown): ParsedSampleCase[] {
  if (!rawCases) return [];
  let list: unknown = rawCases;
  if (typeof rawCases === 'string') {
    try {
      list = JSON.parse(rawCases);
    } catch {
      return [];
    }
  }
  if (!Array.isArray(list)) return [];
  return list
    .filter((tc: any) => tc && !tc.is_hidden)
    .slice(0, 3)
    .map((tc: any) => ({
      input: tc.input_data ?? tc.input ?? {},
      expected: tc.expected_output ?? tc.expected ?? null,
    }));
}

function formatCodeValue(value: unknown): string {
  if (value === undefined) return 'undefined';
  if (typeof value === 'string') return value;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

export function ProblemWorkspacePage() {
  const { problemId } = useParams<{ problemId: string }>();
  const navigate = useNavigate();
  const { resolvedTheme } = useTheme();
  const { user } = useAuth();

  const draftKey = problemId && user?.id ? `dsa_draft_${user.id}_${problemId}` : null;
  const lastProblemKey = user?.id ? `dsa_last_problem_${user.id}` : null;

  const [walkthroughOpen, setWalkthroughOpen] = useState(false);
  const [walkthroughRequest, setWalkthroughRequest] = useState<{ start: number; label: string } | null>(null);
  const walkthroughTrigger = useRef<HTMLButtonElement>(null);
  const walkthroughClose = useRef<HTMLButtonElement>(null);
  const walkthroughPanel = useRef<HTMLDivElement>(null);
  const [rightTab, setRightTab] = useState<RightTab>('tests');
  const [mobileSection, setMobileSection] = useState<MobileSection>('problem');
  const [isEditorFocused, setIsEditorFocused] = useState(false);
  const [editorActive, setEditorActive] = useState(false);

  const [code, setCode] = useState('def solution():\n    pass');
  const [draftRestored, setDraftRestored] = useState(false);
  const [confirmResetCode, setConfirmResetCode] = useState(false);
  const [confirmMarkSolved, setConfirmMarkSolved] = useState(false);
  const [externalActionError, setExternalActionError] = useState<string | null>(null);

  const [isExecuting, setIsExecuting] = useState(false);
  const [executionResult, setExecutionResult] = useState<ExecutionResult | null>(null);
  const [submissionResult, setSubmissionResult] = useState<ExecutionSubmitResponse | null>(null);
  const [hintIndex, setHintIndex] = useState(0);

  const {
    messages,
    status: wsStatus,
    requestReview,
    askAction,
    isStreaming,
    restoredCount,
    coachError,
    reconnect,
  } = useTutorWebSocket(problemId || 'unknown', user?.id);

  useEffect(() => {
    if (!walkthroughOpen) return;
    const previousFocus = document.activeElement;
    walkthroughClose.current?.focus();
    const handleDialogKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.preventDefault(); setWalkthroughOpen(false); return; }
      if (event.key !== 'Tab') return;
      const panel = walkthroughPanel.current;
      const controls = Array.from(panel?.querySelectorAll<HTMLElement>('button:not([disabled]), select, textarea, [tabindex="0"]') ?? []).filter(element => element.getClientRects().length > 0);
      const first = controls[0], last = controls[controls.length - 1];
      if (!panel?.contains(document.activeElement)) { event.preventDefault(); (event.shiftKey ? last : first)?.focus(); }
      else if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
    };
    document.addEventListener('keydown', handleDialogKey);
    return () => {
      document.removeEventListener('keydown', handleDialogKey);
      if (previousFocus instanceof HTMLElement && previousFocus.isConnected) previousFocus.focus();
    };
  }, [walkthroughOpen]);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const [mongoSessionId, setMongoSessionId] = useState<string | null>(null);
  const [feedbackSent, setFeedbackSent] = useState<'up' | 'down' | null>(null);

  const [problem, setProblem] = useState<any>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const loadProblem = useCallback(async () => {
    if (!problemId || problemId === 'null' || problemId === 'undefined') {
      setLoadError('Invalid problem ID or no exercise selected.');
      setIsLoading(false);
      return;
    }
    setIsLoading(true);
    setLoadError(null);
    try {
      const data = await learningApi.getExerciseById(problemId);
      setProblem(data);

      const savedDraft = draftKey ? localStorage.getItem(draftKey) : null;
      if (savedDraft !== null && savedDraft.trim().length > 0 && savedDraft !== data.starter_code) {
        setCode(savedDraft);
        setDraftRestored(true);
      } else {
        setCode(data.starter_code || 'def solution():\n    pass');
        setDraftRestored(false);
      }

      try {
        if (lastProblemKey) {
          localStorage.setItem(
            lastProblemKey,
            JSON.stringify({ id: data.id, title: data.title, concept: data.concept_name })
          );
          window.dispatchEvent(new Event('dsa-last-problem-updated'));
        }
      } catch {
        // Ignore storage errors cleanly
      }
    } catch (err: any) {
      setLoadError(err?.message || 'Could not load problem.');
    } finally {
      setIsLoading(false);
    }
  }, [problemId, draftKey, lastProblemKey]);

  useEffect(() => {
    loadProblem();
  }, [loadProblem]);

  useEffect(() => {
    setWalkthroughOpen(false);
    setWalkthroughRequest(null);
    setHintIndex(0);
    setExecutionResult(null);
    setConfirmResetCode(false);
    setConfirmMarkSolved(false);
    setExternalActionError(null);
  }, [problemId]);

  const handleCodeChange = (nextVal: string | undefined) => {
    const val = nextVal ?? '';
    setCode(val);
    if (draftKey) {
      try {
        localStorage.setItem(draftKey, val);
      } catch {
        // Ignore quota limits
      }
    }
  };

  const handleResetToStarter = () => {
    const starter = problem?.starter_code || 'def solution():\n    pass';
    setCode(starter);
    setDraftRestored(false);
    setConfirmResetCode(false);
    if (draftKey) {
      try {
        localStorage.removeItem(draftKey);
      } catch {
        // Ignore
      }
    }
  };

  const ensureMongoSession = async (): Promise<string | null> => {
    if (mongoSessionId) return mongoSessionId;
    try {
      const created = await platformApi.createAnalyticsSession(
        problemId || null,
        problem?.concept_name || 'Algorithms',
        problem?.difficulty || 'easy'
      );
      setMongoSessionId(created.id);
      return created.id;
    } catch {
      return null;
    }
  };

  const logMongoEvent = async (
    event_type: 'hint_requested' | 'code_run' | 'submission' | 'agent_review',
    extra: { passed?: boolean; hint_tier?: number } = {}
  ) => {
    const sid = await ensureMongoSession();
    if (!sid) return;
    platformApi.appendAnalyticsEvent(sid, {
      event_type,
      concept: problem?.concept_name || 'Algorithms',
      ...extra,
    }).catch(() => {});
  };

  const handleFeedback = async (helpful: boolean) => {
    setFeedbackSent(helpful ? 'up' : 'down');
    const sid = await ensureMongoSession();
    if (!sid) return;
    platformApi.updateSessionFeedback(sid, helpful ? 5 : 2, helpful).catch(() => {});
  };

  const executionPassed = useMemo(
    () => isExecutionPassed(executionResult),
    [executionResult]
  );

  const mascotMood: MissMinutesMood = isStreaming || isExecuting
    ? 'thinking'
    : executionPassed
      ? 'celebrating'
      : executionResult && !executionPassed
        ? 'alert'
        : messages.length > 1
          ? 'speaking'
          : 'idle';

  // Extract latest validated structured coaching data for Miss Minutes companion
  const latestStructuredCoaching: SocraticCoachingData | null = useMemo(() => {
    for (let i = messages.length - 1; i >= 0; i--) {
      if (messages[i].structured) {
        return messages[i].structured!;
      }
    }
    return null;
  }, [messages]);

  const walkthroughReply = walkthroughRequest
    ? messages.slice(walkthroughRequest.start).findLast(message => message.sender === 'ai' && message.text.trim())
    : undefined;

  // Determine signature Miss Minutes companion state
  const companionState: CompanionState = useMemo(() => {
    if (wsStatus === 'error' || wsStatus === 'disconnected' || coachError) {
      return 'unavailable';
    }
    if (isStreaming || isExecuting) {
      return 'thinking';
    }
    if (executionPassed || submissionResult?.status === 'accepted') {
      return 'celebrating';
    }
    if (latestStructuredCoaching || (executionResult && !executionPassed)) {
      return 'explaining';
    }
    if (messages.length === 1 && messages[0].sender === 'ai') {
      return 'greeting';
    }
    return 'idle';
  }, [wsStatus, coachError, isStreaming, isExecuting, executionPassed, submissionResult, executionResult, latestStructuredCoaching, messages]);

  useEffect(() => {
    if (rightTab === 'coach' || mobileSection === 'coach') {
      chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, rightTab, mobileSection]);

  const companion = useCompanionBridge({
    currentProblem: problem,
    code,
    language: 'python',
  });

  const sampleExamples = useMemo(
    () => parsePublicExamples(problem?.test_cases_json),
    [problem?.test_cases_json]
  );

  const selectRightOrMobile = (tab: RightTab) => {
    setRightTab(tab);
    setMobileSection(tab);
    if (isEditorFocused) {
      setIsEditorFocused(false);
    }
  };

  const handleRun = async () => {
    if (!problem) return;
    setIsExecuting(true);
    selectRightOrMobile('tests');
    try {
      let parsedCases: any[] = [];
      if (problem.test_cases_json) {
        try {
          parsedCases = typeof problem.test_cases_json === 'string'
            ? JSON.parse(problem.test_cases_json)
            : problem.test_cases_json;
        } catch (e) {
          console.error('Failed to parse test_cases_json', e);
        }
      }

      if (!parsedCases || parsedCases.length === 0) {
        parsedCases = [
          { input_data: { nums: [2, 7, 11, 15], target: 9 }, expected_output: [0, 1] },
        ];
      } else {
        // DB stores {input, expected} — API requires {input_data, expected_output}
        parsedCases = parsedCases.map((tc: any) => ({
          input_data: tc.input_data ?? tc.input ?? {},
          expected_output: tc.expected_output ?? tc.expected ?? null,
        }));
      }

      const response = await executionApi.run({
        code,
        language: 'python',
        test_cases: parsedCases,
        entrypoint: problem.entrypoint || 'twoSum',
      });
      setExecutionResult(response.execution);
      logMongoEvent('code_run', { passed: isExecutionPassed(response.execution) });
    } catch (err: any) {
      setExecutionResult({
        success: false,
        error: err?.message || 'Execution failed due to a network or server error.',
        execution_time_ms: 0,
        memory_used_kb: 0,
        test_results: [],
      });
    } finally {
      setIsExecuting(false);
    }
  };

  const handleSubmit = async () => {
    if (!problem) return;
    setIsExecuting(true);
    selectRightOrMobile('tests');
    try {
      const response = await executionApi.submit({
        exercise_id: problemId || '',
        code,
        language: 'python',
        entrypoint: problem.entrypoint || 'twoSum',
      });
      setExecutionResult(response.execution);
      logMongoEvent('submission', { passed: response.status === 'accepted' });

      if (response.status === 'accepted') {
        setSubmissionResult(response);
      }
    } catch (err: any) {
      setExecutionResult({
        success: false,
        error: err?.message || 'Submission failed due to a network or server error.',
        execution_time_ms: 0,
        memory_used_kb: 0,
        test_results: [],
      });
    } finally {
      setIsExecuting(false);
    }
  };

  const handleAskCoach = () => {
    if (!problem || !code) return;
    selectRightOrMobile('coach');
    requestReview(code, { executionResult }, problem.difficulty, problem.concept_name);
  };

  const handleConfirmExternalSolved = async () => {
    if (!problem) return;
    setExternalActionError(null);
    try {
      await learningApi.submitExternalCompletion(problem.id, 'leetcode');
      setConfirmMarkSolved(false);
      setSubmissionResult({
        submission_id: 'external',
        exercise_id: problem.id,
        status: 'accepted',
        execution: {
          success: true,
          execution_time_ms: 0,
          memory_used_kb: 0,
          test_results: [],
        },
        progress_updated: true,
        new_achievements: [],
      });
      window.dispatchEvent(new Event('progress-updated'));
    } catch (err: any) {
      setExternalActionError(err?.message || 'Failed to record external completion.');
    }
  };

  if (isLoading) {
    return (
      <div className="h-screen flex items-center justify-center bg-background text-text-primary">
        <div className="flex flex-col items-center gap-3 text-text-secondary">
          <Loader2 className="w-8 h-8 animate-spin text-accent" />
          <p className="font-medium text-sm">Loading practice workspace...</p>
        </div>
      </div>
    );
  }

  if (loadError || !problem) {
    return (
      <div className="h-screen flex flex-col bg-background font-sans text-text-primary">
        <header className="h-14 bg-surface border-b border-border flex items-center justify-between px-4 shrink-0">
          <Button variant="ghost" size="icon" onClick={() => navigate('/problems')} aria-label="Back to problems">
            <ArrowLeft className="w-5 h-5" />
          </Button>
          <span className="font-bold text-sm text-text-primary">Problem Workspace</span>
          <ThemeToggle size="sm" />
        </header>
        <div className="flex-1 flex items-center justify-center p-6">
          <div className="max-w-md w-full bg-surface border border-border p-6 sm:p-8 rounded-2xl text-center space-y-4 shadow-soft">
            <div className="w-12 h-12 bg-warning-subtle text-warning rounded-xl flex items-center justify-center mx-auto border border-accent-border">
              <BookOpen className="w-6 h-6" />
            </div>
            <h1 className="text-xl font-bold text-text-primary tracking-tight">Problem Unavailable</h1>
            <p className="text-sm text-text-secondary leading-relaxed">
              {loadError || 'The requested problem could not be found or has not been unlocked yet.'}
            </p>
            <div className="pt-2 flex flex-col sm:flex-row gap-2.5">
              <Button variant="outline" className="flex-1" onClick={loadProblem}>
                Retry
              </Button>
              <Button variant="primary" className="flex-1" onClick={() => navigate('/problems')}>
                Browse Problems
              </Button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  const showRightPaneOnMobile =
    mobileSection === 'tests' || mobileSection === 'hints' || mobileSection === 'coach';

  return (
    <div className="h-screen flex flex-col bg-background overflow-hidden font-sans text-text-primary min-w-0">
      {/* Top Workspace Header */}
      <header className="h-14 bg-surface border-b border-border flex items-center justify-between px-2.5 sm:px-4 shrink-0 z-20 w-full min-w-0 gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <Button
            variant="ghost"
            size="icon"
            onClick={() => navigate('/problems')}
            aria-label="Back to problem library"
            className="shrink-0"
          >
            <ArrowLeft className="w-4 h-4 sm:w-5 sm:h-5" />
          </Button>

          <div className="flex items-center gap-2 min-w-0">
            <h1 className="font-bold text-text-primary text-xs sm:text-sm md:text-base truncate max-w-[140px] sm:max-w-xs md:max-w-md">
              {problem.title}
            </h1>
            <DifficultyBadge difficulty={problem.difficulty} className="hidden sm:inline-flex" />
            {problem.is_completed && (
              <Badge
                variant="outline"
                className="hidden md:inline-flex text-[11px] font-semibold shrink-0 gap-1 bg-success-subtle text-success border-success/25"
              >
                <CheckCircle2 className="w-3 h-3" />
                {problem.verification_type === 'INTERNAL_EXECUTION' ||
                problem.verification_type === 'AUTHORIZED_EXTERNAL_VERIFICATION'
                  ? 'Verified'
                  : 'Completed'}
              </Badge>
            )}
          </div>
        </div>

        {problem?.title?.toLowerCase().includes('fruit into baskets') && (
          <button ref={walkthroughTrigger} onClick={() => setWalkthroughOpen(true)} className="text-xs text-accent border border-accent-border rounded px-2 py-2 shrink-0 focus-ring" aria-haspopup="dialog" aria-label="Guided walkthrough"><span className="sm:hidden">Learn</span><span className="hidden sm:inline">Guided walkthrough</span></button>
        )}
        {/* Right Actions */}
        <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
          <div className="hidden sm:block">
            <ThemeToggle size="sm" />
          </div>

          <Button
            variant="outline"
            size="sm"
            onClick={handleAskCoach}
            className="bg-accent-subtle text-accent border-accent-border hover:bg-accent/20 gap-1.5"
            aria-label="Ask Miss Minutes for coaching review"
          >
            <MissMinutesMascot mood={mascotMood} size="sm" />
            <span className="hidden md:inline">Ask Miss Minutes</span>
          </Button>

          {problem.leetcode_url && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                companion.sendCodeToCompanion();
                companion.openOnLeetCode();
              }}
              className={cn(
                'gap-1.5 hidden sm:inline-flex',
                companion.isConnected
                  ? 'bg-accent-subtle text-accent border-accent-border'
                  : 'text-text-secondary'
              )}
              title={
                companion.isConnected
                  ? 'Companion Connected: Send code and open LeetCode'
                  : 'Open problem on LeetCode'
              }
            >
              <span
                className={cn(
                  'w-2 h-2 rounded-full shrink-0',
                  companion.isConnected ? 'bg-success' : 'bg-text-muted/40'
                )}
              />
              <span className="hidden lg:inline">LeetCode</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </Button>
          )}

          <div className="w-px h-4 bg-border mx-0.5 hidden sm:block" />

          <Button
            variant="secondary"
            size="sm"
            onClick={handleRun}
            disabled={isExecuting}
            className="gap-1.5 px-2.5 sm:px-3.5"
          >
            {isExecuting && rightTab === 'tests' ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Play className="w-3.5 h-3.5" />
            )}
            <span>Run</span>
          </Button>

          <Button
            variant="primary"
            size="sm"
            onClick={handleSubmit}
            disabled={isExecuting}
            className="gap-1.5 px-3 sm:px-4"
          >
            <Send className="w-3.5 h-3.5" />
            <span>Submit</span>
          </Button>
        </div>
      </header>

      {/* Mobile Bottom Tab Bar */}
      <nav
        aria-label="Workspace panels"
        className="lg:hidden fixed bottom-0 left-0 right-0 z-30 flex border-t border-border bg-surface min-w-0"
        style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}
      >
        {[
          { id: 'problem' as MobileSection, label: 'Problem', icon: BookOpen },
          { id: 'editor' as MobileSection, label: 'Code', icon: Code2 },
          { id: 'tests' as MobileSection, label: 'Tests', icon: Terminal, badge: executionResult ? true : false },
          { id: 'hints' as MobileSection, label: 'Hints', icon: Lightbulb },
          { id: 'coach' as MobileSection, label: 'Coach', icon: Sparkles, online: wsStatus === 'connected' },
        ].map((tab) => {
          const isActive = mobileSection === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => {
                setMobileSection(tab.id);
                if (tab.id === 'tests' || tab.id === 'hints' || tab.id === 'coach') {
                  setRightTab(tab.id);
                }
              }}
              aria-current={isActive ? 'page' : undefined}
              className={cn(
                'flex-1 flex flex-col items-center justify-center gap-0.5 min-h-[52px] text-[11px] font-semibold transition-colors cursor-pointer relative focus-ring',
                isActive
                  ? 'text-accent bg-accent-subtle/40 border-t-2 border-t-accent'
                  : 'text-text-secondary hover:text-text-primary border-t-2 border-t-transparent'
              )}
            >
              <div className="relative">
                <tab.icon className={cn('w-4 h-4', isActive ? 'text-accent' : 'text-text-muted')} />
                {tab.online && (
                  <span className="absolute -top-0.5 -right-1 w-1.5 h-1.5 rounded-full bg-success" />
                )}
                {tab.badge && (
                  <span
                    className={cn(
                      'absolute -top-0.5 -right-1 w-1.5 h-1.5 rounded-full',
                      executionPassed ? 'bg-success' : 'bg-error'
                    )}
                  />
                )}
              </div>
              <span>{tab.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Main 3-Pane Desktop Workspace */}
      <div className="flex-1 flex overflow-hidden min-w-0 w-full pb-[52px] lg:pb-0">
        {/* Left Pane: Problem Statement & Examples */}
        <section
          aria-label="Problem statement"
          className={cn(
            'w-full flex-col border-r border-border bg-surface relative z-0 min-w-0',
            isEditorFocused
              ? 'hidden'
              : 'lg:w-[30%] lg:min-w-[290px] lg:max-w-[440px]',
            mobileSection === 'problem' ? 'flex' : 'hidden lg:flex',
            isEditorFocused && 'lg:hidden'
          )}
        >
          <div className="h-11 border-b border-border hidden lg:flex items-center justify-between px-4 shrink-0 bg-surface-muted/40">
            <div className="flex items-center gap-2">
              <BookOpen className="w-4 h-4 text-accent" />
              <h2 className="text-xs font-bold uppercase tracking-wider text-text-muted">Problem Statement</h2>
            </div>
            <DifficultyBadge difficulty={problem.difficulty} />
          </div>

          <div className="flex-1 overflow-y-auto p-4 sm:p-5 custom-scrollbar min-w-0 space-y-5">
            {/* Metadata Pills */}
            <div className="flex flex-wrap items-center gap-1.5">
              <TierBadge tier={problem.difficulty_tier} />
              {(problem.required_concept || problem.concept_name) && (
                <Badge variant="outline" className="text-[11px] bg-accent-subtle text-accent border-accent-border font-medium">
                  {problem.required_concept || problem.concept_name}
                </Badge>
              )}
              {problem.company_tags && (
                <Badge variant="secondary" className="text-[11px]">
                  {problem.company_tags}
                </Badge>
              )}
            </div>

            {/* Instructions */}
            <div className="text-text-primary leading-relaxed text-sm whitespace-pre-wrap break-words">
              {formatInlineText(problem.instructions || '')}
            </div>

            {/* Parsed Sample Examples */}
            {sampleExamples.length > 0 && (
              <div className="space-y-3 pt-1">
                <h3 className="text-xs font-bold uppercase tracking-wider text-text-muted">
                  Examples
                </h3>
                <div className="space-y-2.5">
                  {sampleExamples.map((ex, idx) => (
                    <div
                      key={idx}
                      className="rounded-xl border border-border bg-surface-muted/50 p-3 space-y-2 text-xs font-mono"
                    >
                      <div className="text-[11px] font-sans font-semibold text-text-secondary">
                        Example {idx + 1}
                      </div>
                      <div className="space-y-1">
                        <div className="text-text-secondary break-all">
                          <span className="text-text-muted font-semibold">Input: </span>
                          <span className="text-text-primary">{formatCodeValue(ex.input)}</span>
                        </div>
                        <div className="text-text-secondary break-all">
                          <span className="text-text-muted font-semibold">Output: </span>
                          <span className="text-accent font-semibold">{formatCodeValue(ex.expected)}</span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Progressive Hints Notice */}
            {problem.hints && problem.hints.length > 0 && (
              <button
                type="button"
                onClick={() => selectRightOrMobile('hints')}
                className="w-full text-left p-3 rounded-xl bg-accent-subtle/60 border border-accent-border hover:bg-accent-subtle transition-colors flex items-start gap-2.5 cursor-pointer focus-ring"
              >
                <Lightbulb className="w-4 h-4 text-accent shrink-0 mt-0.5" />
                <div>
                  <p className="text-xs font-semibold text-text-primary">
                    {problem.hints.length} Socratic hints available
                  </p>
                  <p className="text-[11px] text-text-secondary mt-0.5">
                    Open the Hints tab to reveal them progressively.
                  </p>
                </div>
              </button>
            )}

            {/* LeetCode Companion Linking Card */}
            {problem.leetcode_url && (
              <div className="p-3 rounded-xl bg-surface-muted/50 border border-border space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div className="space-y-0.5 min-w-0">
                    <div className="flex items-center gap-1.5">
                      <span
                        className={cn(
                          'w-2 h-2 rounded-full shrink-0',
                          companion.isConnected ? 'bg-success' : 'bg-text-muted/40'
                        )}
                      />
                      <p className="text-xs font-semibold text-text-primary">LeetCode Companion</p>
                    </div>
                    <p className="text-[11px] text-text-muted truncate">{problem.leetcode_slug}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      companion.sendCodeToCompanion();
                      companion.openOnLeetCode();
                    }}
                    className="text-xs font-semibold text-accent hover:underline flex items-center gap-1 shrink-0 cursor-pointer focus-ring rounded"
                  >
                    <span>Open</span>
                    <ExternalLink className="w-3 h-3" />
                  </button>
                </div>

                {confirmMarkSolved ? (
                  <div className="flex items-center justify-between gap-2 pt-2 border-t border-border/60">
                    <span className="text-[11px] text-text-secondary">Confirm external completion?</span>
                    <div className="flex items-center gap-1.5">
                      <Button size="sm" variant="ghost" onClick={() => setConfirmMarkSolved(false)} className="h-7 px-2 text-xs">
                        Cancel
                      </Button>
                      <Button size="sm" variant="primary" onClick={handleConfirmExternalSolved} className="h-7 px-2.5 text-xs">
                        Confirm
                      </Button>
                    </div>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => setConfirmMarkSolved(true)}
                    className="text-xs font-semibold text-success hover:underline flex items-center gap-1 cursor-pointer focus-ring rounded"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    <span>Mark Solved Externally</span>
                  </button>
                )}

                {externalActionError && (
                  <p className="text-[11px] text-error font-medium">{externalActionError}</p>
                )}
              </div>
            )}
          </div>
        </section>

        {/* Center Pane: Code Editor (Never unmounted so drafts & cursor state stay intact) */}
        <section
          aria-label="Code editor"
          className={cn(
            'flex-1 flex-col min-w-0 bg-background relative z-0 overflow-hidden',
            mobileSection === 'editor' ? 'flex' : 'hidden lg:flex'
          )}
        >
          <div className="h-11 border-b border-border bg-surface flex items-center px-3 sm:px-4 shrink-0 justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <Code2 className="w-4 h-4 text-accent shrink-0" />
              <span className="text-xs sm:text-sm font-semibold text-text-primary font-mono truncate">
                solution.py
              </span>
              {draftRestored && (
                <span className="hidden sm:inline text-[10px] font-medium px-2 py-0.5 rounded bg-accent-subtle text-accent border border-accent-border">
                  Draft restored
                </span>
              )}
            </div>

            <div className="flex items-center gap-1.5 shrink-0">
              {confirmResetCode ? (
                <div className="flex items-center gap-1 bg-surface-muted border border-border rounded-lg px-2 py-0.5">
                  <span className="text-[11px] text-text-secondary">Reset code?</span>
                  <button
                    type="button"
                    onClick={() => setConfirmResetCode(false)}
                    className="text-[11px] font-semibold text-text-secondary hover:text-text-primary px-1.5 py-0.5 cursor-pointer focus-ring rounded"
                  >
                    No
                  </button>
                  <button
                    type="button"
                    onClick={handleResetToStarter}
                    className="text-[11px] font-semibold text-error hover:underline px-1.5 py-0.5 cursor-pointer focus-ring rounded"
                  >
                    Yes
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => setConfirmResetCode(true)}
                  className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-xs font-medium text-text-secondary hover:text-text-primary hover:bg-surface-hover transition-colors cursor-pointer focus-ring"
                  aria-label="Reset editor to starter code"
                  title="Reset editor to starter code"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  <span className="hidden sm:inline">Reset</span>
                </button>
              )}

              <Badge variant="outline" className="text-[11px] font-mono">Python 3</Badge>

              <button
                type="button"
                onClick={() => setIsEditorFocused((v) => !v)}
                aria-label={isEditorFocused ? 'Restore 3-pane layout' : 'Maximize code editor'}
                title={isEditorFocused ? 'Show side panels' : 'Focus code editor'}
                className="hidden lg:inline-flex items-center justify-center p-1.5 rounded-md text-text-secondary hover:text-text-primary hover:bg-surface-hover transition-colors cursor-pointer focus-ring"
              >
                {isEditorFocused ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
              </button>
            </div>
          </div>

          <div className="flex-1 relative min-w-0 w-full overflow-hidden min-h-[280px]" data-code-editor
              onFocusCapture={() => setEditorActive(true)}
              onBlurCapture={event => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setEditorActive(false); }}>
            <CodeEditor
              language="python"
              theme={resolvedTheme === 'dark' ? 'vs-dark' : 'vs'}
              value={code}
              onChange={handleCodeChange}
            />
          </div>
        </section>

        {/* Right Pane: Test Results / Hints / Miss Minutes Coach */}
        <section
          aria-label="Test results, hints, and coaching"
          className={cn(
            'w-full flex-col border-l border-border bg-surface relative z-0 min-w-0',
            isEditorFocused
              ? 'hidden'
              : 'lg:w-[32%] lg:min-w-[310px] lg:max-w-[460px]',
            showRightPaneOnMobile ? 'flex' : 'hidden lg:flex',
            isEditorFocused && 'lg:hidden'
          )}
        >
          {/* Desktop Tab Header */}
          <div className="hidden lg:flex border-b border-border h-11 shrink-0 bg-surface px-2" role="tablist" aria-label="Workspace output panels">
            {[
              { id: 'tests' as RightTab, label: 'Tests', icon: Terminal },
              { id: 'hints' as RightTab, label: 'Hints', icon: Lightbulb },
              { id: 'coach' as RightTab, label: 'Miss Minutes', icon: Sparkles },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={rightTab === tab.id}
                onClick={() => selectRightOrMobile(tab.id)}
                className={cn(
                  'flex items-center justify-center gap-1.5 px-3 h-full text-xs font-semibold border-b-2 transition-colors relative cursor-pointer focus-ring',
                  rightTab === tab.id
                    ? 'border-accent text-accent'
                    : 'border-transparent text-text-secondary hover:text-text-primary hover:bg-surface-hover'
                )}
              >
                <tab.icon className={cn('w-3.5 h-3.5 shrink-0', rightTab === tab.id ? 'text-accent' : 'text-text-muted')} />
                <span>{tab.label}</span>
                {tab.id === 'hints' && problem.hints && problem.hints.length > 0 && (
                  <span
                    className={cn(
                      'text-[10px] font-bold px-1.5 py-0.5 rounded-full leading-none',
                      rightTab === 'hints'
                        ? 'bg-accent text-text-inverse'
                        : 'bg-accent-subtle text-accent'
                    )}
                  >
                    {problem.hints.length}
                  </span>
                )}
                {tab.id === 'coach' && wsStatus === 'connected' && (
                  <span className="w-1.5 h-1.5 bg-success rounded-full" />
                )}
              </button>
            ))}
          </div>

          <div className="flex-1 overflow-y-auto custom-scrollbar flex flex-col min-w-0">
            {/* Hints Tab */}
            {rightTab === 'hints' && (
              <div className="flex flex-col h-full bg-surface p-4 min-w-0">
                {(!problem.hints || problem.hints.length === 0) ? (
                  <div className="h-full flex flex-col items-center justify-center text-center px-4 py-8">
                    <div className="w-11 h-11 bg-surface-muted rounded-xl border border-border flex items-center justify-center mb-3">
                      <Lightbulb className="w-5 h-5 text-text-muted" />
                    </div>
                    <h3 className="text-text-primary font-bold text-sm mb-1">No Structured Hints</h3>
                    <p className="text-text-secondary text-xs leading-relaxed max-w-xs mb-4">
                      Ask Miss Minutes in the Coach tab for AST-aware Socratic guidance.
                    </p>
                    <Button variant="outline" size="sm" onClick={() => selectRightOrMobile('coach')}>
                      Open Miss Minutes
                    </Button>
                  </div>
                ) : (
                  <div className="space-y-3.5">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-bold text-text-primary">Progressive Hints</h3>
                        <p className="text-[11px] text-text-muted mt-0.5">Reveal one hint at a time when stuck.</p>
                      </div>
                      <span className="text-xs font-bold text-text-secondary bg-surface-muted px-2.5 py-1 rounded-lg border border-border">
                        {Math.min(hintIndex, problem.hints.length)} / {problem.hints.length}
                      </span>
                    </div>

                    <div className="w-full h-1.5 bg-surface-muted rounded-full overflow-hidden border border-border">
                      <div
                        className="h-full bg-accent rounded-full transition-all duration-300"
                        style={{ width: `${(Math.min(hintIndex, problem.hints.length) / problem.hints.length) * 100}%` }}
                      />
                    </div>

                    <div className="space-y-2.5">
                      {problem.hints.slice(0, hintIndex).map((hint: string, i: number) => (
                        <div key={i} className="p-3 rounded-xl bg-accent-subtle/50 border border-accent-border flex gap-3 min-w-0">
                          <span className="w-5 h-5 rounded-full bg-accent-subtle text-accent border border-accent-border text-[10px] font-bold flex items-center justify-center shrink-0 mt-0.5">
                            {i + 1}
                          </span>
                          <p className="text-xs sm:text-[13px] leading-relaxed text-text-primary min-w-0 break-words">
                            {formatInlineText(hint)}
                          </p>
                        </div>
                      ))}
                    </div>

                    <div className="flex gap-2 pt-1">
                      {hintIndex < problem.hints.length ? (
                        <Button
                          variant="outline"
                          onClick={() => setHintIndex((h) => h + 1)}
                          className="flex-1 bg-accent-subtle text-accent border-accent-border hover:bg-accent/20 gap-1.5 text-xs"
                        >
                          <Lightbulb className="w-3.5 h-3.5" />
                          <span>Reveal Hint {hintIndex + 1}</span>
                        </Button>
                      ) : (
                        <div className="flex-1 p-2.5 rounded-lg bg-success-subtle border border-success/25 flex items-center gap-2 text-success text-xs font-semibold">
                          <CheckCircle2 className="w-4 h-4 shrink-0" />
                          <span>All hints revealed</span>
                        </div>
                      )}
                      {hintIndex > 0 && (
                        <Button variant="secondary" size="sm" onClick={() => setHintIndex(0)}>
                          Reset
                        </Button>
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Miss Minutes Coach Tab */}
            {rightTab === 'coach' && (
              <div className="flex flex-col h-full bg-surface min-w-0">
                <div className="px-3.5 py-2.5 border-b border-border bg-surface-muted/40 flex items-center justify-between gap-2 shrink-0">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <MissMinutesMascot mood={mascotMood} size="sm" showMotionToggle />
                    <div className="min-w-0">
                      <div className="text-xs font-bold text-text-primary flex items-center gap-1.5">
                        <span className="truncate">Miss Minutes Coach</span>
                        {restoredCount > 0 && (
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-accent-subtle text-accent font-semibold shrink-0">
                            Resumed ({restoredCount})
                          </span>
                        )}
                      </div>
                      <div className="text-[11px] text-text-muted flex items-center gap-1.5">
                        <span
                          className={cn(
                            'w-1.5 h-1.5 rounded-full shrink-0',
                            wsStatus === 'connected'
                              ? 'bg-success'
                              : wsStatus === 'connecting'
                                ? 'bg-warning'
                                : 'bg-error'
                          )}
                        />
                        <span>
                          {wsStatus === 'connected'
                            ? 'Connected · Tool-backed Socratic Tutor'
                            : wsStatus === 'connecting'
                              ? 'Connecting...'
                              : 'Disconnected'}
                        </span>
                        {(wsStatus === 'disconnected' || wsStatus === 'error') && (
                          <button
                            type="button"
                            onClick={reconnect}
                            className="text-accent hover:underline font-semibold inline-flex items-center gap-1 ml-1 cursor-pointer focus-ring rounded"
                          >
                            <RefreshCw className="w-2.5 h-2.5" />
                            Reconnect
                          </button>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-1 shrink-0" role="group" aria-label="Rate coaching helpfulness">
                    <button
                      type="button"
                      onClick={() => handleFeedback(true)}
                      aria-label="Coaching was helpful"
                      aria-pressed={feedbackSent === 'up'}
                      className={cn(
                        'p-1.5 rounded-md border text-xs cursor-pointer focus-ring',
                        feedbackSent === 'up'
                          ? 'border-success text-success bg-success-subtle'
                          : 'border-border text-text-muted hover:text-text-primary'
                      )}
                    >
                      <ThumbsUp className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleFeedback(false)}
                      aria-label="Coaching needs improvement"
                      aria-pressed={feedbackSent === 'down'}
                      className={cn(
                        'p-1.5 rounded-md border text-xs cursor-pointer focus-ring',
                        feedbackSent === 'down'
                          ? 'border-error text-error bg-error-subtle'
                          : 'border-border text-text-muted hover:text-text-primary'
                      )}
                    >
                      <ThumbsDown className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                {/* Messages Viewport */}
                <div className="flex-1 overflow-y-auto p-3.5 space-y-4 min-w-0">
                  {messages.length === 0 ? (
                    <div className="h-full flex flex-col items-center justify-center text-center px-4 py-8">
                      <MissMinutesMascot mood={mascotMood} size="lg" className="mb-3" />
                      <h3 className="text-text-primary font-bold text-sm mb-1">Miss Minutes AI Coach</h3>
                      <p className="text-text-secondary text-xs leading-relaxed max-w-xs">
                        Ask for tool-backed AST inspection, edge-case checks, complexity feedback, or Socratic hints below.
                      </p>
                    </div>
                  ) : (
                    messages.map((msg) => (
                      <div
                        key={msg.id}
                        className={cn(
                          'flex flex-col max-w-[95%]',
                          msg.sender === 'user' ? 'ml-auto items-end' : 'mr-auto items-start w-full'
                        )}
                      >
                        <div
                          className={cn(
                            'flex items-center gap-1.5 mb-1 px-1',
                            msg.sender === 'user' ? 'flex-row-reverse' : 'flex-row'
                          )}
                        >
                          {msg.sender === 'ai' && <MissMinutesMascot mood={mascotMood} size="sm" />}
                          <span className="text-[10px] font-bold text-text-muted uppercase tracking-wider">
                            {msg.sender === 'user' ? 'You' : 'Miss Minutes'}
                          </span>
                        </div>

                        <div
                          className={cn(
                            'px-3.5 py-2.5 rounded-xl text-[13px] leading-relaxed min-w-0',
                            msg.sender === 'user'
                              ? 'bg-accent text-text-inverse font-medium rounded-tr-xs'
                              : 'bg-surface-muted border border-border text-text-primary rounded-tl-xs w-full'
                          )}
                        >
                          {msg.sender === 'user' ? (
                            <div className="whitespace-pre-wrap">{msg.text}</div>
                          ) : msg.agentData ? (
                            <div className="space-y-2.5">
                              {msg.agentData.tool_trace && msg.agentData.tool_trace.length > 0 && (
                                <div className="flex flex-wrap gap-1.5 pb-1">
                                  {msg.agentData.tool_trace.map((t, idx) => (
                                    <span
                                      key={idx}
                                      className={cn(
                                        'inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[10px] font-mono',
                                        t.success
                                          ? 'bg-success-subtle border-success/25 text-success'
                                          : 'bg-warning-subtle border-accent-border text-warning'
                                      )}
                                    >
                                      <Wrench className="w-2.5 h-2.5" />
                                      {t.tool}
                                    </span>
                                  ))}
                                </div>
                              )}
                              <CoachMarkdown content={msg.agentData.final_output} />
                            </div>
                          ) : msg.structured ? (
                            <div className="flex flex-col gap-2.5 py-0.5">
                              <div className="bg-accent-subtle/50 border border-accent-border rounded-xl p-3">
                                <div className="text-[11px] font-bold uppercase tracking-wider text-accent mb-1">
                                  Observation
                                </div>
                                <p className="text-text-primary text-xs leading-relaxed">{msg.structured.observation}</p>
                              </div>

                              <div className="bg-surface-elevated border border-border rounded-xl p-3">
                                <div className="text-[11px] font-bold uppercase tracking-wider text-text-secondary mb-1">
                                  Key Question
                                </div>
                                <p className="text-text-primary text-xs leading-relaxed font-medium">{msg.structured.key_question}</p>
                              </div>

                              <div className="bg-success-subtle border border-success/25 rounded-xl p-3">
                                <div className="text-[11px] font-bold uppercase tracking-wider text-success mb-1">
                                  Targeted Hint
                                </div>
                                <p className="text-text-primary text-xs leading-relaxed">{msg.structured.hint}</p>
                              </div>

                              {msg.structured.sources && msg.structured.sources.length > 0 && (
                                <div className="flex flex-wrap items-center gap-1 pt-1 text-[11px] text-text-muted">
                                  <span>Sources:</span>
                                  {msg.structured.sources.map((src) => (
                                    <span key={src} className="px-1.5 py-0.5 rounded bg-surface-elevated border border-border text-[10px] font-mono">
                                      {src}
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>
                          ) : (
                            <CoachMarkdown content={msg.text} />
                          )}
                        </div>
                      </div>
                    ))
                  )}

                  {isStreaming && messages.length > 0 && messages[messages.length - 1].sender === 'user' && (
                    <div className="mr-auto items-start flex flex-col max-w-[90%]">
                      <div className="flex items-center gap-1.5 mb-1 px-1">
                        <MissMinutesMascot mood="thinking" size="sm" />
                        <span className="text-[10px] font-bold text-text-muted uppercase tracking-wider">Miss Minutes</span>
                      </div>
                      <div className="px-3.5 py-2.5 rounded-xl text-xs bg-surface-muted border border-border text-text-secondary flex items-center gap-2">
                        <Loader2 className="w-3.5 h-3.5 animate-spin text-accent" />
                        <span>Inspecting solution...</span>
                      </div>
                    </div>
                  )}
                  <div ref={chatEndRef} />
                </div>

                {/* Quick Coaching Inquiries */}
                <div className="p-3 border-t border-border bg-surface shrink-0 min-w-0">
                  <div className="text-[10px] font-bold text-text-muted uppercase tracking-wider mb-2 flex items-center gap-1">
                    <Sparkles className="w-3 h-3 text-accent" />
                    <span>Quick Inquiries</span>
                  </div>
                  <div className="grid grid-cols-2 gap-1.5">
                    <button
                      type="button"
                      onClick={() => {
                        logMongoEvent('hint_requested', { hint_tier: 1 });
                        askAction('socratic_guide', code, 'Give me a smaller hint', executionResult, undefined, problem?.difficulty, problem?.concept_name);
                      }}
                      disabled={isStreaming}
                      className="px-2.5 py-2 rounded-lg bg-surface-muted border border-border hover:border-accent-border hover:bg-accent-subtle/40 text-text-secondary hover:text-text-primary text-xs font-medium transition-colors flex items-center gap-1.5 disabled:opacity-50 cursor-pointer focus-ring"
                    >
                      <Lightbulb className="w-3.5 h-3.5 text-accent shrink-0" />
                      <span>Hint</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        logMongoEvent('agent_review');
                        askAction('agent_coach', code, 'Run tool-backed diagnostic review', executionResult, undefined, problem?.difficulty, problem?.concept_name);
                      }}
                      disabled={isStreaming}
                      className="px-2.5 py-2 rounded-lg bg-surface-muted border border-border hover:border-accent-border hover:bg-accent-subtle/40 text-text-secondary hover:text-text-primary text-xs font-medium transition-colors flex items-center gap-1.5 disabled:opacity-50 cursor-pointer focus-ring"
                    >
                      <Wrench className="w-3.5 h-3.5 text-accent shrink-0" />
                      <span>Tool Review</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => askAction('code_auditor', code, 'Audit my edge cases', executionResult, undefined, problem?.difficulty, problem?.concept_name)}
                      disabled={isStreaming}
                      className="px-2.5 py-2 rounded-lg bg-surface-muted border border-border hover:border-success/40 hover:bg-success-subtle text-text-secondary hover:text-text-primary text-xs font-medium transition-colors flex items-center gap-1.5 disabled:opacity-50 cursor-pointer focus-ring"
                    >
                      <ShieldAlert className="w-3.5 h-3.5 text-success shrink-0" />
                      <span>Edge Cases</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => askAction('complexity_analyst', code, 'Analyze time & space complexity', executionResult, undefined, problem?.difficulty, problem?.concept_name)}
                      disabled={isStreaming}
                      className="px-2.5 py-2 rounded-lg bg-surface-muted border border-border hover:border-accent-border hover:bg-accent-subtle/40 text-text-secondary hover:text-text-primary text-xs font-medium transition-colors flex items-center gap-1.5 disabled:opacity-50 cursor-pointer focus-ring"
                    >
                      <Clock className="w-3.5 h-3.5 text-accent shrink-0" />
                      <span>Complexity</span>
                    </button>
                  </div>
                </div>
              </div>
            )}

            {/* Test Results Tab */}
            {rightTab === 'tests' && (
              <div className="flex flex-col h-full bg-surface p-3.5 sm:p-4 min-w-0">
                {!executionResult && !isExecuting && (
                  <div className="h-full flex flex-col items-center justify-center text-center px-4 py-8">
                    <div className="w-11 h-11 bg-surface-muted border border-border rounded-xl flex items-center justify-center mb-3">
                      <Terminal className="w-5 h-5 text-text-muted" />
                    </div>
                    <h3 className="text-sm font-semibold text-text-primary mb-1">No Test Runs Yet</h3>
                    <p className="text-text-secondary text-xs max-w-xs mb-4 leading-relaxed">
                      Run your solution against sample test cases or submit for full verification.
                    </p>
                    <Button variant="secondary" size="sm" onClick={handleRun} className="gap-1.5">
                      <Play className="w-3.5 h-3.5" />
                      <span>Run Sample Tests</span>
                    </Button>
                  </div>
                )}

                {isExecuting && (
                  <div className="h-full flex flex-col items-center justify-center text-center py-10">
                    <Loader2 className="w-8 h-8 animate-spin text-accent mb-3" />
                    <p className="text-text-primary font-semibold text-sm">Executing code...</p>
                    <p className="text-text-secondary text-xs mt-1">Running isolated test cases</p>
                  </div>
                )}

                {executionResult && !isExecuting && (() => {
                  const totalCases = executionResult.total_count ?? executionResult.test_results?.length ?? 0;
                  const passedCases = executionResult.passed_count ?? executionResult.test_results?.filter((t) => t.passed).length ?? 0;
                  const runtimeMs = executionResult.avg_runtime_ms ?? executionResult.execution_time_ms ?? 0;
                  const topError = executionResult.error || executionResult.compilation_output;

                  return (
                    <div className="space-y-4 min-w-0">
                      <div
                        role="status"
                        className={cn(
                          'p-3.5 rounded-xl border flex items-center justify-between gap-3',
                          executionPassed
                            ? 'bg-success-subtle border-success/30 text-text-primary'
                            : 'bg-error-subtle border-error/30 text-text-primary'
                        )}
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          {executionPassed ? (
                            <CheckCircle2 className="w-5 h-5 text-success shrink-0" />
                          ) : (
                            <XCircle className="w-5 h-5 text-error shrink-0" />
                          )}
                          <div className="min-w-0">
                            <h3 className="font-bold text-sm">
                              {executionPassed ? 'All Tests Passed' : 'Tests Failed'}
                            </h3>
                            <p className="text-xs text-text-secondary">
                              {passedCases} of {totalCases} test cases passed
                            </p>
                          </div>
                        </div>
                        {runtimeMs > 0 && (
                          <span className="text-[11px] font-mono text-text-muted shrink-0">
                            {runtimeMs < 1 ? runtimeMs.toFixed(2) : Math.round(runtimeMs)} ms
                          </span>
                        )}
                      </div>

                      {topError && (
                        <StateBanner
                          tone="error"
                          title="Execution error"
                          description={topError}
                          className="p-3 font-mono text-xs"
                        />
                      )}

                      {executionResult.output && (
                        <div className="space-y-1.5">
                          <span className="text-[10px] font-bold text-text-muted uppercase tracking-wider">Console Output</span>
                          <pre className="p-3 bg-surface-muted border border-border rounded-xl text-xs font-mono text-text-primary whitespace-pre-wrap overflow-x-auto">
                            {executionResult.output}
                          </pre>
                        </div>
                      )}

                      {executionResult.test_results && executionResult.test_results.length > 0 && (
                        <div className="space-y-2">
                          <span className="text-[10px] font-bold text-text-muted uppercase tracking-wider">Test Cases</span>
                          <div className="space-y-2.5">
                            {executionResult.test_results.map((tr, idx: number) => {
                              const expectedVal = tr.expected_output !== undefined ? tr.expected_output : tr.expected;
                              const actualVal = tr.actual_output !== undefined ? tr.actual_output : tr.actual;
                              const inputVal = tr.input_data !== undefined ? tr.input_data : tr.input;
                              const caseError = tr.error_message || tr.error;

                              return (
                                <div key={idx} className="p-3 bg-surface-muted/60 border border-border rounded-xl space-y-2 text-xs">
                                  <div className="flex items-center justify-between gap-2">
                                    <span className="font-semibold text-text-primary">Case {idx + 1}</span>
                                    <Badge
                                      variant="outline"
                                      className={cn(
                                        'text-[10px] font-semibold',
                                        tr.passed
                                          ? 'bg-success-subtle text-success border-success/25'
                                          : 'bg-error-subtle text-error border-error/25'
                                      )}
                                    >
                                      {tr.passed ? 'Passed' : 'Failed'}
                                    </Badge>
                                  </div>

                                  <div className="space-y-1.5 text-[11px] font-mono">
                                    <div>
                                      <span className="text-text-muted uppercase text-[10px] block mb-0.5">Input</span>
                                      <div className="bg-surface px-2.5 py-1.5 rounded-md border border-border text-text-primary break-all">
                                        {tr.is_hidden ? 'Hidden test case' : formatCodeValue(inputVal)}
                                      </div>
                                    </div>
                                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                                      <div>
                                        <span className="text-text-muted uppercase text-[10px] block mb-0.5">Expected</span>
                                        <div className="bg-surface px-2.5 py-1.5 rounded-md border border-border text-text-primary break-all">
                                          {expectedVal === undefined ? '—' : formatCodeValue(expectedVal)}
                                        </div>
                                      </div>
                                      <div>
                                        <span className="text-text-muted uppercase text-[10px] block mb-0.5">Actual</span>
                                        <div
                                          className={cn(
                                            'bg-surface px-2.5 py-1.5 rounded-md border break-all',
                                            tr.passed ? 'border-border text-success' : 'border-error/40 text-error'
                                          )}
                                        >
                                          {actualVal === undefined ? '—' : formatCodeValue(actualVal)}
                                        </div>
                                      </div>
                                    </div>
                                    {caseError && (
                                      <div className="bg-error-subtle border border-error/25 text-error px-2.5 py-1.5 rounded-md whitespace-pre-wrap">
                                        {caseError}
                                      </div>
                                    )}
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })()}
              </div>
            )}
          </div>
        </section>
      </div>

      {submissionResult && (
        <PostSubmissionModal
          submissionResult={submissionResult}
          onClose={() => setSubmissionResult(null)}
        />
      )}

      {/* Signature Miss Minutes Interactive Learning Companion */}
      {problem && !walkthroughOpen && (
        <AnimatedCompanion
          state={companionState}
          compact={editorActive || isEditorFocused || mobileSection === 'editor'}
          latestCoaching={latestStructuredCoaching}
          problemTitle={problem.title}
          onOpenCoach={() => {
            selectRightOrMobile('coach');
          }}
        />
      )}

      {walkthroughOpen && (
        <div className="fixed inset-0 z-50 bg-background/90 p-2 sm:p-6 flex items-center justify-center">
          <div ref={walkthroughPanel} role="dialog" aria-modal="true" aria-label="Fruit Into Baskets with Miss Minutes" className="w-full max-w-3xl max-h-[94dvh] overflow-y-auto bg-background border border-border rounded-lg shadow-xl p-4 sm:p-7">
            <button ref={walkthroughClose} onClick={() => setWalkthroughOpen(false)} className="text-xs text-text-secondary border border-border rounded px-3 py-2 mb-5 focus-ring">Back to my code</button>
            <Suspense fallback={<p role="status" className="text-sm text-text-secondary">Preparing the lesson...</p>}>
            <FruitLearningSession userId={user?.id} problemId={problemId} language="python" coachStatus={wsStatus} coachError={coachError} busy={isStreaming} coachReply={walkthroughReply} coachContextLabel={walkthroughRequest?.label} onReconnect={() => { setWalkthroughRequest(null); reconnect(); }}
              onReview={() => { setWalkthroughRequest({ start: messages.length, label: 'Review of the editor code sent with this request.' }); requestReview(code, { executionResult }, problem?.difficulty, problem?.concept_name); }}
              onHint={context => { setWalkthroughRequest({ start: messages.length, label: context.intent === 'explanation_check' ? 'Your explanation and the selected fruit example.' : `Window L=${context.left}, R=${context.right} in [${context.fruits.join(', ')}].` }); askAction('socratic_guide', code, context.intent === 'explanation_check' ? 'Check my explanation of the sliding window.' : 'Help me find the next step in this window.', executionResult ?? undefined, undefined, problem?.difficulty, problem?.concept_name, context); }} />
            </Suspense>
          </div>
        </div>
      )}
    </div>
  );
}
