from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = ROOT / "OpenPiano"
sys.path.insert(0, str(APP_ROOT))


def _select_soundfont() -> Path:
    if len(sys.argv) > 1:
        candidate = Path(sys.argv[1]).expanduser().resolve()
        if not candidate.is_file():
            raise FileNotFoundError(f"SoundFont does not exist: {candidate}")
        return candidate

    soundfont_dir = APP_ROOT / "soundfonts"
    candidates = sorted(
        (
            path for path in soundfont_dir.iterdir()
            if path.is_file() and path.suffix.lower() in {".sf2", ".sf3"}
        ),
        key=lambda path: (path.name.lower() != "default.sf3", path.name.lower()),
    )
    if not candidates:
        raise FileNotFoundError(f"No SF2/SF3 SoundFont found in {soundfont_dir}")
    return candidates[0]


def main() -> None:
    from openpiano.core.audio_engine import FluidSynthAudioEngine

    soundfont_path = _select_soundfont()
    engine = FluidSynthAudioEngine(start_output=False)
    try:
        engine.set_instrument(str(soundfont_path), bank=0, preset=0)
        if getattr(engine, "_sfid", None) is None:
            raise RuntimeError("FluidSynth did not assign a SoundFont ID.")
        engine.note_on(60, 96)
        engine.note_off(60)
    finally:
        engine.shutdown()

    print(f"FluidSynth loaded and exercised: {soundfont_path.name}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"SoundFont smoke test failed: {exc}", file=sys.stderr)
        raise
