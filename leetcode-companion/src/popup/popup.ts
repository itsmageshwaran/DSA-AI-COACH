import { ExtensionState } from '../types/index.js';

document.addEventListener('DOMContentLoaded', async () => {
  const connectionStatus = document.getElementById('connectionStatus')!;
  const problemCard = document.getElementById('problemCard')!;
  const problemTitle = document.getElementById('problemTitle')!;
  const problemLanguage = document.getElementById('problemLanguage')!;
  const codeStatus = document.getElementById('codeStatus')!;
  const btnOpenLeetCode = document.getElementById('btnOpenLeetCode') as HTMLButtonElement;
  const btnReturnToCoach = document.getElementById('btnReturnToCoach') as HTMLButtonElement;

  btnReturnToCoach.onclick = () => {
    // Attempt to focus the DSA Coach tab if it exists
    chrome.tabs.query({ url: "*://localhost:5173/*" }, (tabs) => {
      if (tabs.length > 0) {
        chrome.tabs.update(tabs[0].id!, { active: true });
        chrome.windows.update(tabs[0].windowId, { focused: true });
      } else {
        chrome.tabs.create({ url: "http://localhost:5173/" });
      }
    });
  };

  // Fetch state from background script
  chrome.runtime.sendMessage({ type: 'GET_STATE' }, (state: ExtensionState) => {
    if (!state) return;

    if (state.connected) {
      connectionStatus.className = 'status connected';
      connectionStatus.textContent = '✔ Connected to DSA Coach';
    } else {
      connectionStatus.className = 'status disconnected';
      connectionStatus.textContent = '✖ Not Connected';
    }

    if (state.currentProblem) {
      problemCard.style.display = 'block';
      problemTitle.textContent = state.currentProblem.title;
      problemLanguage.textContent = state.currentProblem.language || 'Unknown';
      
      if (state.currentProblem.leetcodeUrl) {
        btnOpenLeetCode.disabled = false;
        btnOpenLeetCode.onclick = () => {
          chrome.tabs.create({ url: state.currentProblem!.leetcodeUrl as string });
        };
      }
    }

    if (state.currentCode) {
      codeStatus.style.display = 'block';
    }
  });
});
