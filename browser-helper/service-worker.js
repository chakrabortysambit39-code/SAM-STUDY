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

    const payloads = Array.isArray(message.payloads) ? message.payloads : (message.payload ? [message.payload] : []);
    if (!payloads.length || payloads.length > 20) {
      sendResponse({ ok: false, error: "No subject groups were detected, or too many groups were included." });
      return;
    }

    const results = [];
    for (const payload of payloads) {
      const response = await fetch(SAM_STUDY_IMPORT_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json", "Authorization": `Bearer ${syncToken}` },
        body: JSON.stringify(payload)
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok || !result.ok) {
        sendResponse({ ok: false, error: result.error || `SAM-STUDY returned HTTP ${response.status} while syncing ${payload.subject || "a subject"}.`, partialResults: results });
        return;
      }
      results.push(result);
    }
    sendResponse({ ok: true, results });
  })().catch(error => sendResponse({ ok: false, error: error?.message || "Could not connect to SAM-STUDY." }));

  return true;
});
