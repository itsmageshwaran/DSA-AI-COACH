/**
 * DSA AI Coach <-> LeetCode Companion Bridge Protocol
 *
 * Defines strictly-typed schemas and communication contracts between
 * the DSA AI Coach web application and the browser extension.
 *
 * STRICT SAFETY RULES:
 * 1. Allowed origins only (http://localhost:5173, production domain).
 * 2. Never include auth tokens, passwords, cookies, or credentials.
 * 3. Never execute arbitrary code or evaluate strings.
 */

export const COMPANION_PROTOCOL_VERSION = '1.0.0';

export type CompanionConnectionStatus =
  | 'DISCONNECTED'
  | 'CONNECTING'
  | 'CONNECTED'
  | 'ERROR';

// ── Outbound Messages (DSA AI Coach -> Companion Extension) ─────────────

export interface PingMessage {
  type: 'DSA_COACH_PING';
  protocolVersion: string;
  timestamp: number;
}

export interface ProblemSelectedPayload {
  problemId: string;
  problemSlug: string;
  title: string;
  difficulty?: string;
  leetcodeSlug?: string | null;
  leetcodeUrl?: string | null;
}

export interface ProblemSelectedMessage {
  type: 'DSA_COACH_PROBLEM_SELECTED';
  protocolVersion: string;
  payload: ProblemSelectedPayload;
  timestamp: number;
}

export interface CodeUpdatedPayload {
  problemId: string;
  problemSlug: string;
  title: string;
  language: string;
  sourceCode: string;
  leetcodeSlug?: string | null;
  leetcodeUrl?: string | null;
}

export interface CodeUpdatedMessage {
  type: 'DSA_COACH_CODE_UPDATED';
  protocolVersion: string;
  payload: CodeUpdatedPayload;
  timestamp: number;
}

export interface OpenProblemPayload {
  leetcodeUrl: string;
  title: string;
}

export interface OpenProblemMessage {
  type: 'DSA_COACH_OPEN_PROBLEM';
  protocolVersion: string;
  payload: OpenProblemPayload;
  timestamp: number;
}

export type OutboundBridgeMessage =
  | PingMessage
  | ProblemSelectedMessage
  | CodeUpdatedMessage
  | OpenProblemMessage;

// ── Inbound Messages (Companion Extension -> DSA AI Coach) ──────────────

export interface ExtensionReadyPayload {
  version: string;
  protocolVersion: string;
  authorizedIntegrationConfigured: boolean;
}

export interface ExtensionReadyMessage {
  type: 'EXTENSION_READY';
  payload: ExtensionReadyPayload;
  timestamp: number;
}

export interface ExtensionDisconnectedMessage {
  type: 'EXTENSION_DISCONNECTED';
  timestamp: number;
}

export interface CodeReceivedPayload {
  problemSlug: string;
  bytesReceived: number;
}

export interface CodeReceivedMessage {
  type: 'CODE_RECEIVED';
  payload: CodeReceivedPayload;
  timestamp: number;
}

export interface ProblemReceivedPayload {
  problemSlug: string;
  title: string;
}

export interface ProblemReceivedMessage {
  type: 'PROBLEM_RECEIVED';
  payload: ProblemReceivedPayload;
  timestamp: number;
}

export interface LeetCodeOpenedPayload {
  url: string;
}

export interface LeetCodeOpenedMessage {
  type: 'LEETCODE_OPENED';
  payload: LeetCodeOpenedPayload;
  timestamp: number;
}

export interface SubmissionUnavailablePayload {
  reason: 'NO_AUTHORIZED_INTEGRATION_CONFIGURED' | 'DISABLED';
  message: string;
}

export interface SubmissionUnavailableMessage {
  type: 'SUBMISSION_UNAVAILABLE';
  payload: SubmissionUnavailablePayload;
  timestamp: number;
}

export type InboundBridgeMessage =
  | ExtensionReadyMessage
  | ExtensionDisconnectedMessage
  | CodeReceivedMessage
  | ProblemReceivedMessage
  | LeetCodeOpenedMessage
  | SubmissionUnavailableMessage;
