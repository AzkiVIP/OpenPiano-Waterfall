from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "OpenPiano"))

try:
    from PySide6.QtWidgets import QApplication
    from openpiano.core.midi_file import MidiFileData, MidiNote
    from openpiano.core.theme import get_theme
    from openpiano.ui.midi_waterfall_dialog import MidiWaterfallDialog
    PYSIDE_AVAILABLE = True
except ImportError:
    QApplication = None
    MidiFileData = None
    MidiNote = None
    get_theme = None
    MidiWaterfallDialog = None
    PYSIDE_AVAILABLE = False


@unittest.skipUnless(PYSIDE_AVAILABLE, "PySide6 is required for the waterfall UI test")
class MidiWaterfallDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_play_seek_pause_and_stop_release_notes(self) -> None:
        data = MidiFileData(
            path=Path("waterfall-test.mid"),
            duration=2.0,
            track_count=1,
            notes=(
                MidiNote(0, 60, 100, 0.0, 0.3, 0, 0),
                MidiNote(1, 64, 90, 0.5, 1.2, 0, 0),
            ),
        )
        dialog = MidiWaterfallDialog(data, get_theme("dark"))
        note_ons: list[tuple[int, int, int]] = []
        note_offs: list[int] = []
        dialog.noteOn.connect(lambda event_id, note, velocity: note_ons.append((event_id, note, velocity)))
        dialog.noteOff.connect(lambda event_id: note_offs.append(event_id))

        try:
            dialog.show()
            self.app.processEvents()
            dialog.play()
            self.assertIn((0, 60, 100), note_ons)

            dialog.seek(0.8)
            self.assertIn((1, 64, 90), note_ons)
            self.assertTrue(dialog._playing)

            dialog.pause()
            self.assertFalse(dialog._playing)
            self.assertIn(1, note_offs)

            rendered = dialog.canvas.grab()
            self.assertFalse(rendered.isNull())

            dialog.stop()
            self.assertEqual(dialog._position, 0.0)
            self.assertFalse(dialog._playing)
            self.assertIn(0, note_offs)
        finally:
            dialog.close()
            self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
