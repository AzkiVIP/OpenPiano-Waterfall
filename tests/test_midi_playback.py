from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "OpenPiano"))

try:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from openpiano.core.midi_file import MidiFileData, MidiNote
    from openpiano.ui.midi_playback import MidiPlaybackController
    PYSIDE_AVAILABLE = True
except ImportError:
    QTest = None
    QApplication = None
    MidiFileData = None
    MidiNote = None
    MidiPlaybackController = None
    PYSIDE_AVAILABLE = False


def _data() -> MidiFileData:
    notes = (
        MidiNote(1, 60, 90, 0.0, 0.4, 0, 0),
        MidiNote(2, 64, 88, 0.012, 0.3, 0, 0),
        MidiNote(3, 67, 92, 0.5, 0.8, 0, 0),
    )
    return MidiFileData(Path("practice.mid"), 1.0, notes, 1)


@unittest.skipUnless(PYSIDE_AVAILABLE, "PySide6 is required for MIDI playback tests")
class MidiPlaybackControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def make_player(self) -> MidiPlaybackController:
        return MidiPlaybackController(_data())

    def test_auto_mode_plays_using_note_events_without_waiting(self) -> None:
        player = self.make_player()
        played: list[tuple[int, int, int]] = []
        player.noteOn.connect(lambda event_id, note, velocity: played.append((event_id, note, velocity)))
        player.play()
        self.assertTrue(player.is_playing)
        self.assertFalse(player.is_waiting)
        self.assertEqual({item[1] for item in played}, {60})
        QTest.qWait(40)
        self.assertEqual({item[1] for item in played}, {60, 64})
        player.stop()

    def test_exact_practice_waits_for_every_pitch_in_the_chord(self) -> None:
        player = self.make_player()
        player.set_mode("practice")
        player.play()
        self.assertTrue(player.is_waiting)
        self.assertFalse(player.register_inputs({60}))
        self.assertTrue(player.is_waiting)
        self.assertTrue(player.register_inputs({64}))
        self.assertFalse(player.is_waiting)
        self.assertTrue(player.is_playing)
        player.stop()

    def test_any_key_practice_advances_on_one_pressed_key(self) -> None:
        player = self.make_player()
        player.set_mode("practice")
        player.set_match_mode("any")
        player.play()
        self.assertTrue(player.is_waiting)
        self.assertTrue(player.register_inputs({80}))
        self.assertTrue(player.is_playing)
        player.stop()


if __name__ == "__main__":
    unittest.main()
