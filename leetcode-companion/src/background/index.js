import { COMPANION_PROTOCOL_VERSION } from '../types/index.js';
import { AuthorizedLeetCodeProvider } from '../providers/index.js';
// Maintain state for the popup
let state = {
    connected: false,
    currentProblem: null,
    currentCode: null
};
// Provider instance
const leetcodeProvider = new AuthorizedLeetCodeProvider();
// Helper to send messages to the content script of the active tab
async function sendToContentScript(message) {
    try {
        const tabs = await chrome.tabs.query({ url: "http://localhost:5173/*" });
        for (const tab of tabs) {
            if (tab.id) {
                chrome.tabs.sendMessage(tab.id, {
                    source: 'DSA_COACH_COMPANION_EXT',
                    message
                }).catch(() => {
                    // Ignore errors for tabs where content script might not be loaded
                });
            }
        }
    }
    catch (err) {
        console.error("Failed to send message to content script:", err);
    }
}
// Handle messages from content script or popup
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
    void sender; // Fix unused parameter
    // Messages from the Popup
    if (request.type === 'GET_STATE') {
        sendResponse(state);
        return true; // async response not strictly needed here but good practice
    }
    // Messages forwarded from the Content Script (DSA AI Coach Web)
    if (request.source === 'DSA_COACH_WEB_FORWARDED') {
        const msg = request.message;
        switch (msg.type) {
            case 'DSA_COACH_PING':
                state.connected = true;
                // Respond with EXTENSION_READY
                sendToContentScript({
                    type: 'EXTENSION_READY',
                    payload: {
                        version: chrome.runtime.getManifest().version,
                        protocolVersion: COMPANION_PROTOCOL_VERSION,
                        authorizedIntegrationConfigured: false
                    },
                    timestamp: Date.now()
                });
                break;
            case 'DSA_COACH_PROBLEM_SELECTED':
                state.currentProblem = {
                    problemId: msg.payload.problemId,
                    problemSlug: msg.payload.problemSlug,
                    title: msg.payload.title,
                    leetcodeUrl: msg.payload.leetcodeUrl
                };
                state.currentCode = null; // Reset code on new problem
                sendToContentScript({
                    type: 'PROBLEM_RECEIVED',
                    payload: {
                        problemSlug: msg.payload.problemSlug,
                        title: msg.payload.title
                    },
                    timestamp: Date.now()
                });
                break;
            case 'DSA_COACH_CODE_UPDATED':
                state.currentCode = msg.payload.sourceCode;
                if (state.currentProblem && state.currentProblem.problemSlug === msg.payload.problemSlug) {
                    state.currentProblem.language = msg.payload.language;
                }
                sendToContentScript({
                    type: 'CODE_RECEIVED',
                    payload: {
                        problemSlug: msg.payload.problemSlug,
                        bytesReceived: msg.payload.sourceCode.length
                    },
                    timestamp: Date.now()
                });
                // Whenever code is received, also let the web app know that submission is disabled
                leetcodeProvider.isAvailable().then(available => {
                    if (!available) {
                        sendToContentScript({
                            type: 'SUBMISSION_UNAVAILABLE',
                            payload: {
                                reason: 'NO_AUTHORIZED_INTEGRATION_CONFIGURED',
                                message: 'Direct LeetCode submission is not currently configured.'
                            },
                            timestamp: Date.now()
                        });
                    }
                });
                break;
            case 'DSA_COACH_OPEN_PROBLEM':
                chrome.tabs.create({ url: msg.payload.leetcodeUrl });
                sendToContentScript({
                    type: 'LEETCODE_OPENED',
                    payload: {
                        url: msg.payload.leetcodeUrl
                    },
                    timestamp: Date.now()
                });
                break;
        }
    }
    // Messages from LeetCode page content script
    if (request.source === 'DSA_COACH_LEETCODE_PAGE') {
        if (request.type === 'LEETCODE_PROBLEM_DETECTED') {
            // We could store the detected problem on state if we want the popup to know
            // state.detectedLeetCodeProblem = request.payload;
        }
    }
});
