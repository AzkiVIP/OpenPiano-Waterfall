# OpenPiano Waterfall

**OpenPiano Waterfall** is a Windows piano application based on [OpenPiano by Justagwas](https://github.com/Justagwas/OpenPiano). This fork keeps the original computer-keyboard piano, mouse input, custom key mappings, instrument controls, and recording features, and adds a MIDI file player with a falling-note waterfall view.

[![Build](https://github.com/AzkiVIP/OpenPiano-Waterfall/actions/workflows/windows-build.yml/badge.svg)](https://github.com/AzkiVIP/OpenPiano-Waterfall/actions/workflows/windows-build.yml)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPL--3.0-blue.svg)](LICENSE)

## Added MIDI waterfall player

Switch to **Effects**, choose **Open MIDI** in the centered bottom toolbar, and select a `.mid` or `.midi` file.

- Falling-note waterfall synchronized to MIDI time.
- Piano keyboard strip highlights the notes being played.
- Play/pause, stop, and playback speed from 0.5× to 2×.
- **Auto** plays the MIDI while the waterfall continues, even when you miss notes.
- **Practice** pauses each note or chord at the keyboard line until you play it. Choose **Any key** or **Exact notes**.
- Exact-note practice checks pitches, not how long you hold a key.
- MIDI files control pitch, timing, duration, and velocity only. MIDI program changes are ignored; the file does not replace your selected OpenPiano instrument.
- While a MIDI file is loaded, its waterfall is the only falling-note layer. The normal Effects waterfall is temporarily suppressed and returns when the MIDI file is unloaded.
- No physical MIDI controller is required. Your normal keyboard, mouse piano, and custom key bindings work as practice input.

### MIDI compatibility

The current player reads Standard MIDI Format type 0 and type 1 files. Tempo changes, note velocity, note durations, multiple tracks, and overlapping notes are handled by the parser. Type 2 MIDI files are not supported yet.

All tracks currently use the instrument selected in OpenPiano. MIDI program-change and other controller messages are not applied by this first player version.

## Run from source

Requirements:

- Windows 10 or later (primary target).
- Python 3.11 or later.
- Visual Studio C++ x64 build tools to compile the native audio helper.
- The Python packages listed in `OpenPiano/requirements.txt`.

```powershell
cd OpenPiano
py -3.11 -m pip install -r requirements.txt
py OpenPiano.py
```

## Build the Windows executable

The Windows GitHub Actions workflow builds a single portable executable. If no SoundFont is supplied, it downloads the FreePats YDP Grand Piano SF2 as a clearly named fallback instrument, verifies the archive SHA-256, preserves its CC BY 3.0 notices, and checks that FluidSynth can load and play it. The archive is about 36 MiB and the unpacked SF2 is about 113 MiB. It is not renamed to pretend it is OpenPiano's original Default bank. See OpenPiano/soundfonts/README.md and OpenPiano/soundfonts/ATTRIBUTION.md.

You can also put your own compatible SF2 or SF3 files in OpenPiano/soundfonts/ when their licenses allow redistribution. When the folder already contains a SoundFont, the workflow uses your supplied asset instead of downloading the YDP fallback.

After the assets are added, the workflow creates `OpenPiano-Waterfall.exe` — the portable Windows build. GitHub Actions wraps uploaded artifacts in a ZIP, but the ZIP contains only this executable.

You can also run the workflow manually from **Actions → Windows build and tests → Run workflow**. Enable **Create a GitHub Release and publish the EXE asset** to build a release for the current app version; the workflow attaches the `.exe` directly and updates the manifest used by in-app updates.

## Updates

The app checks this repository's [latest.json](latest.json) manifest. On supported portable installs, choose **Update now** to download the release EXE, verify its SHA-256 and file size, close OpenPiano, replace the running executable, and reopen the updated app. If the application folder is not writable or the manifest is incomplete, the app opens the release page for a manual download.

## Project and attribution

- Fork and releases: [AzkiVIP/OpenPiano-Waterfall](https://github.com/AzkiVIP/OpenPiano-Waterfall)
- Upstream project: [Justagwas/OpenPiano](https://github.com/Justagwas/OpenPiano)
- Upstream project page: [OpenPiano](https://www.justagwas.com/projects/openpiano)

This project is derived from OpenPiano. Original copyright notices and license terms are retained. The fork and its modifications are distributed under **GNU General Public License v3.0 or later**. See [LICENSE](LICENSE).

