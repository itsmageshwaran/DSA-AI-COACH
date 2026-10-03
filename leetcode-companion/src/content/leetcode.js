"use strict";
// leetcode.ts - Content script for LeetCode problem pages
function getProblemSlug() {
    const match = window.location.pathname.match(/\/problems\/([^/]+)/);
    return match ? match[1] : null;
}
function getProblemTitle() {
    // Try to parse from document title: "Two Sum - LeetCode" -> "Two Sum"
    const title = document.title;
    if (title && title.includes(' - LeetCode')) {
        return title.split(' - LeetCode')[0];
    }
    return getProblemSlug() || 'Unknown Problem';
}
function notifyBackground() {
    const slug = getProblemSlug();
    if (!slug)
        return;
    const title = getProblemTitle();
    try {
        chrome.runtime.sendMessage({
            source: 'DSA_COACH_LEETCODE_PAGE',
            type: 'LEETCODE_PROBLEM_DETECTED',
            payload: {
                problemSlug: slug,
                title: title,
                url: window.location.href
            }
        });
    }
    catch (err) {
        console.error('DSA Coach: Failed to send metadata to background', err);
    }
}
// Run immediately
notifyBackground();
// Also observe for SPA navigations
let lastUrl = window.location.href;
const observer = new MutationObserver(() => {
    if (window.location.href !== lastUrl) {
        lastUrl = window.location.href;
        // Delay slightly to let the new page title load
        setTimeout(notifyBackground, 1000);
    }
});
observer.observe(document.body, { childList: true, subtree: true });
console.log('DSA Coach: LeetCode problem detector active.');
