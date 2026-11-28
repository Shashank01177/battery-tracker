// background.js — service worker
// Handles notifications and context menu

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: 'autoagent-run',
    title: '🤖 Run with AutoAgent',
    contexts: ['selection'],
    documentUrlPatterns: ['https://chatgpt.com/*', 'https://chat.openai.com/*']
  });
});

// Context menu click → open popup with the selected text stored
chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId === 'autoagent-run' && info.selectionText) {
    chrome.storage.local.set({ pendingText: info.selectionText }, () => {
      chrome.action.openPopup?.();
    });
  }
});

// Notification click → bring focus back to the tab
chrome.notifications.onClicked.addListener((notifId) => {
  chrome.tabs.query({ active: true, lastFocusedWindow: true }, (tabs) => {
    if (tabs[0]) chrome.tabs.update(tabs[0].id, { active: true });
  });
});

// Message from popup to show notification
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === 'NOTIFY') {
    chrome.notifications.create({
      type: 'basic',
      iconUrl: 'icons/icon128.png',
      title: msg.title || 'AutoAgent',
      message: msg.message || '',
      priority: 2
    });
  }
});
