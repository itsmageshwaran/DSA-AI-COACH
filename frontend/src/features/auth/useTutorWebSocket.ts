import { useState, useEffect, useRef, useCallback } from 'react';
import { WS_BASE } from '../../services/api';

export interface SocraticCoachingData {
  observation: string;
  key_question: string;
  hint: string;
  sources?: string[];
}

export type Message = {
  id: string;
  sender: 'ai' | 'user';
  text: string;
  structured?: SocraticCoachingData;
};

export function useTutorWebSocket(problemId: string) {
  const token = localStorage.getItem('access_token');
  const [messages, setMessages] = useState<Message[]>([]);
  const [status, setStatus] = useState<'connecting' | 'connected' | 'disconnected' | 'error'>('disconnected');
  const [isStreaming, setIsStreaming] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const currentAiMessageRef = useRef<string>('');

  const connect = useCallback(() => {
    if (!token) return;
    
    setStatus('connecting');
    const wsUrl = `${WS_BASE}/tutor?token=${token}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setStatus('connected');
      setMessages(prev => [...prev, {
        id: Date.now().toString(),
        sender: 'ai',
        text: 'Connection established. How can I help you with this problem?'
      }]);
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        
        if (data.error) {
          setIsStreaming(false);
          setMessages(prev => [...prev, {
            id: Date.now().toString(),
            sender: 'ai',
            text: `⚠️ **Notice**: ${data.error}`
          }]);
          return;
        }

        if (data.event === "guardrail_warning") {
          setMessages(prev => [...prev, {
            id: Date.now().toString(),
            sender: 'ai',
            text: `🛡️ **Safety Guardrail**: ${data.message}`
          }]);
          return;
        }

        if (data.event === "structured_coaching_error") {
          setIsStreaming(false);
          setMessages(prev => [...prev, {
            id: Date.now().toString(),
            sender: 'ai',
            text: `⚠️ **Coaching Notice**: ${data.error}${data.fallback_guidance ? `\n\n💡 **Fallback Guidance**: ${data.fallback_guidance}` : ''}`
          }]);
          return;
        }

        if (data.event === "stream_start") {
          setIsStreaming(true);
          currentAiMessageRef.current = '';
          const msgId = Date.now().toString();
          setMessages(prev => [...prev, { id: msgId, sender: 'ai', text: '' }]);
        } else if (data.event === "structured_coaching") {
          const structuredData: SocraticCoachingData = {
            ...data.data,
            sources: data.sources || [],
          };
          const fallbackText = `**Observation**: ${structuredData.observation}\n\n**Key Question**: ${structuredData.key_question}\n\n**Hint**: ${structuredData.hint}`;

          setMessages(prev => {
            if (prev.length === 0) {
              return [{ id: Date.now().toString(), sender: 'ai', text: fallbackText, structured: structuredData }];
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
              newMessages.push({ id: Date.now().toString(), sender: 'ai', text: fallbackText, structured: structuredData });
            }
            return newMessages;
          });
          setIsStreaming(false);
        } else if (data.event === "token") {
          currentAiMessageRef.current += data.chunk;
          const updatedText = currentAiMessageRef.current;
          setMessages(prev => {
            if (prev.length === 0) return prev;
            const newMessages = [...prev];
            const lastMsg = newMessages[newMessages.length - 1];
            if (lastMsg && lastMsg.sender === 'ai') {
              newMessages[newMessages.length - 1] = {
                ...lastMsg,
                text: updatedText
              };
            }
            return newMessages;
          });
        } else if (data.event === "stream_end") {
          currentAiMessageRef.current = '';
          setIsStreaming(false);
        } else if (data.message) {
          setIsStreaming(false);
          setMessages(prev => [...prev, {
            id: Date.now().toString(),
            sender: 'ai',
            text: data.message
          }]);
        }
      } catch (e) {
        console.error("Failed to parse WS message:", event.data);
      }
    };

    ws.onclose = () => {
      setStatus('disconnected');
      setIsStreaming(false);
    };

    ws.onerror = (err) => {
      console.error("WS Error:", err);
      setStatus('error');
      setIsStreaming(false);
    };
  }, [token, problemId]);

  const disconnect = useCallback(() => {
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
  }, []);

  useEffect(() => {
    connect();
    return () => disconnect();
  }, [connect, disconnect]);

  const sendMessage = useCallback((action: string, payload: any) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        action,
        ...payload
      }));
    } else {
      console.warn("WebSocket is not connected.");
    }
  }, []);

  const requestReview = useCallback((code: string, context?: any, difficulty?: string, concept?: string, promptText?: string) => {
    const userPrompt = promptText || "Analyze my solution structure and edge cases.";
    setMessages(prev => [...prev, {
      id: Date.now().toString(),
      sender: 'user',
      text: userPrompt
    }]);

    sendMessage('code_auditor', {
      code,
      execution_result: context?.executionResult,
      ast_analysis: context?.astAnalysis,
      difficulty,
      concept
    });
  }, [sendMessage]);

  const askAction = useCallback((action: string, code: string, label: string, executionResult?: any, astAnalysis?: any, difficulty?: string, concept?: string) => {
    setMessages(prev => [...prev, {
      id: Date.now().toString(),
      sender: 'user',
      text: label
    }]);

    const isStructured = action === 'socratic_guide' || action === 'socratic_coaching';
    sendMessage(action, {
      code,
      execution_result: executionResult,
      ast_analysis: astAnalysis,
      difficulty,
      concept,
      structured: isStructured
    });
  }, [sendMessage]);

  return {
    messages,
    status,
    isStreaming,
    requestReview,
    askAction
  };
}
