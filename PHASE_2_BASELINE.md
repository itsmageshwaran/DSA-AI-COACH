# PHASE 2 BASELINE

## 1. Current State of the LeetCode Companion Extension
- **Architecture**: A standard Chrome extension using Manifest V3 (`manifest.json` under `leetcode-companion/public`).
- **Communication Bridge**: `window.postMessage` handshake is established via a content script (`content/index.ts`) injected only into `http://localhost:5173/*`.
- **Background Worker**: `background/index.ts` receives messages from the content script and manages global state (current problem, code). It correctly processes `DSA_COACH_PING`, `DSA_COACH_PROBLEM_SELECTED`, `DSA_COACH_CODE_UPDATED`, and `DSA_COACH_OPEN_PROBLEM`.
- **Popup UI**: Basic extension popup exists (`src/popup`) but currently lacks the polished UI and deep problem context rendering required.

## 2. Capability Audit
| Capability | Status | Notes |
| :--- | :--- | :--- |
| Inject Content Script into DSA Coach | Working | `matches: ["http://localhost:5173/*"]` |
| `window.postMessage` bridge | Working | Passes messages correctly to background worker |
| `DSA_COACH_OPEN_PROBLEM` | Working | Correctly opens the LeetCode tab |
| **Detect LeetCode Problem Page** | Missing | No content script is injected into `https://leetcode.com/*` yet |
| **Extract LeetCode Metadata** | Missing | Need to build logic to parse the DOM of LeetCode |
| **Problem Completion Synchronization**| Missing | No frontend mechanism implemented yet to receive completions from LeetCode |

## 3. Implementation Plan for Phase 2
1. **Extend Manifest**: Add a content script that runs on `https://leetcode.com/problems/*` to detect the active problem.
2. **LeetCode Content Script**: Build a safe DOM scraper that reads the problem title and difficulty (without making private API calls or extracting cookies).
3. **Problem Handoff & Completion**: Provide a way inside LeetCode (or via the extension popup) for the user to indicate "I've solved it on LeetCode", which then sends a message to the backend via DSA Coach to mark it as verified/completed.
4. **Popup UX**: Redesign the popup UI in React/Vanilla HTML/CSS following `DESIGN_SYSTEM.md` constraints to show connection status, current problem, and completion sync actions.
5. **Backend Updates**: Add an endpoint on the backend (if missing) or use the existing completion API to persist external submissions properly.
