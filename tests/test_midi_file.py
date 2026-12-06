from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import mido

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "OpenPiano"))
from openpiano.core.midi_file import load_midi_file


class MidiFileParserTests(unittest.TestCase):
    def _save(self, midi: mido.MidiFile) -> Path:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "sample.mid"
        midi.save(path)
        return path

    def test_parses_note_durations_and_velocity(self) -> None:
        midi = mido.MidiFile(type=0, ticks_per_beat=480)
        track = mido.MidiTrack()
        midi.tracks.append(track)
        track.extend([
            mido.Message("note_on", note=60, velocity=91, time=0),
            mido.Message("note_off", note=60, velocity=0, time=480),
            mido.MetaMessage("end_of_track", time=0),
        ])
        result = load_midi_file(self._save(midi))
        self.assertEqual(len(result.notes), 1)
        self.assertEqual(result.notes[0].note, 60)
        self.assertEqual(result.notes[0].velocity, 91)
        self.assertAlmostEqual(result.notes[0].start, 0.0)
        self.assertAlmostEqual(result.notes[0].end, 0.5)

    def test_tempo_changes_are_applied_to_all_tracks(self) -> None:
        midi = mido.MidiFile(type=1, ticks_per_beat=480)
        tempo_track = mido.MidiTrack()
        note_track = mido.MidiTrack()
        midi.tracks.extend([tempo_track, note_track])
        tempo_track.extend([
            mido.MetaMessage("set_tempo", tempo=500_000, time=0),
            mido.MetaMessage("set_tempo", tempo=1_000_000, time=480),
            mido.MetaMessage("end_of_track", time=480),
        ])
        note_track.extend([
            mido.Message("note_on", note=64, velocity=100, time=480),
            mido.Message("note_off", note=64, velocity=0, time=480),
            mido.MetaMessage("end_of_track", time=0),
        ])
        result = load_midi_file(self._save(midi))
        self.assertAlmostEqual(result.notes[0].start, 0.5)
        self.assertAlmostEqual(result.notes[0].end, 1.5)

    def test_velocity_zero_note_on_is_note_off(self) -> None:
        midi = mido.MidiFile(type=0, ticks_per_beat=480)
        track = mido.MidiTrack()
        midi.tracks.append(track)
        track.extend([
            mido.Message("note_on", note=67, velocity=80, time=0),
            mido.Message("note_on", note=67, velocity=0, time=240),
            mido.MetaMessage("end_of_track", time=0),
        ])
        result = load_midi_file(self._save(midi))
        self.assertAlmostEqual(result.notes[0].end, 0.25)

    def test_unmatched_note_on_is_closed_at_end_of_file(self) -> None:
        midi = mido.MidiFile(type=0, ticks_per_beat=480)
        track = mido.MidiTrack()
        midi.tracks.append(track)
        track.extend([
            mido.Message("note_on", note=72, velocity=100, time=0),
            mido.MetaMessage("end_of_track", time=960),
        ])
        result = load_midi_file(self._save(midi))
        self.assertAlmostEqual(result.notes[0].end, 1.0)

    def test_type_two_is_rejected(self) -> None:
        midi = mido.MidiFile(type=2, ticks_per_beat=480)
        midi.tracks.append(mido.MidiTrack())
        with self.assertRaisesRegex(ValueError, "Type 2"):
            load_midi_file(self._save(midi))

    def test_overlapping_same_pitch_notes_keep_distinct_ids(self) -> None:
        midi = mido.MidiFile(type=0, ticks_per_beat=480)
        track = mido.MidiTrack()
        midi.tracks.append(track)
        track.extend([
            mido.Message("note_on", note=60, velocity=80, time=0),
            mido.Message("note_on", note=60, velocity=105, time=240),
            mido.Message("note_off", note=60, velocity=0, time=240),
            mido.Message("note_off", note=60, velocity=0, time=240),
            mido.MetaMessage("end_of_track", time=0),
        ])

        result = load_midi_file(self._save(midi))
        self.assertEqual(len(result.notes), 2)
        self.assertNotEqual(result.notes[0].event_id, result.notes[1].event_id)
        self.assertEqual([item.velocity for item in result.notes], [80, 105])
        self.assertAlmostEqual(result.notes[0].start, 0.0)
        self.assertAlmostEqual(result.notes[0].end, 0.5)
        self.assertAlmostEqual(result.notes[1].start, 0.25)
        self.assertAlmostEqual(result.notes[1].end, 0.75)

    def test_file_extension_is_validated(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "not-midi.txt"
            path.write_text("not a midi file", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Standard MIDI"):
                load_midi_file(path)


if __name__ == "__main__":
    unittest.main()
