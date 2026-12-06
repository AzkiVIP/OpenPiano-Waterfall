from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "OpenPiano"))

from openpiano.core.midi_file import MidiNote
from openpiano.core.midi_practice import group_midi_notes, practice_group_matches


def _note(event_id: int, pitch: int, start: float, end: float) -> MidiNote:
    return MidiNote(
        event_id=event_id,
        note=pitch,
        velocity=92,
        start=start,
        end=end,
        channel=0,
        track=0,
    )


class MidiPracticeTests(unittest.TestCase):
    def test_groups_notes_that_start_nearly_together(self) -> None:
        notes = (
            _note(2, 64, 1.018, 1.8),
            _note(1, 60, 1.000, 1.2),
            _note(3, 67, 2.000, 2.4),
        )
        groups = group_midi_notes(notes)
        self.assertEqual([[item.event_id for item in group] for group in groups], [[1, 2], [3]])

    def test_note_duration_does_not_affect_chord_grouping(self) -> None:
        notes = (
            _note(4, 64, 0.010, 0.2),
            _note(2, 60, 0.000, 0.9),
            _note(3, 67, 0.020, 0.1),
        )
        groups = group_midi_notes(notes)
        self.assertEqual([item.note for item in groups[0]], [60, 64, 67])

    def test_empty_input_has_no_practice_groups(self) -> None:
        self.assertEqual(group_midi_notes(()), ())

    def test_exact_mode_requires_all_expected_notes(self) -> None:
        self.assertFalse(practice_group_matches({60, 64, 67}, {60, 64}, mode="exact"))
        self.assertTrue(practice_group_matches({60, 64, 67}, {60, 64, 67}, mode="exact"))

    def test_any_mode_accepts_a_single_pressed_key(self) -> None:
        self.assertTrue(practice_group_matches({60, 64, 67}, {70}, mode="any"))

    def test_empty_press_never_advances(self) -> None:
        self.assertFalse(practice_group_matches({60}, set(), mode="any"))
        self.assertFalse(practice_group_matches({60}, set(), mode="exact"))


if __name__ == "__main__":
    unittest.main()
