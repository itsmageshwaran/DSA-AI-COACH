import { useState, useEffect, useCallback } from 'react';
import { KeyRound, ShieldCheck, Trash2, CheckCircle2, AlertTriangle, Loader2, Sparkles } from 'lucide-react';
import { platformApi } from '../services/platform';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { StateBanner } from '../components/ui/StateBanner';

type ProviderId = 'nim' | 'openai';

interface SavedCredential {
  id: string;
  provider: ProviderId;
  masked_key: string;
  model: string;
  is_active: boolean;
  updated_at: string;
}

interface ProviderCatalogItem {
  provider: ProviderId;
  label: string;
  models: string[];
  default_model: string;
}

export function SettingsPage() {
  const [credentials, setCredentials] = useState<SavedCredential[]>([]);
  const [providers, setProviders] = useState<ProviderCatalogItem[]>([]);
  const [selectedProvider, setSelectedProvider] = useState<ProviderId>('nim');
  const [selectedModel, setSelectedModel] = useState<string>('nvidia/nemotron-3.5-lightning-30b-a3b');
  const [apiKeyInput, setApiKeyInput] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isTesting, setIsTesting] = useState(false);
  const [deletingProvider, setDeletingProvider] = useState<ProviderId | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionFeedback, setActionFeedback] = useState<{ tone: 'success' | 'error'; text: string } | null>(null);

  const loadSettings = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const data = await platformApi.getByokSettings();
      setCredentials(data.credentials);
      setProviders(data.providers);
      const initialProvider = data.active_provider || 'nim';
      setSelectedProvider(initialProvider);
      const catalogEntry = data.providers.find((p) => p.provider === initialProvider);
      const savedForProvider = data.credentials.find((c) => c.provider === initialProvider);
      setSelectedModel(savedForProvider?.model || data.active_model || catalogEntry?.default_model || '');
    } catch (err: unknown) {
      setLoadError(err instanceof Error ? err.message : 'Unable to load AI provider settings.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSettings();
  }, [loadSettings]);

  const activeCatalog = providers.find((p) => p.provider === selectedProvider);
  const savedForSelected = credentials.find((c) => c.provider === selectedProvider);

  const handleProviderChange = (nextProvider: ProviderId) => {
    setSelectedProvider(nextProvider);
    setApiKeyInput('');
    setActionFeedback(null);
    const saved = credentials.find((c) => c.provider === nextProvider);
    const catalog = providers.find((p) => p.provider === nextProvider);
    setSelectedModel(saved?.model || catalog?.default_model || '');
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = apiKeyInput.trim();
    if (!trimmed) {
      setActionFeedback({ tone: 'error', text: 'Enter an API key before saving.' });
      return;
    }
    setIsSaving(true);
    setActionFeedback(null);
    try {
      const saved = await platformApi.upsertByokCredential({
        provider: selectedProvider,
        api_key: trimmed,
        model: selectedModel,
        activate: true,
      });
      setApiKeyInput('');
      setActionFeedback({
        tone: 'success',
        text: `Saved ${selectedProvider.toUpperCase()} key (${saved.masked_key}) with model ${saved.model}.`,
      });
      await loadSettings();
    } catch (err: unknown) {
      setActionFeedback({
        tone: 'error',
        text: err instanceof Error ? err.message : 'Failed to save API key.',
      });
    } finally {
      setIsSaving(false);
    }
  };

  const handleTestConnection = async () => {
    setIsTesting(true);
    setActionFeedback(null);
    try {
      const result = await platformApi.testByokCredential({
        provider: selectedProvider,
        model: selectedModel,
        api_key: apiKeyInput.trim() || undefined,
      });
      setActionFeedback({
        tone: result.ok ? 'success' : 'error',
        text: `${result.message}${result.latency_ms ? ` (${result.latency_ms} ms)` : ''}`,
      });
    } catch (err: unknown) {
      setActionFeedback({
        tone: 'error',
        text: err instanceof Error ? err.message : 'Connection test failed.',
      });
    } finally {
      setIsTesting(false);
    }
  };

  const handleDelete = async (provider: ProviderId) => {
    setDeletingProvider(provider);
    setActionFeedback(null);
    try {
      await platformApi.deleteByokCredential(provider);
      setActionFeedback({ tone: 'success', text: `Removed ${provider.toUpperCase()} API key.` });
      await loadSettings();
    } catch (err: unknown) {
      setActionFeedback({
        tone: 'error',
        text: err instanceof Error ? err.message : 'Failed to remove API key.',
      });
    } finally {
      setDeletingProvider(null);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-text-primary flex items-center gap-2.5">
            <KeyRound className="w-6 h-6 text-accent" aria-hidden="true" />
            AI Provider Settings (BYOK)
          </h1>
          <p className="text-sm text-text-secondary mt-1">
            Connect your own NVIDIA NIM or OpenAI key for Miss Minutes live coaching. Keys are encrypted at rest and never stored in your browser.
          </p>
        </div>
        <Badge variant="outline" className="self-start sm:self-auto flex items-center gap-1.5">
          <ShieldCheck className="w-3.5 h-3.5 text-emerald-500" aria-hidden="true" />
          Encrypted per account
        </Badge>
      </div>

      {loadError && (
        <StateBanner
          tone="error"
          title="Could not load AI settings"
          description={loadError}
          retryLabel="Retry"
          onRetry={() => void loadSettings()}
        />
      )}

      {actionFeedback && (
        <div
          role="status"
          className={`rounded-xl border px-4 py-3 text-sm flex items-start gap-2.5 ${
            actionFeedback.tone === 'success'
              ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-700 dark:text-emerald-300'
              : 'bg-rose-500/10 border-rose-500/30 text-rose-700 dark:text-rose-300'
          }`}
        >
          {actionFeedback.tone === 'success' ? (
            <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          ) : (
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          )}
          <span>{actionFeedback.text}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <form
          onSubmit={handleSave}
          className="lg:col-span-2 bg-surface border border-border rounded-2xl p-5 sm:p-6 space-y-5 shadow-sm"
        >
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-text-secondary mb-2">
              Provider
            </label>
            <div className="grid grid-cols-2 gap-3">
              {(['nim', 'openai'] as const).map((pid) => {
                const label = providers.find((p) => p.provider === pid)?.label || (pid === 'nim' ? 'NVIDIA NIM' : 'OpenAI');
                const isSelected = selectedProvider === pid;
                return (
                  <button
                    key={pid}
                    type="button"
                    onClick={() => handleProviderChange(pid)}
                    className={`px-4 py-3 rounded-xl border text-left transition-colors ${
                      isSelected
                        ? 'border-accent bg-accent-subtle text-accent font-semibold'
                        : 'border-border bg-surface-alt text-text-secondary hover:text-text-primary'
                    }`}
                  >
                    <div className="text-sm">{label}</div>
                    <div className="text-xs opacity-75 mt-0.5">
                      {credentials.some((c) => c.provider === pid) ? 'Key saved' : 'Not configured'}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <label htmlFor="byok-model" className="block text-xs font-semibold uppercase tracking-wider text-text-secondary mb-2">
              Model
            </label>
            <select
              id="byok-model"
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value)}
              className="w-full rounded-xl border border-border bg-surface-alt px-3.5 py-2.5 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            >
              {(activeCatalog?.models || [selectedModel]).filter(Boolean).map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="byok-api-key" className="block text-xs font-semibold uppercase tracking-wider text-text-secondary mb-2">
              {savedForSelected ? `Replace ${selectedProvider.toUpperCase()} API Key (${savedForSelected.masked_key})` : 'API Key'}
            </label>
            <input
              id="byok-api-key"
              type="password"
              autoComplete="off"
              spellCheck={false}
              value={apiKeyInput}
              onChange={(e) => setApiKeyInput(e.target.value)}
              placeholder={selectedProvider === 'nim' ? 'nvapi-...' : 'sk-...'}
              className="w-full rounded-xl border border-border bg-surface-alt px-3.5 py-2.5 text-sm text-text-primary placeholder:text-text-tertiary focus:outline-none focus:ring-2 focus:ring-accent"
            />
            <p className="text-xs text-text-tertiary mt-1.5">
              Sent directly over HTTPS to encrypt at rest on the backend. Never saved in browser storage.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Button type="submit" disabled={isSaving || isLoading}>
              {isSaving && <Loader2 className="w-4 h-4 mr-2 animate-spin" aria-hidden="true" />}
              {savedForSelected ? 'Replace & Activate Key' : 'Save & Activate Key'}
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={isTesting || isLoading || (!apiKeyInput.trim() && !savedForSelected)}
              onClick={() => void handleTestConnection()}
            >
              {isTesting && <Loader2 className="w-4 h-4 mr-2 animate-spin" aria-hidden="true" />}
              Test Connection
            </Button>
          </div>
        </form>

        <div className="space-y-4">
          <div className="bg-surface border border-border rounded-2xl p-5 space-y-3 shadow-sm">
            <h2 className="text-sm font-semibold text-text-primary">Saved Keys</h2>
            {isLoading ? (
              <p className="text-xs text-text-secondary">Loading saved keys...</p>
            ) : credentials.length === 0 ? (
              <p className="text-xs text-text-secondary">
                No personal API keys saved yet. Miss Minutes live coaching requires an authorized key.
              </p>
            ) : (
              <div className="space-y-2.5">
                {credentials.map((cred) => (
                  <div
                    key={cred.id}
                    className="p-3 rounded-xl border border-border bg-surface-alt flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-semibold uppercase text-text-primary">{cred.provider}</span>
                        {cred.is_active && <Badge variant="success">Active</Badge>}
                      </div>
                      <div className="text-xs font-mono text-text-secondary truncate mt-0.5">{cred.masked_key}</div>
                      <div className="text-[11px] text-text-tertiary truncate">{cred.model}</div>
                    </div>
                    <button
                      type="button"
                      aria-label={`Delete ${cred.provider} key`}
                      disabled={deletingProvider === cred.provider}
                      onClick={() => void handleDelete(cred.provider)}
                      className="p-2 rounded-lg text-text-tertiary hover:text-rose-500 hover:bg-rose-500/10 transition-colors"
                    >
                      {deletingProvider === cred.provider ? (
                        <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                      ) : (
                        <Trash2 className="w-4 h-4" aria-hidden="true" />
                      )}
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-surface border border-border rounded-2xl p-5 space-y-2 shadow-sm">
            <div className="flex items-center gap-2 text-xs font-semibold text-text-primary">
              <Sparkles className="w-4 h-4 text-amber-500" aria-hidden="true" />
              No-Key Walkthrough Mode
            </div>
            <p className="text-xs text-text-secondary leading-relaxed">
              The deterministic Fruit Into Baskets lesson walkthrough and code execution runner remain fully usable without an API key.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
