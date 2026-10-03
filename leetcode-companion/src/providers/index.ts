/**
 * Submission Provider Abstraction
 */

export interface SubmissionResult {
  success: boolean;
  message?: string;
  submissionId?: string;
}

export interface SubmissionProvider {
  isAvailable(): Promise<boolean>;
  authenticate(): Promise<boolean>;
  submit(problemSlug: string, language: string, sourceCode: string): Promise<SubmissionResult>;
  getSubmissionStatus(submissionId: string): Promise<any>;
  disconnect(): Promise<void>;
  getUnavailableReason(): string;
}

/**
 * Authorized LeetCode Provider
 * 
 * CRITICAL SAFETY BOUNDARY:
 * We strictly do NOT use undocumented/private LeetCode APIs, scraping, 
 * or reverse-engineering. This provider will remain disabled until an 
 * officially supported and authorized integration mechanism is available.
 */
export class AuthorizedLeetCodeProvider implements SubmissionProvider {
  async isAvailable(): Promise<boolean> {
    return false;
  }

  async authenticate(): Promise<boolean> {
    return false;
  }

  async submit(problemSlug: string, language: string, sourceCode: string): Promise<SubmissionResult> {
    void problemSlug;
    void language;
    void sourceCode;
    throw new Error('Direct LeetCode submission is not currently configured.');
  }

  async getSubmissionStatus(submissionId: string): Promise<any> {
    void submissionId;
    throw new Error('Direct LeetCode submission is not currently configured.');
  }

  async disconnect(): Promise<void> {
    // No-op
  }
  
  getUnavailableReason(): string {
    return 'NO_AUTHORIZED_INTEGRATION_CONFIGURED';
  }
}
