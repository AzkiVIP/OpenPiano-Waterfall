# SoundFont assets for Windows builds

When this folder contains no SF2 or SF3 file, the Windows workflow downloads the official FreePats YDP Grand Piano archive, verifies its pinned SHA-256, and extracts it as `YDP-GrandPiano.sf2`. It is a separately named fallback instrument, not a replacement or impersonation of OpenPiano's original `Default` bank.

The YDP Grand Piano is a Yamaha Disklavier Pro grand-piano SoundFont with 121 samples and five velocity layers. The download archive is about 36 MiB and the unpacked SF2 is about 113 MiB. The source/archive and attribution are documented in ATTRIBUTION.md; the original YDP license notice is also copied into this folder and bundled with the app.

You may place other compatible SoundFonts here when their license permits redistribution. When at least one SF2 or SF3 file is already present, the workflow uses those files and does not download the YDP fallback. The workflow also loads a SoundFont through the app's FluidSynth engine before building the Windows package.

The MIDI parser ignores MIDI Program Change messages. MIDI files provide note pitches, timing, durations, and velocities; playback audio uses the instrument currently selected in OpenPiano. On a clean build where this YDP fallback is the only bundled bank, it may be selected as the startup fallback until the user selects another installed SoundFont.

Do not add the optional 400 MB Steinway D-274 file unless you have permission to redistribute it.

Users can also place their own compatible SoundFonts under %LOCALAPPDATA%\\OpenPiano\\soundfonts.
