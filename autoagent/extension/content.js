// content.js — runs on chatgpt.com
// Grabs the latest selected text or the latest ChatGPT response block

// Listen for messages from popup asking for selected text
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === 'GET_SELECTION') {
    const selected = window.getSelection()?.toString()?.trim();
    if (selected && selected.length > 20) {
      sendResponse({ text: selected });
      return;
    }

    // Fallback: grab the last assistant response block
    const responseBlocks = document.querySelectorAll(
      '[data-message-author-role="assistant"], .markdown, .prose'
    );
    if (responseBlocks.length > 0) {
      const last = responseBlocks[responseBlocks.length - 1];
      const text = last.innerText?.trim();
      if (text && text.length > 20) {
        sendResponse({ text });
        return;
      }
    }

    sendResponse({ text: '' });
  }
});

// Visual flash when text is grabbed
chrome.runtime.onMessage.addListener((msg) => {
  if (msg.type === 'FLASH') {
    const sel = window.getSelection();
    if (sel && sel.rangeCount > 0) {
      const range = sel.getRangeAt(0);
      const rect  = range.getBoundingClientRect();
      const flash = document.createElement('div');
      flash.style.cssText = `
        position:fixed; left:${rect.left}px; top:${rect.top - 30}px;
        background:#6366f1; color:white; padding:4px 10px;
        border-radius:6px; font-size:12px; font-family:Inter,sans-serif;
        z-index:999999; pointer-events:none;
        animation: fadeOut 1.5s forwards;
      `;
      flash.textContent = '✅ Grabbed by AutoAgent';
      const style = document.createElement('style');
      style.textContent = '@keyframes fadeOut{0%{opacity:1;transform:translateY(0)}100%{opacity:0;transform:translateY(-8px)}}';
      document.head.appendChild(style);
      document.body.appendChild(flash);
      setTimeout(() => { flash.remove(); style.remove(); }, 1600);
    }
  }
});
