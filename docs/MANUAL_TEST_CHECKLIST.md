# Manual test checklist

Run through this before publishing a release. Automated tests cover the conversions
themselves; this list covers what a person has to look at.
Tick each box on a **clean Windows 10 or 11 PC** using the installed app.

## Starting up
- [ ] The app opens within a few seconds and shows the "Drop files here" area.
- [ ] The window icon and taskbar icon show the Frmt Cnvrtr logo.
- [ ] With Windows set to dark mode, the app opens dark; in light mode, light.
- [ ] View → Theme → Dark / Light / Follow Windows switches at once, and the choice is still
      there after closing and reopening the app.

## Adding files
- [ ] Dragging one file onto the window adds it ("1 file: …").
- [ ] Clicking the drop area opens a file picker that lists supported files.
- [ ] Dragging several files shows the batch list and the button says **Convert All**.
- [ ] Dragging a folder adds the supported files inside it.
- [ ] Dragging an unsupported file (e.g. .exe) shows a friendly message listing supported types.
- [ ] Selecting rows and pressing Delete (or right-click → Remove) removes them.
- [ ] File names with spaces, accents and non-Latin letters (e.g. `Résumé 中文.docx`) work.

## Converting
- [ ] "Convert to" lists only formats that make sense for the files added.
- [ ] The hint under it explains any limits (e.g. "a readable handout…").
- [ ] Converting one file shows a progress bar and ends with "Done!" and an **Open folder** button.
- [ ] Converting a batch shows a progress bar per file, ✓ / ⚠ / ✗ per row, and a summary.
- [ ] Pointing at a ⚠ or ✗ row shows the reason; double-clicking a ✓ row shows the file in Explorer.
- [ ] **Cancel** stops within a couple of seconds and leaves no half-written files.
- [ ] The window stays responsive (can be moved/resized) during a long conversion.
- [ ] Converting the same file twice creates "name (1).ext" — the first result is untouched.
- [ ] The original file is never changed.
- [ ] "This folder:" saves to the chosen folder, and the folder is remembered after restart.

## Options
- [ ] "More options" opens and shows only options relevant to the chosen conversion.
- [ ] JPEG quality 20 gives a visibly smaller, blurrier file than quality 95.
- [ ] PDF → images: Resolution 300 gives bigger images than 72; "Pages: 2" converts only page 2.
- [ ] Changed options are remembered; **Reset to defaults** restores them.

## Spot-check the results (open them in their normal apps)
- [ ] Word → PDF and PDF → Word open in Word / a PDF reader and look reasonable.
- [ ] Excel → CSV opens in Excel with accented letters shown correctly.
- [ ] CSV → Excel opens in Excel with numbers right-aligned (real numbers).
- [ ] PowerPoint → PDF opens and has one page per slide.
- [ ] A scanned PDF → text gives a clear "scanned pages / OCR" message, not an empty file.
- [ ] A password-protected PDF gives a clear message.

## Updates and About
- [ ] Help → Check for updates now says "latest version" (or "No versions published yet").
- [ ] With the internet off, Help → Check for updates now says it couldn't reach GitHub;
      starting the app offline shows no error at all.
- [ ] After publishing a newer release, starting an older version shows the "new version" notice;
      "See what's new" opens the release page in the browser; "Skip this version" hides it on
      the next start too.
- [ ] Unticking Help → Check for updates automatically is remembered after restart.
- [ ] Help → About shows the right version; License, Third-party notices and License files… open.

## Offline and privacy
- [ ] With Wi-Fi off / network cable unplugged, all conversions still work.
- [ ] An HTML file with online images converts with a note that online images were left out.
