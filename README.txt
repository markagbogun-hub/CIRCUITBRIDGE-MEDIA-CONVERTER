CircuitBridge Media Converter v7.8.2
==================================

A Windows desktop source project (Python/Tkinter + FFmpeg) for converting video/audio
files to MP3, WAV, AAC, FLAC, M4A, OGG and Opus - with trim, speed, effects, tagging,
cover art, waveform, batch conversion and merging.

GitHub one-click build (no Python, FFmpeg or Inno Setup needed on your PC)
- Double-click PUSH_TO_GITHUB.bat once to upload this folder to a new empty GitHub repository.
- On GitHub open: Actions > "Build Windows installer" > Run workflow. It runs the tests, bundles FFmpeg (tick
  or untick the option), builds the app, the portable ZIP and the Setup installer, and adds SHA-256 checksums.
- Download the files from the finished run (Artifacts). Tick "publish_release" to also create a GitHub Release.
- Pushing a tag such as v7.8.2 builds and publishes a Release automatically (the tag must match VERSION in cb_core.py).
- The bundled FFmpeg is a GPL build from gyan.dev: check the licence before you redistribute.
- BUILD_PC.bat still works for building on your own PC.

What's new in v7.8.2 - Add link works with YouTube today
- YouTube now needs a small free helper called Deno next to yt-dlp (since late 2025 yt-dlp needs an external
  JavaScript runtime; without it YouTube can answer "video not available" for perfectly fine videos).
  Installing yt-dlp from the app now installs Deno too (winget install DenoLand.Deno), and a YouTube link
  offers to install Deno if it is missing. The app passes the Deno it found to yt-dlp, so it works right after
  installing, without restarting.
- "Audio only" is now ticked by default in Add link: every format this app makes is audio, so downloading the
  video as well only wastes time and data.
- Clearer messages for the usual YouTube failures (bot check, "not available", HTTP 403): update yt-dlp
  (winget upgrade yt-dlp.yt-dlp) and install Deno. Duplicate message rules were removed.
- Fixed: the version number on the EXE's Properties tab said 7.4.0.0. A test now checks that every place that
  shows a version agrees.
- Fixed: two test groups had the same name, so one group never ran. Both run now (94 tests).
- Not testable here (no internet, no Windows): the real winget installs and a real YouTube download. Please try
  Add link with a YouTube link and report the exact message if it fails. If you get "not available", run
  winget upgrade yt-dlp.yt-dlp in Command Prompt and try again.

PayPal donations (home page)
- A "Donate" button now sits in the blue header, left of Settings. It opens your PayPal page in the browser.
- It is already set to your PayPal email. To change it, edit DONATE_PAYPAL near the top of cb_core.py
  (a PayPal.me link or an email address both work).

What's new in v7.8.1 - cleaner home screen (fewer lines)
- The three step cards no longer have outlines: the white card on the soft background does the separating.
- The divider line above the Convert bar is gone (spacing instead).
- The empty file list shows only the friendly "drag files here" hint: no column headings, no scroll bar.
  Headings appear once files are added, and the scroll bar only when the list is longer than the window.
- Text boxes and drop-downs have one thin outline instead of a double edge; list headings have no dividers.
- Layout could not be viewed here (no screen): please send a screenshot and I will fine-tune spacing and colours.

What's new in v7.8.0 - convert from YouTube and other websites
- New "Add link" button next to Add Files / Add Folder. Paste one or more links (YouTube, Vimeo, Facebook,
  TikTok, X, SoundCloud and about a thousand other sites), optionally tick "Audio only", and press Download.
  The download appears in the file list and converts like any other file (trim, speed, tags, all formats).
- Downloads are saved in Music\CircuitBridge Downloads. A single video from a link is taken, never a whole playlist.
- It uses the free open-source helper yt-dlp. If it is missing, the app offers to install it with winget,
  or you can put yt-dlp.exe next to the program. Keep it updated (winget upgrade yt-dlp) because sites change.
- Plain-English messages for private, removed, region-blocked or unsupported links.
- Only download content you own or have permission to use; the site's terms may forbid downloads.
- 5 new automated tests (a fake yt-dlp is used, no internet). The real download could not be tried here
  (no internet, no Windows): please test with a YouTube link and report any message you get.

What's new in v7.7.2 - fits small screens (from a photo of the app running on a laptop)
- The window used to be bigger than the screen: the right side (Settings, Clear all) was cut off, step 3
  was squeezed out and the status line sat under the taskbar. Now the window is sized to the screen,
  centred, and kept clear of the taskbar. The Settings window is kept on screen too.
- Steps 2 ("What do you need?") and 3 ("Where should the new files go?") sit side by side, which saves a
  whole row of height. The header is a little shorter.
- If the screen is still too small for everything, the middle part scrolls (scroll bar or mouse wheel)
  while the Convert / Play / Pause / Stop bar stays pinned at the bottom.
- 77 automated tests. Layout could only be checked with measurements (no screen here); please send another
  photo or screenshot after trying it.

What's new in v7.7.1 - upgrades
- Run the new Setup over an older install: it upgrades in place (same folder, same shortcuts, same
  choices you made last time). Your settings and window size are kept (they are stored in
  %APPDATA%\CircuitBridgeMediaConverter, not in the program folder).
- If the app is running, Setup closes it first. Leftover program files from the previous build are
  cleared so old and new libraries never mix.
- A copy of v7.0 (or older) is removed automatically, so you do not end up with two entries in
  "Installed apps".
- Setup asks before replacing a newer version with an older one.
- The portable ZIP is upgraded by extracting it over the old folder (or into a new one).
- Not testable without Windows: these Setup steps were checked statically only. Please upgrade once
  from an older install and tell me if anything is left behind.

What's new in v7.7 - premium look
- Header with a deep-blue gradient, a "CB" logo tile, the app name and tagline, and the Settings button.
- Numbered round badges on the three step cards, roomier cards and spacing, semibold headings.
- File list with subtle alternating row shading (status colours kept) and a friendly empty state with
  a music-note icon; clicking it opens Add Files, and dropping files on it works.
- A thin divider above the pinned action bar. Refined light and dark colour palettes.
- 68 automated tests. The look was checked as a colour mock only (no screen here); please check it on
  Windows and send a screenshot if anything looks off.

What's new in v7.6 - action buttons always on screen
- A bar at the bottom of the window is always visible (it can no longer be pushed off the screen) and
  shows only the buttons that make sense at that moment:
    * nothing added yet ........ Convert (greyed out)
    * files in the list ......... Convert  +  Play preview
    * while listening ........... Convert  +  Pause / Resume  +  Stop
    * while converting .......... Cancel
  The progress bar, the time-left text, the "All done!" banner and the status line live in the same bar.
- Pause works by freezing the player (ffplay) and Resume unfreezes it; Stop always ends it, also when paused.
  The buttons switch back by themselves when a preview finishes.
- 63 automated tests (including a real freeze/unfreeze of a process). Pause on Windows uses the system
  call NtSuspendProcess, which could not be tried by the author; please test Play, Pause, Resume and Stop.

What's new in v7.5 - rounded buttons
- The main buttons (Settings, Add Files, Add Folder, Change, Open folder, Convert, Cancel, the "All done"
  banner buttons and Done) are now rounded, with hover, pressed, disabled and keyboard-focus looks, in
  both the light and dark themes. They are drawn by the app itself, so no extra package is needed.
- Not rounded (still the standard Windows-style look): the small text links (More, Remove, Clear all),
  the buttons and fields inside the Settings tabs, and the cards. Tk cannot anti-alias canvas shapes, so
  corners are slightly less smooth than in a web page.
- 59 automated tests. The rounded drawing could only be tested headless (no screen); please check
  the look on Windows and report anything off.

What's new in v7.4.1 - fixes for real screens
- The window now measures its content and fits it: on small laptop screens (e.g. 1366x768) the Convert
  button and status line are no longer pushed off the bottom. The file list shrinks first.
- Dropping files onto the empty list works again (the "drag files here" hint used to swallow drops),
  and clicking the hint opens the Add Files dialog.
- 54 automated tests.

What's new in v7.4 - clearer problems, nicer Windows integration
- Plain-English failure reasons next to each file ("The disk is full", "Windows would not let the app
  save there - choose another folder", "The file looks damaged or incomplete", ...). Full technical
  details are still in Settings > Activity log.
- The window remembers its size between runs.
- Optional installer task: right-click an audio/video file > "Convert with CircuitBridge". Windows opens
  one window per file this way; for many files at once use Send to (also optional in the installer).
- 52 automated tests. The installer's right-click entries could not be tried by the author (no Windows).

What's new in v7.3 - friendlier finish, fewer setup steps
- "All done!" banner after a successful run, with "Show files" (opens the output folder) and
  "Convert more" (clears the list for the next batch).
- Time remaining: the status line shows the percentage and an estimate such as "about 2 min left".
- Hover tips on the main buttons.
- Files can be passed to the program: drag files onto the EXE or its shortcut, or use the optional
  "Send to" entry the installer can add (right-click a file > Send to > CircuitBridge Media Converter).
- BUILD_PC.bat can now download a ready-made FFmpeg (gyan.dev "essentials" build) and bundle it, so end
  users never see an "FFmpeg not found" message. It asks first; check the licence (GPL) before you
  redistribute. Without a bundled FFmpeg the app still offers to install it automatically.
- 48 automated tests. The new build-script download and the installer "Send to" task could not be run
  by the author (no Windows); please try them and report anything that fails.

What's new in v7.2 - a simpler, more polished window
- The main screen is now three plain steps: 1 Add your files, 2 What do you need?, 3 Where should the
  new files go? - then one big Convert button. Nothing else is in the way.
- "What do you need?" replaces technical choices (bitrate, sample rate...) with plain options such as
  "MP3 - plays everywhere (recommended)", "Voice or podcast", "Audiobook" or "Perfect quality (FLAC)".
  It stays in step with the detailed settings and shows "Custom" if you change those yourself.
- All advanced controls moved into the Settings button (top right): Quality, Saving, Trim & Effects
  (with the waveform), Song info, General (dark theme, FFmpeg) and Activity log.
- Less-used list actions (join files, move up/down, listen, save/open a list of files) are under "More".
- Premium look: header band, white cards, modern blue accent, roomier file list that shows file names
  (not long paths), a hint when the list is empty, light and dark themes, crisp text on high-DPI screens.
- The Convert button says what it will do ("Convert all files" / "Convert 2 selected files").
- Friendlier wording in messages. 42 automated tests.
- Note: this layout was tested headless (logic and conversions). The real Tk window has not been run on
  Windows by the author, so please report anything that looks off.

What's new in v7.1
- "FFmpeg not found" is no longer a dead end. If ffmpeg/ffprobe/ffplay cannot be found the app
  offers: install FFmpeg automatically (winget), or pick the folder that already has it (remembered
  for next time). It also finds FFmpeg in the usual install folders and via the Windows registry PATH,
  so an install made while the app was open works without restarting anything.
- Lengths that showed "-" because ffprobe was missing are re-read as soon as FFmpeg is available.
- Fixed: in the built (windowed) EXE, FFmpeg/ffprobe/ffplay were started without a stdin handle, which
  can fail on Windows with "The handle is invalid". They now always get an explicit stdin.
- Fixed: converting a tagged file dropped its own embedded cover art (also when trimming). It is kept now.
- Fixed: embedded cover art was counted as a video stream.
- Fixed: "Normalize loudness" forced 44.1 kHz on every file; it now keeps the source's sample rate.
- Fixed: FFmpeg pipes were never closed, so long batches slowly leaked file handles.
- New one-click BUILD_PC.bat (checks Python, runs tests, builds the EXE, a portable ZIP and the
  installer) with app icon and Windows version info. 27 automated tests.

What's new in v7.0
- Per-file trim: select files, set Start/End (type them or drag on the waveform), then click
  "Apply Start/End to selected files" on the Trim & Effects tab. The range shows in a "File trim"
  column and overrides the global Start/End for that file in conversions, merges and preview.
  "Clear file trims" removes them.
- Save Queue / Load Queue (.cbqueue): saves the file list order, each file's trim and your main
  settings (format, bitrate, effects, crossfade...) so a batch can be resumed or repeated later.
  Files that have moved are reported in the Log and skipped.
- Merge crossfade (0-30 s): smooth transitions between merged clips. Each clip must be at least
  twice as long as the crossfade. Per-file trims are applied before joining.

Earlier: v6.0
- Interactive waveform trimming (drag markers), parallel jobs (1-4).

v6.0 details
- Interactive waveform: generate it, then drag on it to set Start/End. Drag either marker to
  fine-tune, click to move Start, double-click to clear. Typing in the Start/End boxes moves
  the markers too, and the selected length is shown under the waveform.
- Parallel jobs (1-4) on the Output tab for faster batch conversion on multi-core PCs.
  Output names are reserved up front, so same-named files from different folders never collide.
- Waveform no longer needs Pillow (it is drawn straight from the PNG).

Earlier: v5.0
- Real progress per file and overall; Cancel now stops FFmpeg immediately and removes partial files.
- Re-orderable file list (Up/Down) with length, size, type and per-file status. Merge follows list order.
- Drag & drop files/folders into the list (needs tkinterdnd2; the app works without it).
- Presets: Music 320k/192k/VBR, Podcast/Voice, Audiobook, Opus, FLAC, WAV.
- New formats: OGG (Vorbis) and Opus. MP3 VBR (V0/V2). Sample-rate and mono/stereo options.
- Audio tools: volume (dB), loudness normalisation (-16 LUFS), fade in / fade out.
- Metadata tab: title, artist, album, year, genre, track, comment, cover art (MP3/M4A/FLAC;
  covers are downscaled to 1000 px), keep-source-tags and filename-as-title options.
- Settings are remembered between runs (%APPDATA%\CircuitBridgeMediaConverter\settings.json).
- Option to save next to each source file, and to open the folder when finished.
- Files with no audio stream are detected and skipped with a clear message.
- Log tab with full FFmpeg error text; waveform shown in-app and saved on demand.
- Preview honours trim, speed and volume; Stop preview button.
- Estimated output size updates live and accounts for trim, speed, channels and sample rate.
- No console-window flashes in the built EXE; drives are probed in the background (no UI freezes).

Fixes from v4
- Trim End was wrong whenever speed was not 1.0; trim now applies to the source timeline.
- Speed values outside 0.5-2.0 failed; speeds from 0.25x to 4x now work (filters are chained).
- Speed keeps pitch (v4 notes incorrectly said it changed pitch).
- Merge now cleans its temporary files (even on error/cancel), supports cancel, and applies
  trim/effects/cover/tags to the merged result.
- Waveform no longer writes a PNG beside your source files (it uses a temp file).
- Invalid inputs (bad times, speed, volume, fades) give clear messages before work starts.
- MP3 tags use ID3v2.3 for best compatibility with Windows Explorer and media players.

Requirements
- Windows 10/11 (64-bit recommended), Python 3.10+ (not needed for the built EXE)
- FFmpeg with ffmpeg.exe, ffprobe.exe and ffplay.exe. If it is missing the app offers to install it
  (winget install -e --id Gyan.FFmpeg), or put the three .exe files in an "ffmpeg" folder beside the
  app, or use "NO - pick its folder" in the dialog.
- Optional: tkinterdnd2 for drag & drop:  py -m pip install -r requirements.txt

Quick start
1. Double-click run_windows.bat.   2. If asked about FFmpeg, choose YES to install it automatically.

Build for PC (one click)
Double-click BUILD_PC.bat. It checks Python (offers to install it with winget), runs the self-tests,
optionally bundles FFmpeg, builds the EXE (PyInstaller), a portable ZIP and - when Inno Setup 6.3+ is
installed - a Setup installer, all in the "release" folder:
   release\CircuitBridge_Media_Converter_v7.7.2_portable.zip
   release\CircuitBridge_Media_Converter_Setup_v7.7.2.exe   (needs Inno Setup: winget install -e --id JRSoftware.InnoSetup)
   dist\CircuitBridgeMediaConverter\CircuitBridgeMediaConverter.exe
To bundle FFmpeg put ffmpeg.exe, ffprobe.exe, ffplay.exe in a folder named "ffmpeg" next to BUILD_PC.bat
(or answer Y when asked). Check the licence of the FFmpeg build you redistribute.

Notes
- Waveform trimming works on the original file's timeline (same as the Start/End boxes).
- Conversion logic is in cb_core.py (no GUI dependencies); media_converter.py is the window.
- The conversion/merge/cancel logic and the window's logic were tested against a real FFmpeg on Linux
  (with a stand-in for Tkinter); the real Tk window, the Windows EXE and the installer have not been run.
- Merge re-encodes sources to a temporary 44.1 kHz stereo WAV, then encodes once, so allow
  temporary disk space (about 10 MB per minute of audio) beside the output file.
- Output size is an estimate; WAV/FLAC sizes differ from bitrate-based estimates.
