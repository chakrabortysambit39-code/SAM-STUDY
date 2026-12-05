const tokenInput=document.getElementById("syncToken");
const status=document.getElementById("status");
chrome.storage.local.get(["syncToken"],({syncToken})=>{
  if(syncToken){tokenInput.value=syncToken;status.textContent="A sync token is saved on this browser.";status.style.color="#147a49";}
});
document.getElementById("save").addEventListener("click",async()=>{
  const syncToken=tokenInput.value.trim();
  if(syncToken.length<32){status.textContent="Token looks too short. Copy it from SAM-STUDY → Browser Sync.";status.style.color="#b42318";return;}
  await chrome.storage.local.set({syncToken});
  status.textContent="Connection saved. Open VConnect Diary and select a subject to sync.";
  status.style.color="#147a49";
});