import { fetchWithAuth } from './api';

export interface MongoSession {
  id: string;
  user_id: string;
  exercise_id: string | null;
  concept: string;
  difficulty: string;
  status: string;
  event_count: number;
  embedded_feedback: {
    rating: number;
    helpful: boolean;
    comment?: string | null;
    updated_at: string;
  } | null;
  started_at: string;
  updated_at: string;
}

export interface AnalyticsSummary {
  mongo_status: string;
  total_sessions: number;
  total_events: number;
  avg_feedback_rating: number | null;
  rated_sessions_count: number;
  by_concept: Array<{
    concept: string;
    total_events: number;
    hint_requests: number;
    code_runs: number;
    passed_runs: number;
    avg_duration_ms: number;
  }>;
  daily_activity: Array<{ date: string; events: number }>;
}

export interface RevisionDigestResponse {
  timezone: string;
  due_revisions_count: number;
  due_revisions: Array<{
    concept_id: string;
    concept_name: string;
    interval_days: number;
    ease_factor: number;
    repetitions: number;
    next_review_date: string;
  }>;
  summaries: Array<{
    id: string;
    period_key: string;
    timezone_name: string;
    due_revisions_count: number;
    reviews_completed: number;
    summary_text: string;
    delivery_channel: string;
    delivery_status: string;
  }>;
}

export interface StudyImportItem {
  id: string;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  import_kind: string;
  status: string;
  parsed_title: string;
  chunk_count: number;
  excerpt: string | null;
  created_at: string | null;
}

export const platformApi = {
  // MongoDB Learning-Session Analytics
  createAnalyticsSession: async (exerciseId: string | null, concept: string, difficulty: string): Promise<MongoSession> => {
    const res = await fetchWithAuth('/analytics/sessions', {
      method: 'POST',
      body: JSON.stringify({ exercise_id: exerciseId, concept, difficulty }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error?.message || err.detail || `MongoDB unavailable (${res.status})`);
    }
    return res.json();
  },

  listAnalyticsSessions: async (): Promise<MongoSession[]> => {
    const res = await fetchWithAuth('/analytics/sessions');
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error?.message || err.detail || `MongoDB unavailable (${res.status})`);
    }
    return res.json();
  },

  appendAnalyticsEvent: async (
    sessionId: string,
    payload: {
      event_type: 'hint_requested' | 'code_run' | 'submission' | 'agent_review' | 'js_lab_prediction' | 'note_imported';
      concept?: string;
      duration_ms?: number;
      passed?: boolean;
      hint_tier?: number;
      metadata?: Record<string, unknown>;
    }
  ) => {
    const res = await fetchWithAuth(`/analytics/sessions/${sessionId}/events`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error('Failed to log session event');
    return res.json();
  },

  updateSessionFeedback: async (sessionId: string, rating: number, helpful: boolean, comment?: string): Promise<MongoSession> => {
    const res = await fetchWithAuth(`/analytics/sessions/${sessionId}/feedback`, {
      method: 'PATCH',
      body: JSON.stringify({ rating, helpful, comment }),
    });
    if (!res.ok) throw new Error('Failed to save coaching feedback');
    return res.json();
  },

  deleteAnalyticsSession: async (sessionId: string): Promise<void> => {
    const res = await fetchWithAuth(`/analytics/sessions/${sessionId}`, { method: 'DELETE' });
    if (!res.ok) throw new Error('Failed to delete session');
  },

  getAnalyticsSummary: async (): Promise<AnalyticsSummary> => {
    const res = await fetchWithAuth('/analytics/summary');
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error?.message || err.detail || `Analytics unavailable (${res.status})`);
    }
    return res.json();
  },

  // Scheduled Revisions & Learning Summaries
  getRevisionSummary: async (tz: string): Promise<RevisionDigestResponse> => {
    const res = await fetchWithAuth(`/learning-intelligence/revisions/summary?tz=${encodeURIComponent(tz)}`);
    if (!res.ok) throw new Error('Failed to load revision summary');
    return res.json();
  },

  triggerRevisionDigest: async (tz: string) => {
    const res = await fetchWithAuth(`/learning-intelligence/revisions/schedule-now?tz=${encodeURIComponent(tz)}`, {
      method: 'POST',
    });
    if (!res.ok) throw new Error('Failed to trigger revision schedule');
    return res.json();
  },

  // Study Imports (File Uploads)
  uploadStudyNote: async (file: File, importKind = 'study_note'): Promise<StudyImportItem> => {
    const form = new FormData();
    form.append('file', file);
    form.append('import_kind', importKind);
    const res = await fetchWithAuth('/uploads', {
      method: 'POST',
      body: form,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error?.message || err.detail || 'Upload rejected');
    }
    return res.json();
  },

  listStudyImports: async (): Promise<StudyImportItem[]> => {
    const res = await fetchWithAuth('/uploads');
    if (!res.ok) throw new Error('Failed to load study imports');
    return res.json();
  },

  deleteStudyImport: async (id: string): Promise<void> => {
    const res = await fetchWithAuth(`/uploads/${id}`, { method: 'DELETE' });
    if (!res.ok) throw new Error('Failed to delete study import');
  },

  searchPersonalNotes: async (query: string, topK = 3) => {
    const res = await fetchWithAuth('/uploads/search', {
      method: 'POST',
      body: JSON.stringify({ query, top_k: topK }),
    });
    if (!res.ok) throw new Error('Failed to search personal notes');
    return res.json();
  },

  // Billing & Plans
  getBillingPlans: async () => {
    const res = await fetchWithAuth('/billing/plans');
    if (!res.ok) throw new Error('Failed to fetch billing plans');
    return res.json();
  },

  getSubscription: async () => {
    const res = await fetchWithAuth('/billing/subscription');
    if (!res.ok) throw new Error('Failed to fetch subscription');
    return res.json();
  },

  createCheckout: async (planName: 'PRO' | 'ENTERPRISE') => {
    const res = await fetchWithAuth('/billing/checkout', {
      method: 'POST',
      body: JSON.stringify({ plan_name: planName }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error?.message || err.detail || 'Checkout failed');
    }
    return res.json();
  },

  // Tutor session continuity & agent capabilities
  getLatestTutorSession: async (exerciseId?: string, signal?: AbortSignal) => {
    const q = exerciseId ? `?exercise_id=${encodeURIComponent(exerciseId)}` : '';
    const res = await fetchWithAuth(`/ai/tutor-sessions/latest${q}`, { signal });
    if (!res.ok) return { session_id: null, messages: [] };
    return res.json();
  },

  getAgentCapabilities: async () => {
    const res = await fetchWithAuth('/agents/capabilities');
    if (!res.ok) return null;
    return res.json();
  },

  // OAuth
  getOAuthProviders: async () => {
    const res = await fetchWithAuth('/auth/oauth/providers');
    if (!res.ok) return [];
    return res.json();
  },

  getGithubAuthorizeUrl: async () => {
    const redirectUri = `${window.location.origin}/auth/callback`;
    const res = await fetchWithAuth(`/auth/oauth/github/authorize?redirect_uri=${encodeURIComponent(redirectUri)}`);
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error?.message || err.detail || 'GitHub OAuth unavailable');
    }
    return res.json();
  },

  exchangeGithubCode: async (code: string, state: string) => {
    const res = await fetchWithAuth('/auth/oauth/github/exchange', {
      method: 'POST',
      body: JSON.stringify({ code, state }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error?.message || err.detail || 'OAuth exchange failed');
    }
    return res.json();
  },

  // BYOK AI Provider Credentials
  getByokSettings: async (): Promise<{
    credentials: Array<{
      id: string;
      provider: 'nim' | 'openai';
      masked_key: string;
      model: string;
      is_active: boolean;
      updated_at: string;
    }>;
    providers: Array<{
      provider: 'nim' | 'openai';
      label: string;
      models: string[];
      default_model: string;
    }>;
    active_provider: 'nim' | 'openai' | null;
    active_model: string | null;
  }> => {
    const res = await fetchWithAuth('/ai/credentials');
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error?.message || err.detail || 'Failed to load AI provider settings');
    }
    return res.json();
  },

  upsertByokCredential: async (payload: {
    provider: 'nim' | 'openai';
    api_key: string;
    model?: string;
    activate?: boolean;
  }) => {
    const res = await fetchWithAuth('/ai/credentials', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error?.message || err.detail || 'Failed to save API key');
    }
    return res.json();
  },

  deleteByokCredential: async (provider: 'nim' | 'openai'): Promise<void> => {
    const res = await fetchWithAuth(`/ai/credentials/${encodeURIComponent(provider)}`, {
      method: 'DELETE',
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error?.message || err.detail || 'Failed to delete API key');
    }
  },

  testByokCredential: async (payload: {
    provider: 'nim' | 'openai';
    model?: string;
    api_key?: string;
  }): Promise<{
    ok: boolean;
    provider: string;
    model: string;
    status_code: number | null;
    message: string;
    latency_ms: number;
  }> => {
    const res = await fetchWithAuth('/ai/credentials/test', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error?.message || err.detail || 'Connection test failed');
    }
    return res.json();
  },
};
