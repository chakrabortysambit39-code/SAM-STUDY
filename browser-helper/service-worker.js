const SAM_STUDY_IMPORT_URL = "https://sam-study-sixp.onrender.com/api/school-diary/import";
const ALLOWED_PORTAL_PREFIX = "https://vconnect.myclassboard.com/StudentERP/";

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message?.type !== "SAM_STUDY_SYNC_DIARY") return undefined;
  const senderUrl = sender?.tab?.url || "";
  if (!senderUrl.startsWith(ALLOWED_PORTAL_PREFIX)) {
    sendResponse({ ok: false, error: "Sync is allowed only from the MyClassBoard student portal." });
    return undefined;
  }
  (async () => {
    const { syncToken } = await chrome.storage.local.get(["syncToken"]);
    if (!syncToken || typeof syncToken !== "string") {
      sendResponse({ ok: false, error: "Save your SAM-STUDY sync token in the extension first." });
      return;
    }
    const response = await fetch(SAM_STUDY_IMPORT_URL, {
      method: "POST",
      headers: {"Content-Type":"application/json","Authorization":`Bearer ${syncToken}`},
      body: JSON.stringify(message.payload)
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok || !result.ok) {
      sendResponse({ ok: false, error: result.error || `SAM-STUDY returned HTTP ${response.status}.` });
      return;
    }
    sendResponse({ ok: true, result });
  })().catch(error => sendResponse({ ok:false, error:error?.message || "Could not connect to SAM-STUDY." }));
  return true;
});