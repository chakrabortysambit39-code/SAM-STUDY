(() => {
  "use strict";

  const SUBJECTS = [
    "English", "Hindi", "Marathi", "Mathematics", "Public Speaking", "MPT",
    "Science", "Life Skills", "Social Science", "Dance", "Library",
    "Art and Craft", "SP", "AI", "Music"
  ];
  const MONTHS = {Jan:"01",Feb:"02",Mar:"03",Apr:"04",May:"05",Jun:"06",Jul:"07",Aug:"08",Sep:"09",Oct:"10",Nov:"11",Dec:"12"};
  let syncInProgress = false;
  let lastAutoDate = "";

  function toIsoDate(value) {
    const m = String(value || "").trim().match(/^(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})$/);
    if (!m || !MONTHS[m[2]]) return null;
    return `${m[3]}-${MONTHS[m[2]]}-${m[1].padStart(2, "0")}`;
  }
  function normaliseHeading(value) {
    return String(value || "").replace(/[：:]+$/, "").trim().toLowerCase();
  }
  function textOf(node) {
    return (node?.innerText || node?.textContent || "").trim();
  }
  function findSelectedTab() {
    const nodes = Array.from(document.querySelectorAll("li.active a,a.active,button.active,.nav-link.active,[role='tab'][aria-selected='true']"));
    for (const node of nodes) {
      const text = textOf(node);
      if (/^today at classroom$/i.test(text)) return {kind:"aggregate",label:"Today at Classroom"};
      const subject = SUBJECTS.find(s => normaliseHeading(text) === s.toLowerCase());
      if (subject) return {kind:"subject",label:subject};
    }
    return null;
  }
  function findTabNode(label) {
    const wanted = normaliseHeading(label);
    const candidates = Array.from(document.querySelectorAll("[onclick*='subjectdiarylist'],a,button,[role='tab'],li"));
    const found = candidates.find(node => normaliseHeading(textOf(node)) === wanted);
    if (!found) return null;
    if (found.matches("a,button,[onclick]")) return found;
    return found.querySelector("a,button,[onclick]") || found;
  }
  function parseTableRows(diary) {
    const entries = [];
    for (const row of Array.from(diary.querySelectorAll("table tr"))) {
      const cells = Array.from(row.querySelectorAll("th,td")).map(c => textOf(c)).filter(Boolean);
      if (cells.length < 2) continue;
      if (/^date$/i.test(cells[0]) && /description/i.test(cells.slice(1).join(" "))) continue;
      const description = cells.slice(1).join(" | ").trim();
      if (description && !/^description$/i.test(description)) {
        entries.push({description,source_entry_id:row.getAttribute("data-id") || row.id || ""});
      }
    }
    return entries;
  }
  function parseAggregateDiary(diary) {
    const lines = (diary.innerText || diary.textContent || "").split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
    const groups=[];
    let active=null,buffer=[];
    const flush=()=>{
      if(active && buffer.length) {
        const description=buffer.join("\n").trim();
        if(description) {
          if(!groups.some(g=>g.subject===active)) groups.push({subject:active,entries:[]});
          groups.find(g=>g.subject===active).entries.push({description,source_entry_id:""});
        }
      }
      buffer=[];
    };
    for(const line of lines) {
      const heading=SUBJECTS.find(s=>normaliseHeading(line)===s.toLowerCase());
      if(heading){flush();active=heading;continue;}
      if(active) buffer.push(line);
    }
    flush();
    return groups.filter(g=>g.entries.length);
  }
  function explicitEmptyMessage(diary) {
    return /no diary entries are found|no diary entries found/i.test(diary.innerText || diary.textContent || "");
  }
  function getCurrentDate() {
    const input=document.querySelector("#txtDate");
    const diaryDate=toIsoDate(input?.value);
    if(!diaryDate) throw new Error("Choose a date in VConnect first.");
    return diaryDate;
  }
  function makeCurrentTabPayloads() {
    const date=document.querySelector("#txtDate");
    const diary=document.querySelector("#diaryDiv");
    if(!date || !diary) throw new Error("Open VConnect → Classroom → Diary first.");
    const radio=document.querySelector("#rdbDairy");
    if(radio && !radio.checked) throw new Error("Select Diary, not Teaching Plan.");
    const diaryDate=getCurrentDate();
    const selected=findSelectedTab();
    if(!selected) throw new Error("I can't identify the selected Diary tab.");
    if(selected.kind==="aggregate") {
      const groups=parseAggregateDiary(diary);
      if(!groups.length) {
        if(explicitEmptyMessage(diary)) throw new Error("VConnect says there are no Diary entries for this date.");
        throw new Error("Couldn't identify subject headings in the combined Diary. Nothing was sent.");
      }
      return groups.map(g=>({diary_date:diaryDate,subject:g.subject,entries:g.entries}));
    }
    const rows=parseTableRows(diary);
    if(rows.length) return [{diary_date:diaryDate,subject:selected.label,entries:rows}];
    if(explicitEmptyMessage(diary)) return [{diary_date:diaryDate,subject:selected.label,entries:[],confirmed_empty:true}];
    const text=textOf(diary);
    if(!text) return [];
    return [{diary_date:diaryDate,subject:selected.label,entries:[{description:text,source_entry_id:""}]}];
  }
  function setStatus(panel,message,isError=false) {
    const el=panel.querySelector("#sam-study-sync-status");
    el.textContent=message;
    el.style.color=isError?"#b42318":"#147a49";
  }
  function waitForDiarySettled(diary, maxMs=5000) {
    return new Promise(resolve=>{
      let idleTimer;
      const finish=()=>{observer.disconnect();clearTimeout(idleTimer);clearTimeout(maxTimer);resolve();};
      const observer=new MutationObserver(()=>{
        clearTimeout(idleTimer);
        idleTimer=setTimeout(finish,500);
      });
      observer.observe(diary,{childList:true,subtree:true,characterData:true});
      idleTimer=setTimeout(finish,900);
      const maxTimer=setTimeout(finish,maxMs);
    });
  }
  async function clickSubjectAndRead(subject, diary, diaryDate, panel, index, total) {
    const tab=findTabNode(subject);
    if(!tab) return {skipped:true,subject,reason:"subject tab not found"};
    const current=findSelectedTab();
    if(!current || current.label!==subject) {
      setStatus(panel,`Reading ${subject} (${index}/${total})…`);
      tab.click();
      await waitForDiarySettled(diary);
    }
    if(getCurrentDate()!==diaryDate) throw new Error("The selected date changed during auto-sync. Please start again.");
    const rows=parseTableRows(diary);
    if(rows.length) return {diary_date:diaryDate,subject,entries:rows};
    if(explicitEmptyMessage(diary)) return {diary_date:diaryDate,subject,entries:[],confirmed_empty:true};
    const text=textOf(diary);
    if(text) return {diary_date:diaryDate,subject,entries:[{description:text,source_entry_id:""}]};
    return {skipped:true,subject,reason:"no readable diary rows"};
  }
  function sendPayloads(payloads) {
    return new Promise(resolve=>{
      chrome.runtime.sendMessage({type:"SAM_STUDY_SYNC_DIARY",payloads},response=>{
        if(chrome.runtime.lastError){resolve({ok:false,error:chrome.runtime.lastError.message});return;}
        resolve(response || {ok:false,error:"No response from the helper service worker."});
      });
    });
  }
  async function syncAllSubjects(panel, button) {
    if(syncInProgress) return;
    syncInProgress=true;
    button.disabled=true;
    button.textContent="Scanning subjects…";
    const originalTab=findSelectedTab();
    const originalDate=getCurrentDate();
    const diary=document.querySelector("#diaryDiv");
    const payloads=[],skipped=[];
    try {
      const tabs=SUBJECTS.filter(subject=>!!findTabNode(subject));
      if(!tabs.length) throw new Error("I couldn't find the subject tabs on this Diary page.");
      for(let i=0;i<tabs.length;i++) {
        const result=await clickSubjectAndRead(tabs[i],diary,originalDate,panel,i+1,tabs.length);
        if(result?.skipped) skipped.push(result.subject);
        else payloads.push(result);
      }
      if(originalTab?.kind==="aggregate") {
        const allTab=findTabNode("Today at Classroom");
        if(allTab){allTab.click();await waitForDiarySettled(diary,2500);}
      } else if(originalTab?.kind==="subject") {
        const tab=findTabNode(originalTab.label);
        if(tab){tab.click();await waitForDiarySettled(diary,2500);}
      }
      if(!payloads.length) throw new Error("No readable subject entries were found. Nothing was sent.");
      button.textContent="Sending to SAM-STUDY…";
      const response=await sendPayloads(payloads);
      if(!response?.ok) throw new Error(response?.error || "The transfer failed.");
      const results=response.results || [];
      const totalSynced=results.reduce((n,r)=>n+(r.synced||0),0);
      const completed=results.map(r=>r.subject).join(", ");
      const suffix=skipped.length? ` Skipped: ${skipped.join(", ")}.`:"";
      setStatus(panel,`Auto-sync complete for ${originalDate}: ${totalSynced} homework item(s) across ${results.length} subjects. ${completed}.${suffix}`);
      lastAutoDate=originalDate;
    } catch(error) {
      setStatus(panel,error.message || "Auto-sync failed.",true);
    } finally {
      syncInProgress=false;
      button.disabled=false;
      button.textContent="Sync all subjects now";
    }
  }
  async function syncCurrentTab(panel,button) {
    if(syncInProgress) return;
    syncInProgress=true;button.disabled=true;button.textContent="Syncing…";
    try {
      const payloads=makeCurrentTabPayloads();
      if(!payloads.length) throw new Error("No readable diary entries found.");
      const response=await sendPayloads(payloads);
      if(!response?.ok) throw new Error(response?.error || "Sync failed.");
      const results=response.results||[];
      const total=results.reduce((n,r)=>n+(r.synced||0),0);
      setStatus(panel,`Synced ${total} item(s) from ${results.length} subject(s). Open SAM-STUDY to check.`);
    } catch(error) {
      setStatus(panel,error.message || "Sync failed.",true);
    } finally {
      syncInProgress=false;button.disabled=false;button.textContent="Sync current tab";
    }
  }
  function installPanel() {
    if(document.getElementById("sam-study-sync-panel")) return true;
    if(!document.querySelector("#txtDate") || !document.querySelector("#diaryDiv")) return false;
    const panel=document.createElement("section");
    panel.id="sam-study-sync-panel";
    panel.style.cssText="position:fixed;right:18px;bottom:18px;z-index:2147483647;width:320px;padding:14px;background:#fff;color:#20263a;border:1px solid #dfe3ed;border-radius:14px;box-shadow:0 8px 30px rgba(15,23,42,.18);font:13px/1.45 Arial,sans-serif";
    const title=document.createElement("strong");title.textContent="SAM-STUDY · Diary Sync";title.style.cssText="display:block;font-size:14px;margin-bottom:6px";
    const help=document.createElement("p");help.textContent="Choose a date. Sync all subjects at once, or sync only the selected tab.";help.style.cssText="margin:0 0 9px;color:#5b6478;font-size:12px";
    const autoLabel=document.createElement("label");autoLabel.style.cssText="display:flex;gap:7px;align-items:center;font-size:11px;margin:0 0 9px;color:#39445b";
    const autoCheck=document.createElement("input");autoCheck.type="checkbox";autoCheck.id="sam-study-auto-on-date";
    autoLabel.append(autoCheck,document.createTextNode(" Auto-sync all subjects when I choose a date"));
    const allButton=document.createElement("button");allButton.type="button";allButton.textContent="Sync all subjects now";allButton.style.cssText="width:100%;padding:10px;border:0;border-radius:9px;background:#6575e8;color:white;font-weight:700;cursor:pointer";
    const currentButton=document.createElement("button");currentButton.type="button";currentButton.textContent="Sync current tab";currentButton.style.cssText="width:100%;padding:8px;margin-top:7px;border:1px solid #d7dced;border-radius:9px;background:#fff;color:#4c5a78;font-weight:700;cursor:pointer";
    const status=document.createElement("div");status.id="sam-study-sync-status";status.setAttribute("role","status");status.style.cssText="margin-top:9px;font-size:11px;color:#64748b;overflow-wrap:anywhere";status.textContent="Ready. Select a date and choose an auto-sync option.";
    const close=document.createElement("button");close.type="button";close.textContent="×";close.title="Close helper";close.style.cssText="position:absolute;right:7px;top:5px;border:0;background:transparent;color:#687084;font-size:20px;cursor:pointer";close.addEventListener("click",()=>panel.remove());
    allButton.addEventListener("click",()=>syncAllSubjects(panel,allButton));
    currentButton.addEventListener("click",()=>syncCurrentTab(panel,currentButton));
    autoCheck.addEventListener("change",async()=>{
      await chrome.storage.local.set({autoSyncOnDate: autoCheck.checked});
      if(autoCheck.checked) {
        setStatus(panel,"Auto-sync enabled. Scanning the currently selected date…");
        await syncAllSubjects(panel,allButton);
      } else {
        setStatus(panel,"Auto-sync disabled. You can still sync manually.");
      }
    });
    panel.append(close,title,help,autoLabel,allButton,currentButton,status);
    document.body.appendChild(panel);
    chrome.storage.local.get(["autoSyncOnDate"],({autoSyncOnDate})=>{
      autoCheck.checked=autoSyncOnDate===true;
      if(autoCheck.checked) setTimeout(()=>syncAllSubjects(panel,allButton),1200);
    });
    const dateChanged=()=>{
      chrome.storage.local.get(["autoSyncOnDate"],({autoSyncOnDate})=>{
        if(autoSyncOnDate===true) setTimeout(()=>{
          const current=getCurrentDate();
          if(current!==lastAutoDate) syncAllSubjects(panel,allButton);
        },1100);
      });
    };
    document.addEventListener("change",event=>{if(event.target?.id==="txtDate")dateChanged();},true);
    document.addEventListener("changeDate",event=>{if(event.target?.id==="txtDate")dateChanged();},true);
    return true;
  }
  if(!installPanel()) {
    const observer=new MutationObserver(()=>{if(installPanel())observer.disconnect();});
    observer.observe(document.documentElement,{childList:true,subtree:true});
    window.setTimeout(()=>observer.disconnect(),60000);
  }
})();
