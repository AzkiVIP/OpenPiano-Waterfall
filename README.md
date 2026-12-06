# OpenPiano Waterfall

**OpenPiano Waterfall** is a Windows piano application based on [OpenPiano by Justagwas](https://github.com/Justagwas/OpenPiano). This fork keeps the original computer-keyboard piano, mouse input, custom key mappings, instrument controls, and recording features, and adds a MIDI file player with a falling-note waterfall view.

[![Build](https://github.com/AzkiVIP/OpenPiano-Waterfall/actions/workflows/windows-build.yml/badge.svg)](https://github.com/AzkiVIP/OpenPiano-Waterfall/actions/workflows/windows-build.yml)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPL--3.0-blue.svg)](LICENSE)

## Added MIDI waterfall player

Open **MIDI Player** in the application's footer and select a `.mid` or `.midi` file.

- Falling-note waterfall synchronized to MIDI time.
- Piano keyboard strip highlights the notes being played.
- Play, pause, stop, and seek.
- Playback speed: 0.5×, 0.75×, 1×, 1.25×, 1.5×, and 2×.
- Notes are rendered using the currently selected OpenPiano SoundFont and audio engine.
- No physical MIDI controller is required. The regular laptop keyboard continues to work in the main piano window.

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

The repository includes a PyInstaller recipe and an Inno Setup installer script. The Windows GitHub Actions workflow fetches the official FreePats YDP Grand Piano SF2 when no SoundFont is supplied, verifies the archive SHA-256, preserves its CC BY 3.0 notices, and checks that the bundled FluidSynth engine can load and play it before packaging. The archive is about 36 MiB and the unpacked five-velocity-layer SF2 is about 113 MiB. See OpenPiano/soundfonts/README.md and OpenPiano/soundfonts/ATTRIBUTION.md.

You can also put your own compatible SF2 or SF3 files in OpenPiano/soundfonts/ when their licenses allow redistribution. When the folder already contains a SoundFont, the workflow uses your supplied asset instead of downloading the default.

After the assets are added, the workflow creates:

- `OpenPiano-Waterfall.exe` — portable Windows build.
- `OpenPianoWaterfallSetup.exe` — Inno Setup installer.

You can also run the workflow manually from **Actions → Windows build and tests → Run workflow**.

## Updates

The app checks this repository's [latest.json](latest.json) manifest and [GitHub Releases](https://github.com/AzkiVIP/OpenPiano-Waterfall/releases). Release builds publish the installer URL, SHA-256 hash, and file size to the manifest so setup-managed installations can validate update downloads before installation.

Standalone/portable builds can check for updates and open the release page, but in-app installer handoff is intended for setup-managed installations.

## Project and attribution

- Fork and releases: [AzkiVIP/OpenPiano-Waterfall](https://github.com/AzkiVIP/OpenPiano-Waterfall)
- Upstream project: [Justagwas/OpenPiano](https://github.com/Justagwas/OpenPiano)
- Upstream project page: [OpenPiano](https://www.justagwas.com/projects/openpiano)

This project is derived from OpenPiano. Original copyright notices and license terms are retained. The fork and its modifications are distributed under **GNU General Public License v3.0 or later**. See [LICENSE](LICENSE).

