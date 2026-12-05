import { useState, useEffect, useRef, useCallback } from 'react';
import { WS_BASE } from '../../services/api';
import { platformApi } from '../../services/platform';

export interface SocraticCoachingData {
  observation: string;
  key_question: string;
  hint: string;
  sources?: string[];
}

export interface AgentCoachingData {
  final_output: string;
  tool_trace: Array<{ tool: string; success: boolean; latency_ms?: number; error?: string | null }>;
  rag_sources?: string[];
  provider_supports_tools?: boolean;
  termination_reason?: string | null;
}

export type Message = {
  id: string;
  sender: 'ai' | 'user';
  text: string;
  structured?: SocraticCoachingData;
  agentData?: AgentCoachingData;
};

export function validateCoachingData(value: unknown, sources: unknown = []): SocraticCoachingData {
  if (!value || typeof value !== 'object' || Array.isArray(value))
    throw new Error('Invalid coaching object');
  const fields = ['observation', 'key_question', 'hint'] as const;
  const record = value as Record<string, unknown>;
  if (Object.keys(record).some((key) => !fields.includes(key as (typeof fields)[number]))) {
    throw new Error('Unexpected coaching field');
  }
  const result = {} as SocraticCoachingData;
  for (const key of fields) {
    const field = record[key];
    if (
      typeof field !== 'string' ||
      [...field.trim()].length < 5 ||
      [...field.trim()].length > 600
    ) {
      throw new Error('Invalid coaching field');
    }
    result[key] = field.trim();
  }
  if (!Array.isArray(sources) || !sources.every((source) => typeof source === 'string')) {
    throw new Error('Invalid coaching sources');
  }
  return { ...result, sources };
}

export function useTutorWebSocket(problemId: string, ownerId?: string) {
  const token = localStorage.getItem('access_token');
  const sessionKey = ownerId
    ? `tutor_session_${ownerId}_${problemId}`
    : `tutor_session_${problemId}`;
  const [messages, setMessages] = useState<Message[]>([]);
  const [status, setStatus] = useState<'connecting' | 'connected' | 'disconnected' | 'error'>(
    'disconnected',
  );
  const [isStreaming, setIsStreaming] = useState(false);
  const [sessionId, setSessionId] = useState<string>(() => {
    return localStorage.getItem(sessionKey) || crypto.randomUUID();
  });
  const [restoredCount, setRestoredCount] = useState(0);
  const [coachError, setCoachError] = useState<string | null>(null);
  const activityRef = useRef(0);

  const wsRef = useRef<WebSocket | null>(null);
  const currentAiMessageRef = useRef<string>('');
  const pendingRef = useRef(false);
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const finishRequest = useCallback(() => {
    pendingRef.current = false;
    if (timeoutRef.current !== null) {
      clearTimeout(timeoutRef.current);
      timeoutRef.current = null;
    }
    setIsStreaming(false);
  }, []);

  const addNotice = useCallback((text: string) => {
    setMessages((prev) => {
      const next = [...prev];
      const last = next[next.length - 1];
      if (last && last.sender === 'ai' && last.text === '') {
        next[next.length - 1] = { ...last, text };
        return next;
      }
      next.push({ id: crypto.randomUUID(), sender: 'ai', text });
      return next;
    });
  }, []);

  // Load persisted tutor session continuity on mount/problem switch
  useEffect(() => {
    let active = true;
    setRestoredCount(0);
    setCoachError(null);
    const activity = ++activityRef.current;
    finishRequest();
    setMessages([]);
    const savedId = localStorage.getItem(sessionKey);
    setSessionId(savedId || crypto.randomUUID());
    if (savedId) {
      setSessionId(savedId);
    }
    if (!token || !problemId || problemId === 'unknown') return;

    const historyAbort = new AbortController();
    platformApi
      .getLatestTutorSession(problemId, historyAbort.signal)
      .then((res) => {
        if (!active || !res || activityRef.current !== activity) return;
        if (res.session_id) {
          setSessionId(res.session_id);
          localStorage.setItem(sessionKey, res.session_id);
        }
        if (Array.isArray(res.messages) && res.messages.length > 0) {
          const restored: Message[] = res.messages.map(
            (m: { role: string; content: string }, idx: number) => ({
              id: `restored_${idx}`,
              sender: m.role === 'user' ? 'user' : 'ai',
              text: m.content,
            }),
          );
          setMessages(restored);
          setRestoredCount(restored.length);
        }
      })
      .catch(() => {});

    return () => {
      active = false;
      historyAbort.abort();
    };
  }, [problemId, token, sessionKey, finishRequest]);

  const connect = useCallback(() => {
    if (wsRef.current) {
      const previous = wsRef.current;
      wsRef.current = null;
      previous.close();
    }
    finishRequest();
    setCoachError(null);
    if (!token) {
      setStatus('disconnected');
      return;
    }

    setStatus('connecting');
    const wsUrl = `${WS_BASE}/tutor?token=${encodeURIComponent(token)}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      if (wsRef.current !== ws) return;
      setStatus('connected');
      setMessages((prev) => {
        if (prev.length > 0) return prev;
        return [
          {
            id: Date.now().toString(),
            sender: 'ai',
            text: 'Howdy! I am Miss Minutes. Run your code or pick a coaching action below and we will work through it step by step.',
          },
        ];
      });
    };

    ws.onmessage = (event) => {
      if (wsRef.current !== ws) return;
      try {
        const data = JSON.parse(event.data);
        if (!data || typeof data !== 'object' || Array.isArray(data))
          throw new Error('Invalid event');

        if (data.error && data.event !== 'structured_coaching_error') {
          finishRequest();
          setCoachError('AI coaching is unavailable.');
          const extra =
            data.code === 'RATE_LIMIT_EXCEEDED' && data.retry_after
              ? ` (Retry after ${data.retry_after}s)`
              : '';
          addNotice(`⚠️ **Notice**: ${data.error}${extra}`);
          return;
        }

        if (data.event === 'guardrail_warning') {
          addNotice(`🛡️ **Safety Guardrail**: ${data.message}`);
          return;
        }

        if (data.event === 'structured_coaching_error') {
          finishRequest();
          setCoachError('AI coaching is unavailable.');
          addNotice(
            `⚠️ **Coaching Notice**: ${data.error}${data.fallback_guidance ? `\n\n💡 **Fallback Guidance**: ${data.fallback_guidance}` : ''}`,
          );
          return;
        }

        if (data.event === 'stream_start') {
          setIsStreaming(true);
          currentAiMessageRef.current = '';
          const msgId = Date.now().toString();
          setMessages((prev) => [...prev, { id: msgId, sender: 'ai', text: '' }]);
        } else if (data.event === 'agent_coaching') {
          const agentData: AgentCoachingData = data.data;
          if (data.session_id) {
            setSessionId(data.session_id);
            localStorage.setItem(sessionKey, data.session_id);
          }
          setMessages((prev) => {
            const next = [...prev];
            const last = next[next.length - 1];
            if (last && last.sender === 'ai') {
              next[next.length - 1] = { ...last, text: agentData.final_output, agentData };
            } else {
              next.push({
                id: Date.now().toString(),
                sender: 'ai',
                text: agentData.final_output,
                agentData,
              });
            }
            return next;
          });
          finishRequest();
        } else if (data.event === 'structured_coaching') {
          setCoachError(null);
          const structuredData = validateCoachingData(data.data, data.sources ?? []);
          const fallbackText = `**Observation**: ${structuredData.observation}\n\n**Key Question**: ${structuredData.key_question}\n\n**Hint**: ${structuredData.hint}`;

          setMessages((prev) => {
            if (prev.length === 0) {
              return [
                {
                  id: Date.now().toString(),
                  sender: 'ai',
                  text: fallbackText,
                  structured: structuredData,
                },
              ];
            }
            const newMessages = [...prev];
            const lastMsg = newMessages[newMessages.length - 1];
            if (lastMsg && lastMsg.sender === 'ai') {
              newMessages[newMessages.length - 1] = {
                ...lastMsg,
                text: fallbackText,
                structured: structuredData,
              };
            } else {
              newMessages.push({
                id: Date.now().toString(),
                sender: 'ai',
                text: fallbackText,
                structured: structuredData,
              });
            }
            return newMessages;
          });
          finishRequest();
        } else if (data.event === 'token') {
          setCoachError(null);
          if (typeof data.chunk !== 'string') throw new Error('Invalid token');
          currentAiMessageRef.current += data.chunk;
          const updatedText = currentAiMessageRef.current;
          setMessages((prev) => {
            if (prev.length === 0) return prev;
            const newMessages = [...prev];
            const lastMsg = newMessages[newMessages.length - 1];
            if (lastMsg && lastMsg.sender === 'ai') {
              newMessages[newMessages.length - 1] = {
                ...lastMsg,
                text: updatedText,
              };
            }
            return newMessages;
          });
        } else if (data.event === 'stream_cancelled') {
          currentAiMessageRef.current = '';
          finishRequest();
          setMessages((prev) => {
            const next = [...prev];
            const last = next[next.length - 1];
            if (last && last.sender === 'ai') {
              if (!last.text.trim()) {
                next[next.length - 1] = { ...last, text: 'Stream cancelled.' };
              } else if (!last.text.endsWith('[cancelled]')) {
                next[next.length - 1] = { ...last, text: `${last.text} [cancelled]` };
              }
            }
            return next;
          });
        } else if (data.event === 'stream_end') {
          currentAiMessageRef.current = '';
          finishRequest();
        } else if (data.message) {
          if (typeof data.message !== 'string') throw new Error('Invalid coach message');
          finishRequest();
          setMessages((prev) => [
            ...prev,
            {
              id: Date.now().toString(),
              sender: 'ai',
              text: data.message,
            },
          ]);
        }
      } catch {
        finishRequest();
        setCoachError('AI feedback is unavailable.');
        addNotice('The coach returned invalid feedback. Please try again.');
      }
    };

    ws.onclose = () => {
      if (wsRef.current !== ws) return;
      wsRef.current = null;
      setStatus('disconnected');
      finishRequest();
    };

    ws.onerror = (err) => {
      if (wsRef.current !== ws) return;
      console.error('WS Error:', err);
      setStatus('error');
      finishRequest();
    };
  }, [token, sessionKey, finishRequest, addNotice]);

  const disconnect = useCallback(() => {
    if (wsRef.current) {
      const ws = wsRef.current;
      wsRef.current = null;
      ws.close();
    }
    finishRequest();
  }, [finishRequest]);

  useEffect(() => {
    setMessages([]);
    currentAiMessageRef.current = '';
    connect();
    return () => disconnect();
  }, [connect, disconnect]);

  const sendMessage = useCallback(
    (action: string, payload: Record<string, unknown>) => {
      if (pendingRef.current) return;
      activityRef.current++;
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        localStorage.setItem(sessionKey, sessionId);
        try {
          wsRef.current.send(
            JSON.stringify({
              action,
              session_id: sessionId,
              require_live: true,
              exercise_id: problemId === 'unknown' ? undefined : problemId,
              ...payload,
            }),
          );
          setCoachError(null);
          pendingRef.current = true;
          setIsStreaming(true);
          timeoutRef.current = setTimeout(() => {
            finishRequest();
            setCoachError('The coaching request timed out. Reconnect and try again.');
            addNotice('The coaching request timed out. Reopen this problem to reconnect.');
            disconnect();
            setStatus('error');
          }, 60000);
        } catch {
          finishRequest();
          setCoachError('Unable to send your coaching request.');
          addNotice('Unable to send your coaching request. Please try again.');
        }
      } else {
        finishRequest();
        addNotice('The coach is disconnected. Reopen this problem to reconnect.');
      }
    },
    [problemId, sessionId, sessionKey, finishRequest, addNotice, disconnect],
  );

  const requestReview = useCallback(
    (code: string, context?: any, difficulty?: string, concept?: string, promptText?: string) => {
      if (pendingRef.current) return;
      const userPrompt = promptText || 'Analyze my solution structure and edge cases.';
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now().toString(),
          sender: 'user',
          text: userPrompt,
        },
      ]);

      sendMessage('code_auditor', {
        code,
        execution_result:
          context && Object.prototype.hasOwnProperty.call(context, 'executionResult')
            ? (context.executionResult ?? undefined)
            : context,
        ast_analysis: context?.astAnalysis,
        difficulty,
        concept,
      });
    },
    [pendingRef, sendMessage],
  );

  const askAction = useCallback(
    (
      action: string,
      code: string,
      label: string,
      executionResult?: any,
      astAnalysis?: any,
      difficulty?: string,
      concept?: string,
      learningContext?: unknown,
    ) => {
      if (pendingRef.current) return;
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now().toString(),
          sender: 'user',
          text: label,
        },
      ]);

      const isStructured = action === 'socratic_guide' || action === 'socratic_coaching';
      sendMessage(action, {
        code,
        execution_result: executionResult,
        ast_analysis: astAnalysis,
        difficulty,
        concept,
        structured: isStructured,
        learning_context: learningContext,
      });
    },
    [pendingRef, sendMessage],
  );

  const cancelStream = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN && pendingRef.current) {
      try {
        wsRef.current.send(JSON.stringify({ action: 'cancel', session_id: sessionId }));
      } catch {
        // Ignore send errors on closing socket
      }
    }
    finishRequest();
  }, [sessionId, finishRequest]);

  return {
    messages,
    status,
    isStreaming,
    sessionId,
    restoredCount,
    coachError,
    reconnect: connect,
    cancelStream,
    requestReview,
    askAction,
  };
}
