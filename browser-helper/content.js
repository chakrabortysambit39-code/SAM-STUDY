(() => {
  "use strict";
  const SUBJECTS = ["English","Hindi","Marathi","Mathematics","Public Speaking","MPT","Science","Life Skills","Social Science","Dance","Library","Art and Craft","SP","AI","Music"];
  const MONTHS = {Jan:"01",Feb:"02",Mar:"03",Apr:"04",May:"05",Jun:"06",Jul:"07",Aug:"08",Sep:"09",Oct:"10",Nov:"11",Dec:"12"};
  function toIsoDate(value) {
    const m = String(value || "").trim().match(/^(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})$/);
    if (!m || !MONTHS[m[2]]) return null;
    return `${m[3]}-${MONTHS[m[2]]}-${m[1].padStart(2,"0")}`;
  }
  function activeSubject() {
    const nodes = Array.from(document.querySelectorAll("li.active a,a.active,button.active,.nav-link.active,[role='tab'][aria-selected='true']"));
    for (const node of nodes) {
      const text = (node.innerText || node.textContent || "").trim();
      const match = SUBJECTS.find(s => text === s || text.startsWith(s + "\n"));
      if (match) return match;
      if (text.toLowerCase().includes("today at classroom")) return "Today at Classroom";
    }
    return null;
  }
  function readDiary() {
    const dateInput = document.querySelector("#txtDate");
    const diary = document.querySelector("#diaryDiv");
    if (!dateInput || !diary) throw new Error("Open Classroom → Diary first.");
    const radio = document.querySelector("#rdbDairy");
    if (radio && !radio.checked) throw new Error("Select Diary, not Teaching Plan.");
    const diaryDate = toIsoDate(dateInput.value);
    if (!diaryDate) throw new Error("Choose a date in VConnect first.");
    const subject = activeSubject();
    if (!subject || subject === "Today at Classroom") {
      throw new Error("Select one subject tab first. This keeps homework under the correct subject.");
    }
    const pageText = (diary.innerText || diary.textContent || "").trim();
    const explicitlyEmpty = /no diary entries are found|no diary entries found/i.test(pageText);
    const entries = [];
    for (const row of Array.from(diary.querySelectorAll("table tr"))) {
      const cells = Array.from(row.querySelectorAll("th,td")).map(c => (c.innerText || c.textContent || "").trim()).filter(Boolean);
      if (cells.length < 2 || (/^date$/i.test(cells[0]) && /description/i.test(cells.slice(1).join(" ")))) continue;
      const description = cells.slice(1).join(" | ").trim();
      if (!description || /^description$/i.test(description)) continue;
      entries.push({description,source_entry_id:row.getAttribute("data-id") || row.id || ""});
    }
    if (!entries.length && !explicitlyEmpty) throw new Error("Could not identify diary rows. Nothing was sent.");
    return {diary_date:diaryDate,subject,entries,confirmed_empty:explicitlyEmpty && entries.length === 0};
  }
  function status(panel,message,error=false) {
    const el=panel.querySelector("#sam-study-sync-status");
    el.textContent=message; el.style.color=error ? "#b42318" : "#147a49";
  }
  function install() {
    if (document.getElementById("sam-study-sync-panel")) return true;
    if (!document.querySelector("#txtDate") || !document.querySelector("#diaryDiv")) return false;
    const panel=document.createElement("section"); panel.id="sam-study-sync-panel";
    panel.style.cssText="position:fixed;right:18px;bottom:18px;z-index:2147483647;width:290px;padding:14px;background:#fff;color:#20263a;border:1px solid #dfe3ed;border-radius:14px;box-shadow:0 8px 30px rgba(15,23,42,.18);font:13px/1.45 Arial,sans-serif";
    const title=document.createElement("strong"); title.textContent="SAM-STUDY · Diary Sync"; title.style.cssText="display:block;font-size:14px;margin-bottom:6px";
    const help=document.createElement("p"); help.textContent="Choose a date and a subject tab, then sync the visible diary."; help.style.cssText="margin:0 0 10px;color:#5b6478;font-size:12px";
    const button=document.createElement("button"); button.type="button"; button.textContent="Sync selected subject"; button.style.cssText="width:100%;padding:10px;border:0;border-radius:9px;background:#6575e8;color:white;font-weight:700;cursor:pointer";
    const stat=document.createElement("div"); stat.id="sam-study-sync-status"; stat.setAttribute("role","status"); stat.style.cssText="margin-top:9px;font-size:11px;color:#64748b;overflow-wrap:anywhere"; stat.textContent="Ready. Select a subject tab first.";
    const close=document.createElement("button"); close.type="button"; close.textContent="×"; close.title="Close helper"; close.style.cssText="position:absolute;right:7px;top:5px;border:0;background:transparent;color:#687084;font-size:20px;cursor:pointer"; close.addEventListener("click",()=>panel.remove());
    button.addEventListener("click",()=>{
      let payload; try {payload=readDiary();} catch(e){status(panel,e.message,true);return;}
      button.disabled=true; button.textContent="Syncing…";
      status(panel,`Sending ${payload.entries.length} entr${payload.entries.length===1?"y":"ies"} for ${payload.subject} · ${payload.diary_date}…`);
      chrome.runtime.sendMessage({type:"SAM_STUDY_SYNC_DIARY",payload},response=>{
        button.disabled=false; button.textContent="Sync selected subject";
        if(chrome.runtime.lastError){status(panel,chrome.runtime.lastError.message,true);return;}
        if(!response?.ok){status(panel,response?.error || "Sync failed.",true);return;}
        status(panel,`${response.result.message} ${response.result.synced} item(s) saved for ${response.result.subject}.`);
      });
    });
    panel.append(close,title,help,button,stat); document.body.appendChild(panel); return true;
  }
  if(!install()){
    const observer=new MutationObserver(()=>{if(install()) observer.disconnect();});
    observer.observe(document.documentElement,{childList:true,subtree:true});
    window.setTimeout(()=>observer.disconnect(),60000);
  }
})();