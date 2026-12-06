# SoundFont assets for Windows builds

Place only SoundFont files that you are allowed to redistribute in this folder:

- `DEFAULT.sf3` or another compatible `.sf3`
- `GRAND PIANO.sf3` or another compatible `.sf2` / `.sf3`

The Windows packaging workflow includes every `.sf2` and `.sf3` file in this folder in the PyInstaller bundle. It intentionally skips packaging when this folder contains no SoundFont assets, rather than producing an application that appears to build successfully but has no bundled instrument.

The upstream OpenPiano source repository excludes its SoundFont binaries from Git. This fork does not silently copy or redistribute those files. Check the license and redistribution terms of each SoundFont before adding it here. Do not place the optional 400 MB Steinway D-274 file here unless you have permission to redistribute it.

Users can also place their own compatible SoundFonts under `%LOCALAPPDATA%\\OpenPiano\\soundfonts`.
