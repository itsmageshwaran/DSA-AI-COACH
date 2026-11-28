import { fetchWithAuth } from './api';

export interface TestCaseInput {
  input_data: Record<string, any>;
  expected_output?: any;
}

export interface ExecutionTestCaseResult {
  test_case_index?: number;
  passed: boolean;
  input_data?: Record<string, unknown> | unknown;
  input?: Record<string, unknown> | unknown;
  expected_output?: unknown;
  expected?: unknown;
  actual_output?: unknown;
  actual?: unknown;
  stdout?: string;
  stderr?: string;
  runtime_ms?: number;
  execution_time_ms?: number;
  memory_kb?: number;
  status?: string;
  error_message?: string | null;
  error?: string;
  is_hidden?: boolean;
}

export interface ExecutionResult {
  status?: string;
  success?: boolean;
  passed_count?: number;
  total_count?: number;
  pass_rate?: number;
  avg_runtime_ms?: number;
  peak_memory_kb?: number;
  compilation_output?: string;
  error?: string;
  output?: string;
  execution_time_ms?: number;
  memory_used_kb?: number;
  test_results: ExecutionTestCaseResult[];
}

export function isExecutionPassed(result?: ExecutionResult | null): boolean {
  if (!result) return false;
  if (typeof result.success === 'boolean') return result.success;
  if (typeof result.status === 'string') {
    return result.status.toUpperCase() === 'ACCEPTED';
  }
  return Array.isArray(result.test_results) && result.test_results.length > 0
    ? result.test_results.every((tc) => tc.passed)
    : false;
}

export interface ExecutionRunRequest {
  code: string;
  language?: string;
  test_cases: TestCaseInput[];
  entrypoint?: string;
}

export interface ExecutionRunResponse {
  execution: ExecutionResult;
}

export interface ExecutionSubmitRequest {
  exercise_id: string;
  code: string;
  language?: string;
  entrypoint?: string;
  custom_test_cases?: TestCaseInput[];
}

export interface ExecutionSubmitResponse {
  submission_id: string;
  exercise_id: string;
  status: string;
  execution: ExecutionResult;
  progress_updated: boolean;
  new_achievements?: any[];
  mastery_update?: {
    concept: string;
    old_percentage: number;
    new_percentage: number;
  };
  next_problem?: {
    exercise_id: string | null;
    title: string;
    difficulty: string;
    concept: string;
    reason: string;
  };
}

export const executionApi = {
  run: async (request: ExecutionRunRequest): Promise<ExecutionRunResponse> => {
    const res = await fetchWithAuth('/execution/run', {
      method: 'POST',
      body: JSON.stringify(request)
    });
    if (!res.ok) throw new Error('Failed to run code');
    return res.json();
  },

  submit: async (request: ExecutionSubmitRequest): Promise<ExecutionSubmitResponse> => {
    const res = await fetchWithAuth('/execution/submit', {
      method: 'POST',
      body: JSON.stringify(request)
    });
    if (!res.ok) throw new Error('Failed to submit code');
    return res.json();
  }
};
