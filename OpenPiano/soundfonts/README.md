# SoundFont assets for Windows builds

The Windows workflow includes a small default acoustic-grand piano SoundFont. If this folder contains no SF2 or SF3 file, the workflow downloads a pinned copy of DEFAULT.sf3 from the source repository documented in ATTRIBUTION.md, then verifies both its byte size and Git blob ID before packaging.

This default is a lightweight derived SF3 based on Salamander Grand Piano V3. Its published provenance describes 30 mono samples from one of the original instrument's 16 velocity layers. It keeps package size small, but it is not the full multi-velocity Salamander library.

You may place other SoundFonts here when their license permits redistribution. When at least one SF2 or SF3 file is already present, the workflow uses those files and does not download the fallback. The workflow also loads a SoundFont through the app's FluidSynth engine before building the Windows package.

Do not add the optional 400 MB Steinway D-274 file unless you have permission to redistribute it.

Users can also place their own compatible SoundFonts under %LOCALAPPDATA%\\OpenPiano\\soundfonts.
