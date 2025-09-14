// background.js - service worker
let perTabData = {};
const CO2_PER_MB_GRAMS = 0.1;
const TIME_CO2_GRAMS_PER_MIN = 0.02;
const DEFAULT_LIMIT_GRAMS = 50;

function saveTotals() {
  chrome.storage.local.set({ perTabData });
}

function getTodayDateString() {
    const today = new Date();
    return today.toISOString().split('T')[0];
}

chrome.tabs.onActivated.addListener(async (activeInfo) => {
  const now = Date.now();
  if (!perTabData[activeInfo.tabId]) perTabData[activeInfo.tabId] = { bytes: 0, timeMs: 0, lastActiveTs: now, title: "" };
  perTabData[activeInfo.tabId].lastActiveTs = now;
  saveTotals();
});

chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (!perTabData[tabId]) perTabData[tabId] = { bytes: 0, timeMs: 0, lastActiveTs: 0, title: tab.title || tab.url || "" };
  perTabData[tabId].title = tab.title || tab.url || perTabData[tabId].title;
  saveTotals();
});

chrome.webRequest.onCompleted.addListener((details) => {
  if (details.tabId < 0) return;
  const contentLengthHeader = (details.responseHeaders || []).find(h => h.name.toLowerCase() === 'content-length');
  let bytes = 0;
  if (contentLengthHeader) bytes = parseInt(contentLengthHeader.value) || 0;
  else if (details.encodedDataLength) bytes = details.encodedDataLength || 0;
  if (!perTabData[details.tabId]) perTabData[details.tabId] = { bytes: 0, timeMs: 0, lastActiveTs: 0, title: "" };
  perTabData[details.tabId].bytes += bytes;
  saveTotals();
}, { urls: ["<all_urls>"] }, ["responseHeaders"]);

setInterval(async () => {
  const now = Date.now();
  const tabs = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
  if (tabs.length > 0) {
    const tab = tabs[0];
    if (!perTabData[tab.id]) perTabData[tab.id] = { bytes: 0, timeMs: 0, lastActiveTs: now, title: tab.title || tab.url || "" };
    const last = perTabData[tab.id].lastActiveTs || now;
    perTabData[tab.id].timeMs += Math.max(0, now - last);
    perTabData[tab.id].lastActiveTs = now;
    perTabData[tab.id].title = tab.title || perTabData[tab.id].title;
    saveTotals();
  }
  
  let totalGrams = 0;
  for (const id in perTabData) {
    const d = perTabData[id];
    const mb = d.bytes / (1024 * 1024);
    const timeMinutes = d.timeMs / 60000;
    totalGrams += (mb * CO2_PER_MB_GRAMS) + (timeMinutes * TIME_CO2_GRAMS_PER_MIN);
  }
  chrome.storage.local.set({ totalGrams });

  // --- FIX: More robust alert logic ---
  const storage = await chrome.storage.local.get(["userLimit", "alertShownDate"]);
  const limit = storage.userLimit || DEFAULT_LIMIT_GRAMS;
  const alertShownDate = storage.alertShownDate;
  const today = getTodayDateString();

  if (totalGrams > limit && alertShownDate !== today) {
    const activeTabs = await chrome.tabs.query({ active: true, currentWindow: true });
    if (activeTabs.length > 0 && activeTabs[0].url.startsWith('http')) {
        try {
            await chrome.scripting.executeScript({
                target: { tabId: activeTabs[0].id },
                func: () => {
                    confirm("Your daily quota for web carbon emission is at its limit. Click OK to continue.");
                }
            });
            // ONLY mark as shown if the script executes successfully
            await chrome.storage.local.set({ alertShownDate: today });
        } catch (e) {
            console.error("Carbon Tracker: Could not inject alert script.", e);
        }
    }
  }
}, 1500);

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg === "getData") {
    const result = [];
    for (const id in perTabData) {
      const d = perTabData[id];
      const mb = d.bytes / (1024*1024);
      const timeMinutes = d.timeMs / 60000;
      result.push({ 
        tabId: id, 
        title: d.title || "unknown", 
        grams: (mb * CO2_PER_MB_GRAMS) + (timeMinutes * TIME_CO2_GRAMS_PER_MIN),
        minutes: timeMinutes 
      });
    }
    chrome.storage.local.get(["totalGrams", "userLimit"], (store) => {
      sendResponse({ items: result, totalGrams: store.totalGrams || 0, limit: store.userLimit || DEFAULT_LIMIT_GRAMS });
    });
    return true;
  } else if (msg.action === "reset") {
    perTabData = {};
    chrome.storage.local.set({ perTabData, totalGrams: 0, alertShownDate: null });
    sendResponse({ ok: true });
  }
});

chrome.tabs.onRemoved.addListener((tabId) => {
    if (perTabData[tabId]) {
        delete perTabData[tabId];
        saveTotals();
    }
});