/**
 * Submission Provider Abstraction
 */
/**
 * Authorized LeetCode Provider
 *
 * CRITICAL SAFETY BOUNDARY:
 * We strictly do NOT use undocumented/private LeetCode APIs, scraping,
 * or reverse-engineering. This provider will remain disabled until an
 * officially supported and authorized integration mechanism is available.
 */
export class AuthorizedLeetCodeProvider {
    async isAvailable() {
        return false;
    }
    async authenticate() {
        return false;
    }
    async submit(problemSlug, language, sourceCode) {
        void problemSlug;
        void language;
        void sourceCode;
        throw new Error('Direct LeetCode submission is not currently configured.');
    }
    async getSubmissionStatus(submissionId) {
        void submissionId;
        throw new Error('Direct LeetCode submission is not currently configured.');
    }
    async disconnect() {
        // No-op
    }
    getUnavailableReason() {
        return 'NO_AUTHORIZED_INTEGRATION_CONFIGURED';
    }
}
