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
    from openpiano.ui.midi_waterfall_dialog import MidiWaterfallCanvas, MidiWaterfallDialog
    PYSIDE_AVAILABLE = True
except ImportError:
    QApplication = None
    MidiFileData = None
    MidiNote = None
    get_theme = None
    MidiWaterfallCanvas = None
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
            self.assertIn(1, dialog.canvas._visible_event_ids)

            rendered = dialog.canvas.grab()
            self.assertFalse(rendered.isNull())

            dialog.stop()
            self.assertEqual(dialog._position, 0.0)
            self.assertFalse(dialog._playing)
            self.assertIn(0, note_offs)
        finally:
            dialog.close()
            self.app.processEvents()


    def test_canvas_culls_notes_outside_visible_window(self) -> None:
        data = MidiFileData(
            path=Path("visible-window.mid"),
            duration=30.0,
            track_count=1,
            notes=(
                MidiNote(0, 60, 90, 0.0, 12.0, 0, 0),
                MidiNote(1, 61, 90, 1.0, 5.0, 0, 0),
                MidiNote(2, 62, 90, 6.0, 7.0, 0, 0),
                MidiNote(3, 63, 90, 20.0, 22.0, 0, 0),
            ),
        )
        canvas = MidiWaterfallCanvas(data, get_theme("dark"))
        canvas.set_position(5.0)
        canvas.set_visible_event_ids({0})
        visible_ids = {note.event_id for note in canvas._visible_notes(9.8)}
        self.assertEqual(visible_ids, {0, 2})


if __name__ == "__main__":
    unittest.main()
