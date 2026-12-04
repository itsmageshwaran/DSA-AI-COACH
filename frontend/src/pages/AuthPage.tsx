import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Code2 } from 'lucide-react';
import { useAuth } from '../features/auth/AuthContext';
import { ThemeToggle } from '../components/ui/ThemeToggle';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { StateBanner } from '../components/ui/StateBanner';
import { platformApi } from '../services/platform';

export function AuthPage() {
  const [isLogin, setIsLogin] = useState(true);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [oauthInfo, setOauthInfo] = useState<string>('');
  const [githubConfigured, setGithubConfigured] = useState<boolean>(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const { login, register } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    platformApi.getOAuthProviders().then((providers) => {
      if (Array.isArray(providers)) {
        const gh = providers.find((p: { provider: string }) => p.provider === 'github');
        setGithubConfigured(Boolean(gh?.configured));
      }
    }).catch(() => {});
  }, []);

  const handleGithubLogin = async () => {
    setError('');
    setOauthInfo('');
    try {
      const res = await platformApi.getGithubAuthorizeUrl();
      if (res.authorization_url) {
        window.location.href = res.authorization_url;
      }
    } catch (err: any) {
      setOauthInfo(err.message || 'GitHub OAuth requires DSA_GITHUB_CLIENT_ID and DSA_GITHUB_CLIENT_SECRET.');
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setIsSubmitting(true);

    try {
      if (isLogin) {
        await login(email, password);
      } else {
        if (password.length < 8) {
          throw new Error('Password must be at least 8 characters long.');
        }
        if (!/[A-Z]/.test(password)) {
          throw new Error('Password must contain at least one uppercase letter (e.g. A-Z).');
        }
        if (!/[a-z]/.test(password)) {
          throw new Error('Password must contain at least one lowercase letter (e.g. a-z).');
        }
        if (!/[0-9]/.test(password)) {
          throw new Error('Password must contain at least one number (e.g. 0-9).');
        }
        await register(email, password);
      }
      navigate('/');
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-background flex flex-col items-center justify-center p-4 sm:p-6 relative font-sans text-text-primary">
      <div className="w-full max-w-md flex items-center justify-between mb-6">
        <a
          href="/catalog"
          className="text-xs font-semibold text-text-secondary hover:text-accent border border-border rounded-lg px-3 py-2 bg-surface transition-colors focus-ring"
        >
          Public SSR Catalogue
        </a>
        <ThemeToggle size="sm" />
      </div>

      <main className="bg-surface border border-border rounded-2xl shadow-soft w-full max-w-md p-6 sm:p-8 transition-colors">
        <div className="flex flex-col items-center mb-7">
          <div className="w-11 h-11 bg-accent-subtle rounded-xl flex items-center justify-center mb-4 text-accent border border-accent-border">
            <Code2 className="w-6 h-6" />
          </div>
          <h1 className="text-2xl font-bold text-text-primary tracking-tight">
            {isLogin ? 'Welcome back' : 'Create an account'}
          </h1>
          <p className="text-text-secondary mt-1.5 text-sm text-center">
            {isLogin
              ? 'Sign in to continue your DSA training workspace.'
              : 'Create an account to build your personalized roadmap.'}
          </p>
        </div>

        {error && (
          <StateBanner
            tone="error"
            title={isLogin ? 'Sign-in failed' : 'Registration failed'}
            description={error}
            className="mb-4 p-3"
          />
        )}

        {oauthInfo && (
          <StateBanner
            tone="unavailable"
            title="GitHub OAuth not configured"
            description={oauthInfo}
            className="mb-4 p-3"
          />
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="email" className="block text-xs font-semibold uppercase tracking-wider text-text-secondary mb-1.5">
              Email
            </label>
            <Input
              id="email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="student@example.com"
              className="bg-background"
            />
          </div>
          <div>
            <label htmlFor="password" className="block text-xs font-semibold uppercase tracking-wider text-text-secondary mb-1.5">
              Password
            </label>
            <Input
              id="password"
              type="password"
              required
              autoComplete={isLogin ? 'current-password' : 'new-password'}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="bg-background"
            />
            {!isLogin && (
              <p className="text-[11px] text-text-muted mt-1.5 leading-normal">
                Minimum 8 characters with uppercase, lowercase, and a number.
              </p>
            )}
          </div>

          <Button
            type="submit"
            disabled={isSubmitting}
            isLoading={isSubmitting}
            className="w-full mt-2"
          >
            {isSubmitting ? 'Please wait...' : (isLogin ? 'Sign In' : 'Create Account')}
          </Button>
        </form>

        <div className="my-5 flex items-center gap-3">
          <div className="h-px bg-border flex-1" />
          <span className="text-[11px] uppercase tracking-wider text-text-muted font-semibold">Or</span>
          <div className="h-px bg-border flex-1" />
        </div>

        <Button
          type="button"
          variant="secondary"
          onClick={handleGithubLogin}
          className="w-full gap-2"
        >
          <svg className="w-4 h-4 fill-current shrink-0" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.57.1.78-.25.78-.55v-1.95c-3.2.7-3.88-1.54-3.88-1.54-.52-1.33-1.28-1.68-1.28-1.68-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.71 1.26 3.37.96.1-.75.4-1.26.73-1.55-2.55-.29-5.23-1.28-5.23-5.68 0-1.25.45-2.28 1.19-3.08-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.8 1.19 1.83 1.19 3.08 0 4.41-2.69 5.39-5.25 5.67.41.36.78 1.06.78 2.14v3.17c0 .31.21.66.79.55A11.5 11.5 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5Z" />
          </svg>
          <span>Continue with GitHub</span>
          {!githubConfigured && (
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-surface border border-border text-text-muted">
              Setup Needed
            </span>
          )}
        </Button>

        <div className="mt-6 text-center text-sm text-text-secondary">
          {isLogin ? "Don't have an account? " : 'Already have an account? '}
          <button
            type="button"
            onClick={() => {
              setError('');
              setOauthInfo('');
              setIsLogin(!isLogin);
            }}
            className="text-accent hover:underline font-semibold focus-ring rounded px-1 cursor-pointer"
          >
            {isLogin ? 'Sign up' : 'Sign in'}
          </button>
        </div>
      </main>
    </div>
  );
}

export function OAuthCallbackPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const code = searchParams.get('code');
    const state = searchParams.get('state');
    if (!code || !state) {
      setError('Missing OAuth authorization code or state.');
      return;
    }

    platformApi.exchangeGithubCode(code, state)
      .then((tokens) => {
        localStorage.setItem('access_token', tokens.access_token);
        if (tokens.refresh_token) {
          localStorage.setItem('refresh_token', tokens.refresh_token);
        }
        window.location.href = '/';
      })
      .catch((err: any) => {
        setError(err.message || 'OAuth authentication failed.');
      });
  }, [searchParams, navigate]);

  return (
    <div className="min-h-screen bg-background flex items-center justify-center p-6 text-text-primary">
      <div className="bg-surface border border-border rounded-2xl p-8 max-w-md w-full text-center space-y-4 shadow-soft">
        <h1 className="text-lg font-bold">Completing GitHub Sign-In</h1>
        {error ? (
          <div className="space-y-4">
            <StateBanner tone="error" title="OAuth exchange failed" description={error} className="text-left" />
            <Button onClick={() => navigate('/login')} className="w-full">
              Back to Sign In
            </Button>
          </div>
        ) : (
          <p className="text-sm text-text-secondary">Verifying PKCE state and account identity...</p>
        )}
      </div>
    </div>
  );
}
