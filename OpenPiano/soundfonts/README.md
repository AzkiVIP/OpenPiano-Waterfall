# SoundFont assets for Windows builds

When this folder contains no SF2 or SF3 file, the Windows workflow downloads the official FreePats YDP Grand Piano archive, verifies its pinned SHA-256, and extracts DEFAULT.sf2. The source/archive and attribution are documented in ATTRIBUTION.md; the original YDP license notice is also copied into this folder and bundled with the app.

The YDP Grand Piano is a Yamaha Disklavier Pro grand-piano SoundFont with 121 samples and five velocity layers. The download archive is about 36 MiB and the unpacked SF2 is about 113 MiB. It is larger than a minimal piano patch, but it provides a more expressive grand-piano baseline.

You may place other compatible SoundFonts here when their license permits redistribution. When at least one SF2 or SF3 file is already present, the workflow uses those files and does not download the default. The workflow also loads a SoundFont through the app's FluidSynth engine before building the Windows package.

Do not add the optional 400 MB Steinway D-274 file unless you have permission to redistribute it.

Users can also place their own compatible SoundFonts under %LOCALAPPDATA%\\OpenPiano\\soundfonts.
