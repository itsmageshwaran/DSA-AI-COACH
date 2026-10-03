import { useState, useEffect, useCallback, useRef } from 'react';
import {
  COMPANION_PROTOCOL_VERSION,
  type CompanionConnectionStatus,
  type InboundBridgeMessage,
  type OutboundBridgeMessage,
  type ProblemSelectedPayload,
  type CodeUpdatedPayload,
} from './companionProtocol';

const EXTENSION_SOURCE = 'DSA_COACH_COMPANION_EXT';
const DOCK_SOURCE = 'DSA_COACH_WEB';

export interface UseCompanionOptions {
  currentProblem?: {
    id: string;
    title: string;
    difficulty?: string;
    leetcode_slug?: string | null;
    leetcode_url?: string | null;
  } | null;
  code?: string;
  language?: string;
}

export function useCompanionBridge({ currentProblem, code, language = 'python' }: UseCompanionOptions) {
  const [status, setStatus] = useState<CompanionConnectionStatus>('DISCONNECTED');
  const [extensionVersion, setExtensionVersion] = useState<string | null>(null);
  const [lastAck, setLastAck] = useState<string | null>(null);
  const pingIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Send an outbound message to window (content script relays to background)
  const sendMessage = useCallback((msg: OutboundBridgeMessage) => {
    window.postMessage(
      {
        source: DOCK_SOURCE,
        data: msg,
      },
      window.location.origin
    );
  }, []);

  // Ping the extension to check presence
  const pingCompanion = useCallback(() => {
    sendMessage({
      type: 'DSA_COACH_PING',
      protocolVersion: COMPANION_PROTOCOL_VERSION,
      timestamp: Date.now(),
    });
  }, [sendMessage]);

  // Handle messages posted from companion content script
  useEffect(() => {
    const handleWindowMessage = (event: MessageEvent) => {
      // Security: Only accept messages from same origin
      if (event.origin !== window.location.origin) return;

      const { source, data } = event.data || {};
      if (source !== EXTENSION_SOURCE || !data || typeof data !== 'object') return;

      const message = data as InboundBridgeMessage;

      switch (message.type) {
        case 'EXTENSION_READY':
          setStatus('CONNECTED');
          setExtensionVersion(message.payload?.version || '1.0.0');
          break;

        case 'EXTENSION_DISCONNECTED':
          setStatus('DISCONNECTED');
          break;

        case 'PROBLEM_RECEIVED':
          setLastAck(`Problem linked: ${message.payload.title}`);
          break;

        case 'CODE_RECEIVED':
          setLastAck(`Code synced (${message.payload.bytesReceived} bytes)`);
          break;

        case 'LEETCODE_OPENED':
          setLastAck('Opened on LeetCode');
          break;

        case 'SUBMISSION_UNAVAILABLE':
          setLastAck('Direct submission unavailable (not configured)');
          break;
      }
    };

    window.addEventListener('message', handleWindowMessage);

    // Initial ping and setup lightweight heartbeat every 8 seconds
    pingCompanion();
    pingIntervalRef.current = setInterval(pingCompanion, 8000);

    return () => {
      window.removeEventListener('message', handleWindowMessage);
      if (pingIntervalRef.current) clearInterval(pingIntervalRef.current);
    };
  }, [pingCompanion]);

  // Sync problem selection whenever currentProblem changes
  useEffect(() => {
    if (!currentProblem || status !== 'CONNECTED') return;

    const payload: ProblemSelectedPayload = {
      problemId: currentProblem.id,
      problemSlug: currentProblem.leetcode_slug || currentProblem.id,
      title: currentProblem.title,
      difficulty: currentProblem.difficulty,
      leetcodeSlug: currentProblem.leetcode_slug,
      leetcodeUrl: currentProblem.leetcode_url,
    };

    sendMessage({
      type: 'DSA_COACH_PROBLEM_SELECTED',
      protocolVersion: COMPANION_PROTOCOL_VERSION,
      payload,
      timestamp: Date.now(),
    });
  }, [currentProblem, status, sendMessage]);

  // Explicit action: Send latest code to Companion
  const sendCodeToCompanion = useCallback(() => {
    if (!currentProblem) return false;

    const payload: CodeUpdatedPayload = {
      problemId: currentProblem.id,
      problemSlug: currentProblem.leetcode_slug || currentProblem.id,
      title: currentProblem.title,
      language: language,
      sourceCode: code || '',
      leetcodeSlug: currentProblem.leetcode_slug,
      leetcodeUrl: currentProblem.leetcode_url,
    };

    sendMessage({
      type: 'DSA_COACH_CODE_UPDATED',
      protocolVersion: COMPANION_PROTOCOL_VERSION,
      payload,
      timestamp: Date.now(),
    });
    return true;
  }, [currentProblem, code, language, sendMessage]);

  // Explicit action: Request Companion to open official LeetCode URL
  const openOnLeetCode = useCallback(() => {
    const url = currentProblem?.leetcode_url || (currentProblem?.leetcode_slug ? `https://leetcode.com/problems/${currentProblem.leetcode_slug}/` : null);
    if (!url) return false;

    if (status === 'CONNECTED') {
      sendMessage({
        type: 'DSA_COACH_OPEN_PROBLEM',
        protocolVersion: COMPANION_PROTOCOL_VERSION,
        payload: {
          leetcodeUrl: url,
          title: currentProblem?.title || '',
        },
        timestamp: Date.now(),
      });
    } else {
      // Graceful fallback if extension is not installed: direct window.open
      window.open(url, '_blank', 'noopener,noreferrer');
    }
    return true;
  }, [currentProblem, status, sendMessage]);

  return {
    status,
    isConnected: status === 'CONNECTED',
    extensionVersion,
    lastAck,
    sendCodeToCompanion,
    openOnLeetCode,
    pingCompanion,
  };
}
