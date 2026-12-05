import { useState, useEffect } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  BookOpen,
  Code2,
  TrendingUp,
  Search,
  CalendarClock,
  LogOut,
  Menu,
  X,
  TerminalSquare,
  History,
  ArrowUpRight,
  KeyRound,
} from 'lucide-react';
import { cn } from '../lib/utils';
import { useAuth } from '../features/auth/AuthContext';
import { platformApi } from '../services/platform';
import { Input } from '../components/ui/Input';
import { Button } from '../components/ui/Button';
import { ThemeToggle } from '../components/ui/ThemeToggle';

const NAVIGATION = [
  { name: 'Home', to: '/', icon: LayoutDashboard },
  { name: 'Roadmap', to: '/learn', icon: BookOpen },
  { name: 'Problems', to: '/problems', icon: Code2 },
  { name: 'JS Core Lab', to: '/js-lab', icon: TerminalSquare },
  { name: 'Analytics & Notes', to: '/progress', icon: TrendingUp },
  { name: 'AI Settings', to: '/settings', icon: KeyRound },
];

export interface LastProblemSnapshot {
  id: string;
  title: string;
  concept?: string;
}

function readLastProblem(userId?: string): LastProblemSnapshot | null {
  if (!userId) return null;
  try {
    const raw = localStorage.getItem(`dsa_last_problem_${userId}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<LastProblemSnapshot>;
    if (parsed?.id && parsed?.title) {
      return { id: parsed.id, title: parsed.title, concept: parsed.concept };
    }
    return null;
  } catch {
    return null;
  }
}

export function DashboardLayout() {
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [headerQuery, setHeaderQuery] = useState('');
  const [planTier, setPlanTier] = useState<string | null>(null);
  const [dueRevisionCount, setDueRevisionCount] = useState<number>(0);
  const { user, logout } = useAuth();
  const [lastProblem, setLastProblem] = useState<LastProblemSnapshot | null>(() => readLastProblem(user?.id));
  const navigate = useNavigate();

  useEffect(() => {
    setLastProblem(readLastProblem(user?.id));
  }, [user?.id]);

  useEffect(() => {
    let active = true;
    const tz = typeof Intl !== 'undefined'
      ? (Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC')
      : 'UTC';

    platformApi.getSubscription()
      .then((sub) => {
        if (active && sub?.plan) setPlanTier(String(sub.plan).toUpperCase());
      })
      .catch(() => {});

    platformApi.getRevisionSummary(tz)
      .then((rev) => {
        if (active && typeof rev?.due_revisions_count === 'number') {
          setDueRevisionCount(rev.due_revisions_count);
        }
      })
      .catch(() => {});

    const refreshSessionSnapshot = () => setLastProblem(readLastProblem(user?.id));
    window.addEventListener('storage', refreshSessionSnapshot);
    window.addEventListener('dsa-last-problem-updated', refreshSessionSnapshot);
    return () => {
      active = false;
      window.removeEventListener('storage', refreshSessionSnapshot);
      window.removeEventListener('dsa-last-problem-updated', refreshSessionSnapshot);
    };
  }, [user?.id]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setIsMobileMenuOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  useEffect(() => {
    document.body.style.overflow = isMobileMenuOpen ? 'hidden' : '';
    return () => {
      document.body.style.overflow = '';
    };
  }, [isMobileMenuOpen]);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const handleHeaderSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = headerQuery.trim();
    setIsMobileMenuOpen(false);
    navigate(trimmed ? `/problems?q=${encodeURIComponent(trimmed)}` : '/problems');
  };

  const NavContent = () => (
    <nav aria-label="Primary navigation" className="flex-1 space-y-1 p-3">
      {NAVIGATION.map((item) => (
        <NavLink
          key={item.name}
          to={item.to}
          end={item.to === '/'}
          onClick={() => setIsMobileMenuOpen(false)}
          className={({ isActive }) => cn(
            'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors focus-ring min-h-[40px]',
            isActive
              ? 'bg-accent-subtle text-accent border border-accent-border font-semibold'
              : 'text-text-secondary border border-transparent hover:bg-surface-hover hover:text-text-primary'
          )}
        >
          <item.icon className="w-4 h-4 shrink-0" aria-hidden="true" />
          <span className="truncate">{item.name}</span>
        </NavLink>
      ))}
    </nav>
  );

  return (
    <div className="min-h-screen bg-background flex flex-col font-sans text-text-primary antialiased selection:bg-accent/25">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:px-4 focus:py-2 focus:rounded-lg focus:bg-primary focus:text-text-inverse focus:text-xs focus:font-semibold"
      >
        Skip to main content
      </a>

      {/* Top Sticky Header */}
      <header className="h-14 sm:h-16 bg-surface/95 backdrop-blur-md border-b border-border flex items-center justify-between px-3 sm:px-6 shrink-0 z-30 sticky top-0 transition-colors w-full">
        <div className="flex items-center gap-2 sm:gap-3 shrink-0">
          <button
            type="button"
            className="lg:hidden p-2 text-text-secondary hover:text-text-primary hover:bg-surface-hover rounded-lg transition-colors cursor-pointer focus-ring min-w-[40px] min-h-[40px] flex items-center justify-center"
            onClick={() => setIsMobileMenuOpen(true)}
            aria-label="Open navigation menu"
            aria-expanded={isMobileMenuOpen}
            aria-controls="app-sidebar"
          >
            <Menu className="w-5 h-5" />
          </button>

          <Link
            to="/"
            className="flex items-center gap-2.5 text-text-primary font-bold text-base sm:text-lg tracking-tight shrink-0 rounded-lg px-1 py-0.5 focus-ring"
          >
            <span className="w-8 h-8 rounded-lg bg-accent-subtle border border-accent-border text-accent flex items-center justify-center shrink-0">
              <Code2 className="w-4 h-4 sm:w-5 sm:h-5" />
            </span>
            <span className="font-bold tracking-tight text-text-primary whitespace-nowrap">
              DSA AI Coach
            </span>
          </Link>
        </div>

        {/* Center Search */}
        <form onSubmit={handleHeaderSearch} className="flex-1 max-w-xs lg:max-w-md mx-3 sm:mx-6 hidden min-[920px]:block min-w-0">
          <div className="relative w-full">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-text-muted pointer-events-none" />
            <Input
              type="search"
              aria-label="Search problems by name or concept"
              placeholder="Search problems or concepts (Enter)..."
              value={headerQuery}
              onChange={(e) => setHeaderQuery(e.target.value)}
              className="pl-9 h-9 bg-surface-muted border-border text-xs sm:text-sm w-full"
            />
          </div>
        </form>

        {/* Right Actions */}
        <div className="flex items-center gap-1.5 sm:gap-2.5 shrink-0">
          <div className="hidden sm:block">
            <ThemeToggle size="sm" />
          </div>

          <div className="h-4 w-px bg-border mx-0.5 hidden sm:block" />

          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigate('/#revisions')}
            className="relative text-text-secondary hover:text-text-primary gap-1.5 px-2.5"
            aria-label={dueRevisionCount > 0 ? `${dueRevisionCount} due revisions` : 'View revision schedule'}
            title={dueRevisionCount > 0 ? `${dueRevisionCount} spaced-repetition revisions due` : 'Spaced-repetition schedule'}
          >
            <CalendarClock className={cn('w-4 h-4', dueRevisionCount > 0 && 'text-accent')} />
            {dueRevisionCount > 0 && (
              <span className="text-[11px] font-bold px-1.5 py-0.5 rounded-full bg-accent-subtle text-accent border border-accent-border leading-none">
                {dueRevisionCount}
              </span>
            )}
          </Button>

          <div className="flex items-center gap-2 pl-1">
            <div className="hidden lg:flex flex-col items-end">
              <span className="text-xs sm:text-sm font-semibold text-text-primary leading-tight line-clamp-1">
                {user?.name || 'Learner'}
              </span>
              <span className="text-[11px] text-text-muted leading-tight">
                {planTier ? `${planTier} Plan` : user?.profile?.career_goal || 'DSA Track'}
              </span>
            </div>
            <div
              aria-hidden="true"
              className="h-8 w-8 rounded-lg bg-surface-elevated text-accent flex items-center justify-center font-bold text-xs sm:text-sm border border-accent-border shrink-0 select-none"
            >
              {(user?.name || 'L').charAt(0).toUpperCase()}
            </div>
          </div>

          <Button
            variant="ghost"
            size="icon"
            onClick={handleLogout}
            className="text-text-secondary hover:text-error hover:bg-error-subtle"
            aria-label="Log out"
            title="Sign out"
          >
            <LogOut className="w-4 h-4" />
          </Button>
        </div>
      </header>

      {/* Main Layout Container */}
      <div className="flex flex-1 overflow-hidden relative w-full">
        {isMobileMenuOpen && (
          <div
            className="fixed inset-0 bg-black/65 backdrop-blur-xs z-40 lg:hidden transition-opacity"
            onClick={() => setIsMobileMenuOpen(false)}
            aria-hidden="true"
          />
        )}

        {/* Sidebar */}
        <aside
          id="app-sidebar"
          aria-label="Workspace sidebar"
          className={cn(
            'bg-surface border-r border-border shrink-0 transition-transform duration-200 ease-out flex flex-col z-50 fixed inset-y-0 left-0 lg:static lg:translate-x-0 w-64',
            isMobileMenuOpen ? 'translate-x-0 shadow-lg' : '-translate-x-full'
          )}
        >
          <div className="h-14 sm:h-16 flex items-center justify-between px-4 border-b border-border lg:hidden bg-surface">
            <Link
              to="/"
              onClick={() => setIsMobileMenuOpen(false)}
              className="flex items-center gap-2 font-bold text-text-primary"
            >
              <span className="w-7 h-7 rounded-lg bg-accent-subtle border border-accent-border text-accent flex items-center justify-center">
                <Code2 className="w-4 h-4" />
              </span>
              <span className="text-base font-bold">DSA AI Coach</span>
            </Link>
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setIsMobileMenuOpen(false)}
              aria-label="Close navigation menu"
            >
              <X className="w-5 h-5" />
            </Button>
          </div>

          {/* Mobile Drawer Search */}
          <form onSubmit={handleHeaderSearch} className="p-3 pb-0 lg:hidden">
            <div className="relative">
              <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-text-muted pointer-events-none" />
              <Input
                type="search"
                aria-label="Search problems"
                placeholder="Search problems..."
                value={headerQuery}
                onChange={(e) => setHeaderQuery(e.target.value)}
                className="pl-9 h-9 bg-surface-muted text-xs"
              />
            </div>
          </form>

          <div className="flex-1 overflow-y-auto py-2 custom-scrollbar">
            <NavContent />
          </div>

          {/* Sidebar Footer: Real Session Continuation & Theme */}
          <div className="p-3.5 border-t border-border bg-surface-muted/40 space-y-3 shrink-0">
            {lastProblem && (
              <Link
                to={`/workspace/${lastProblem.id}`}
                onClick={() => setIsMobileMenuOpen(false)}
                className="block p-2.5 rounded-lg bg-surface border border-border hover:border-accent-border transition-colors focus-ring group"
              >
                <div className="flex items-center justify-between text-[10px] font-bold uppercase tracking-wider text-text-muted mb-1">
                  <span className="flex items-center gap-1">
                    <History className="w-3 h-3 text-accent" />
                    Recent Session
                  </span>
                  <ArrowUpRight className="w-3 h-3 text-text-muted group-hover:text-accent transition-colors" />
                </div>
                <p className="text-xs font-semibold text-text-primary truncate group-hover:text-accent transition-colors">
                  {lastProblem.title}
                </p>
              </Link>
            )}

            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-text-secondary">Appearance</span>
              <ThemeToggle size="sm" />
            </div>
          </div>
        </aside>

        <main id="main-content" tabIndex={-1} className="flex-1 overflow-y-auto bg-background focus:outline-none min-w-0 w-full">
          <div className="w-full min-w-0">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
