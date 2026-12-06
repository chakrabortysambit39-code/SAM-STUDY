SAM-STUDY MyClassBoard Diary Sync — Parent-assisted Chrome helper

WHAT IT DOES
- Adds a Sync button to VConnect StudentERP pages when Classroom > Diary is open.
- Supports both the combined "Today at Classroom" tab and individual subject tabs.
- On the combined tab, it splits visible homework text at recognised subject headings (English, Hindi, Marathi, Mathematics, Science, etc.).
- Sends only visible date, subject labels and homework descriptions to SAM-STUDY after the parent/student presses Sync.
- Does not log in, store, request, or transmit the MyClassBoard password.
- Does not read marks, attendance, fees, messages, or unrelated portal pages.

BEFORE INSTALLING / UPDATING
- Ask a parent/guardian to supervise and confirm that transferring homework to the private study dashboard is permitted by school policy.
- Keep the SAM-STUDY sync token private.
- After replacing files in an existing unpacked extension folder, open chrome://extensions and press the Reload icon on the SAM-STUDY extension.

UPDATE THE HELPER
1. Download and extract the latest SAM-STUDY-MyClassBoard-Helper ZIP.
2. Open chrome://extensions.
3. Find SAM-STUDY MyClassBoard Diary Sync and click its Reload icon if the folder is the same; otherwise remove the old unpacked copy and Load unpacked from the new folder.
4. Refresh the VConnect Diary tab (Ctrl+R).

CONNECT IT
1. Sign into https://sam-study-sixp.onrender.com
2. Open /sync-setup from the Browser Sync link.
3. Copy the private sync token.
4. Click the extension icon, paste the token, and Save connection.

SYNC A DATE
1. Open VConnect → Classroom → Diary.
2. Choose a date and keep Diary selected (not Teaching Plan).
3. Leave "Today at Classroom" selected to sync all detected subjects at once, or click one subject tab to sync just that subject.
4. Press "Sync visible Diary" in the helper panel.
5. Check the status message; then open SAM-STUDY and select the same date.

IMPORTANT
- The helper scans the individual subject tabs sequentially, so it does not depend on guessing headings in the combined Classroom card. General announcements are not imported.\n- Auto-sync is triggered by date selection while the Diary page is open; it is not a cloud/background job.
- If the page uses subject names the parser does not recognise, it refuses to send instead of guessing.
- Attachments are not opened or downloaded.
- Only the selected date + subject is replaced by each sync.
- This is parent-supervised personal use and must follow school policy.
