# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

APP_DIR = Path(SPECPATH).resolve()
SOUNDFONTS_DIR = APP_DIR / "soundfonts"
ICON_PATH = APP_DIR / "icon.ico"
FLUIDSYNTH_DIR = APP_DIR / "third_party" / "fluidsynth" / "bin"

soundfont_files = sorted(
    list(SOUNDFONTS_DIR.glob("*.sf2")) + list(SOUNDFONTS_DIR.glob("*.sf3"))
)
if not soundfont_files:
    raise SystemExit(
        "No redistributable SoundFont found. Add licensed .sf2/.sf3 assets "
        "to OpenPiano/soundfonts before packaging."
    )

dll_files = sorted(FLUIDSYNTH_DIR.glob("*.dll"))
if not dll_files:
    raise SystemExit(
        "FluidSynth runtime DLLs are missing from OpenPiano/third_party/fluidsynth/bin."
    )

datas = [(str(path), "soundfonts") for path in soundfont_files]
for notice_name in ("ATTRIBUTION.md", "YDP-GrandPiano-20160804.txt"):
    notice_path = SOUNDFONTS_DIR / notice_name
    if notice_path.is_file():
        datas.append((str(notice_path), "soundfonts"))
if ICON_PATH.is_file():
    datas.append((str(ICON_PATH), "."))

binaries = [(str(path), "fluidsynth") for path in dll_files]
hiddenimports = ["fluidsynth", "mido", "rtmidi"]
hiddenimports += collect_submodules("mido")
hiddenimports += collect_submodules("rtmidi")

analysis = Analysis(
    [str(APP_DIR / "OpenPiano.py")],
    pathex=[str(APP_DIR)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name="OpenPiano-Waterfall",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON_PATH) if ICON_PATH.is_file() else None,
)
