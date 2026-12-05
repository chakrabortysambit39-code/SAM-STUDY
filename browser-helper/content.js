(() => {
  "use strict";

  const SUBJECTS = [
    "English", "Hindi", "Marathi", "Mathematics", "Public Speaking", "MPT",
    "Science", "Life Skills", "Social Science", "Dance", "Library",
    "Art and Craft", "SP", "AI", "Music"
  ];
  const MONTHS = {Jan:"01",Feb:"02",Mar:"03",Apr:"04",May:"05",Jun:"06",Jul:"07",Aug:"08",Sep:"09",Oct:"10",Nov:"11",Dec:"12"};

  function toIsoDate(value) {
    const m = String(value || "").trim().match(/^(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})$/);
    if (!m || !MONTHS[m[2]]) return null;
    return `${m[3]}-${MONTHS[m[2]]}-${m[1].padStart(2, "0")}`;
  }

  function normaliseHeading(value) {
    return String(value || "").replace(/[：:]+$/, "").trim().toLowerCase();
  }

  function findSelectedTab() {
    const selectors = [
      "li.active a", "a.active", "button.active",
      ".nav-link.active", "[role='tab'][aria-selected='true']"
    ];
    const nodes = Array.from(document.querySelectorAll(selectors.join(",")));
    for (const node of nodes) {
      const text = (node.innerText || node.textContent || "").trim();
      if (/^today at classroom$/i.test(text)) return { kind: "aggregate", label: "Today at Classroom" };
      const subject = SUBJECTS.find(s => normaliseHeading(text) === s.toLowerCase());
      if (subject) return { kind: "subject", label: subject };
    }
    return null;
  }

  function parseTableRows(diary) {
    const entries = [];
    for (const row of Array.from(diary.querySelectorAll("table tr"))) {
      const cells = Array.from(row.querySelectorAll("th,td"))
        .map(c => (c.innerText || c.textContent || "").trim())
        .filter(Boolean);
      if (cells.length < 2) continue;
      if (/^date$/i.test(cells[0]) && /description/i.test(cells.slice(1).join(" "))) continue;
      const description = cells.slice(1).join(" | ").trim();
      if (description && !/^description$/i.test(description)) {
        entries.push({ description, source_entry_id: row.getAttribute("data-id") || row.id || "" });
      }
    }
    return entries;
  }

  // The "Today at Classroom" tab combines subjects in one card. Subject names
  // appear as standalone headings in the visible text. Split at those headings,
  // and do not import the general greeting/notice above the first subject.
  function parseAggregateDiary(diary) {
    const raw = (diary.innerText || diary.textContent || "");
    const lines = raw.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
    const groups = [];
    let active = null;
    let buffer = [];

    const flush = () => {
      if (active && buffer.length) {
        const description = buffer.join("\n").trim();
        if (description) {
          if (!groups.some(g => g.subject === active)) groups.push({ subject: active, entries: [] });
          groups.find(g => g.subject === active).entries.push({ description, source_entry_id: "" });
        }
      }
      buffer = [];
    };

    for (const line of lines) {
      const heading = SUBJECTS.find(s => normaliseHeading(line) === s.toLowerCase());
      if (heading) {
        flush();
        active = heading;
        continue;
      }
      if (active) buffer.push(line);
    }
    flush();
    return groups.filter(g => g.entries.length);
  }

  function explicitEmptyMessage(diary) {
    return /no diary entries are found|no diary entries found/i.test(diary.innerText || diary.textContent || "");
  }

  function readDiary() {
    const dateInput = document.querySelector("#txtDate");
    const diary = document.querySelector("#diaryDiv");
    if (!dateInput || !diary) throw new Error("Open VConnect → Classroom → Diary first.");

    const radio = document.querySelector("#rdbDairy");
    if (radio && !radio.checked) throw new Error("Select Diary, not Teaching Plan.");

    const diaryDate = toIsoDate(dateInput.value);
    if (!diaryDate) throw new Error("Choose a date in VConnect first.");

    const selected = findSelectedTab();
    if (!selected) throw new Error("I can't identify the selected Diary tab. Click Today at Classroom or an individual subject tab.");

    if (selected.kind === "aggregate") {
      const groups = parseAggregateDiary(diary);
      if (!groups.length) {
        if (explicitEmptyMessage(diary)) throw new Error("VConnect says there are no Diary entries for this date. Nothing needs syncing.");
        throw new Error("I couldn't find subject headings in the combined Diary. Nothing was sent; please keep the page on Today at Classroom and try again.");
      }
      return {
        diary_date: diaryDate,
        tab_label: selected.label,
        payloads: groups.map(g => ({ diary_date: diaryDate, subject: g.subject, entries: g.entries }))
      };
    }

    const rows = parseTableRows(diary);
    if (rows.length) {
      return {
        diary_date: diaryDate,
        tab_label: selected.label,
        payloads: [{ diary_date: diaryDate, subject: selected.label, entries: rows }]
      };
    }

    const text = (diary.innerText || diary.textContent || "").trim();
    if (explicitEmptyMessage(diary)) throw new Error(`VConnect says there are no Diary entries for ${selected.label} on this date.`);
    if (!text) throw new Error("The selected subject has no visible Diary text. Nothing was sent.");
    return {
      diary_date: diaryDate,
      tab_label: selected.label,
      payloads: [{ diary_date: diaryDate, subject: selected.label, entries: [{ description: text, source_entry_id: "" }] }]
    };
  }

  function setStatus(panel, message, isError = false) {
    const status = panel.querySelector("#sam-study-sync-status");
    status.textContent = message;
    status.style.color = isError ? "#b42318" : "#147a49";
  }

  function installPanel() {
    if (document.getElementById("sam-study-sync-panel")) return true;
    if (!document.querySelector("#txtDate") || !document.querySelector("#diaryDiv")) return false;

    const panel = document.createElement("section");
    panel.id = "sam-study-sync-panel";
    panel.style.cssText = "position:fixed;right:18px;bottom:18px;z-index:2147483647;width:310px;padding:14px;background:#fff;color:#20263a;border:1px solid #dfe3ed;border-radius:14px;box-shadow:0 8px 30px rgba(15,23,42,.18);font:13px/1.45 Arial,sans-serif";

    const title = document.createElement("strong");
    title.textContent = "SAM-STUDY · Diary Sync";
    title.style.cssText = "display:block;font-size:14px;margin-bottom:6px";

    const help = document.createElement("p");
    help.textContent = "Choose a date. Use Today at Classroom to sync all detected subjects, or choose one subject tab.";
    help.style.cssText = "margin:0 0 10px;color:#5b6478;font-size:12px";

    const button = document.createElement("button");
    button.type = "button";
    button.textContent = "Sync visible Diary";
    button.style.cssText = "width:100%;padding:10px;border:0;border-radius:9px;background:#6575e8;color:white;font-weight:700;cursor:pointer";

    const status = document.createElement("div");
    status.id = "sam-study-sync-status";
    status.setAttribute("role", "status");
    status.style.cssText = "margin-top:9px;font-size:11px;color:#64748b;overflow-wrap:anywhere";
    status.textContent = "Ready. Select a date and a Diary tab.";

    const close = document.createElement("button");
    close.type = "button";
    close.textContent = "×";
    close.title = "Close helper";
    close.style.cssText = "position:absolute;right:7px;top:5px;border:0;background:transparent;color:#687084;font-size:20px;cursor:pointer";
    close.addEventListener("click", () => panel.remove());

    button.addEventListener("click", () => {
      let result;
      try {
        result = readDiary();
      } catch (error) {
        setStatus(panel, error.message, true);
        return;
      }

      const entryCount = result.payloads.reduce((n, p) => n + p.entries.length, 0);
      button.disabled = true;
      button.textContent = "Syncing…";
      setStatus(panel, `Sending ${entryCount} entry/entries across ${result.payloads.length} subject(s) for ${result.diary_date}…`);

      chrome.runtime.sendMessage({ type: "SAM_STUDY_SYNC_DIARY", payloads: result.payloads }, response => {
        button.disabled = false;
        button.textContent = "Sync visible Diary";
        if (chrome.runtime.lastError) {
          setStatus(panel, chrome.runtime.lastError.message, true);
          return;
        }
        if (!response?.ok) {
          setStatus(panel, response?.error || "Sync failed.", true);
          return;
        }
        const parts = response.results || [];
        const totalSynced = parts.reduce((n, p) => n + (p.synced || 0), 0);
        const subjects = parts.map(p => p.subject).join(", ");
        setStatus(panel, `Synced ${totalSynced} item(s) for ${parts.length} subject(s): ${subjects}. Open SAM-STUDY to check.`);
      });
    });

    panel.append(close, title, help, button, status);
    document.body.appendChild(panel);
    return true;
  }

  if (!installPanel()) {
    const observer = new MutationObserver(() => {
      if (installPanel()) observer.disconnect();
    });
    observer.observe(document.documentElement, { childList: true, subtree: true });
    window.setTimeout(() => observer.disconnect(), 60000);
  }
})();
