SAM-STUDY MyClassBoard Diary Sync — Parent-assisted Chrome helper

WHAT IT DOES
- Adds a Sync button to VConnect StudentERP pages when Classroom > Diary is open.
- Reads only the visible Diary table for the selected date and active subject tab.
- Sends those visible homework descriptions to SAM-STUDY only when the student/parent presses Sync.
- Does not log in, store, request, or transmit the MyClassBoard password.
- Does not read marks, attendance, fees, messages, or unrelated portal pages.

BEFORE INSTALLING
- Ask a parent/guardian to supervise and confirm that transferring homework to the private study dashboard is permitted by school policy.
- Keep the SAM-STUDY sync token private. It permits diary imports.

INSTALL IN CHROME
1. Unzip the helper folder.
2. Open chrome://extensions
3. Turn on Developer mode.
4. Click Load unpacked.
5. Select the unzipped browser-helper folder (the folder containing manifest.json).

CONNECT IT
1. Sign into https://sam-study-sixp.onrender.com
2. Open /sync-setup from the Browser Sync link.
3. Copy the private sync token.
4. Click the extension icon, paste the token, and Save connection.

SYNC A DATE
1. Open VConnect → Classroom → Diary.
2. Choose a date in the portal calendar and keep Diary selected (not Teaching Plan).
3. Click one individual subject tab such as Mathematics or Science.
4. Press Sync selected subject in the button added at the lower-right of the Diary page.
5. Repeat for other subject tabs for that date.
6. Open SAM-STUDY and choose the same date in MyClassBoard Diary.

IMPORTANT
- The aggregate Today at Classroom tab is intentionally not synced because its rows may not identify subject; select individual subjects.
- Only the selected date + subject is replaced by each sync.
- Only date, subject, visible description and an optional row identifier are sent.
- Attachments are not opened or downloaded.
- Revoke access by changing SCHOOL_SYNC_TOKEN in Render and redeploying.
- This is for parent-supervised personal use and must follow school policy.
