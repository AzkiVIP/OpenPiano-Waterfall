from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "OpenPiano"))

try:
    from PySide6.QtWidgets import QApplication
    from openpiano.core.theme import get_theme
    from openpiano.ui.piano_widget import PianoWidget
    PYSIDE_AVAILABLE = True
except ImportError:
    QApplication = None
    get_theme = None
    PianoWidget = None
    PYSIDE_AVAILABLE = False


@unittest.skipUnless(PYSIDE_AVAILABLE, "PySide6 is required for the piano waterfall test")
class MidiOverlaySuppressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def make_piano(self) -> PianoWidget:
        piano = PianoWidget(get_theme("dark"))
        piano.resize(960, 640)
        piano.set_mode("61", {note: None for note in range(36, 97)}, {})
        piano.set_piano_style("effects")
        self.app.processEvents()
        return piano

    def test_native_effects_are_suppressed_without_disabling_piano_keys(self) -> None:
        piano = self.make_piano()
        try:
            piano.set_waterfall_suppressed(True)
            piano.set_pressed(60, True)
            self.assertIn(60, piano._pressed_notes)
            self.assertEqual(piano._active_effect_streams, {})
            self.assertEqual(piano._released_effect_streams, [])
            self.assertEqual(piano._effect_sparks, [])

            piano.set_pressed(60, False)
            self.assertNotIn(60, piano._pressed_notes)
            self.assertEqual(piano._active_effect_streams, {})
            self.assertEqual(piano._released_effect_streams, [])
        finally:
            piano.close()

    def test_native_effects_resume_when_suppression_is_removed(self) -> None:
        piano = self.make_piano()
        try:
            piano.set_waterfall_suppressed(True)
            piano.set_waterfall_suppressed(False)
            piano.set_pressed(60, True)
            self.assertIn(60, piano._pressed_notes)
            self.assertIn(60, piano._active_effect_streams)
        finally:
            piano.close()


if __name__ == "__main__":
    unittest.main()
