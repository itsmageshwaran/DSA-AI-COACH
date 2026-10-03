import { OutboundBridgeMessage, InboundBridgeMessage } from '../types/index.js';

// The allowed origins for our communication
const ALLOWED_ORIGINS = [
  'http://localhost:5173'
];

/**
 * Validates whether the message originated from a trusted source
 */
function isTrustedOrigin(origin: string): boolean {
  return ALLOWED_ORIGINS.includes(origin);
}

/**
 * Listens for messages from the DSA AI Coach web application
 */
window.addEventListener('message', (event) => {
  if (!isTrustedOrigin(event.origin)) return;

  const data = event.data;
  
  if (!data || data.source !== 'DSA_COACH_WEB') {
    return;
  }

  const message = data.data as OutboundBridgeMessage;
  if (!message || !message.type) return;

  // Forward the message to the extension's background script
  try {
    chrome.runtime.sendMessage({ 
      source: 'DSA_COACH_WEB_FORWARDED', 
      message 
    });
  } catch (err) {
    console.error('DSA Coach Companion: Failed to forward message to background script', err);
  }
});

/**
 * Listens for messages from the extension's background script
 * and forwards them to the DSA AI Coach web application
 */
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  void sender;
  void sendResponse;
  
  if (request && request.source === 'DSA_COACH_COMPANION_EXT') {
    const message = request.message as InboundBridgeMessage;
    
    window.postMessage({
      source: 'DSA_COACH_COMPANION_EXT',
      data: message
    }, '*'); // The content script is already restricted to specific domains via manifest matches
  }
});

// Announce presence immediately
window.postMessage({
  source: 'DSA_COACH_COMPANION_EXT',
  data: {
    type: 'EXTENSION_READY',
    payload: {
      version: chrome.runtime.getManifest().version,
      protocolVersion: '1.0.0',
      authorizedIntegrationConfigured: false
    },
    timestamp: Date.now()
  }
}, '*');

console.log('DSA Coach Companion: Content script injected and ready.');
