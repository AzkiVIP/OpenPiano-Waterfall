from __future__ import annotations

from collections.abc import Iterable

from openpiano.core.midi_file import MidiNote


DEFAULT_CHORD_WINDOW_SECONDS = 0.025


def group_midi_notes(
    notes: Iterable[MidiNote],
    *,
    tolerance: float = DEFAULT_CHORD_WINDOW_SECONDS,
) -> tuple[tuple[MidiNote, ...], ...]:
    """Group near-simultaneous note-ons so chords are handled as one practice step."""
    ordered = sorted(notes, key=lambda item: (item.start, item.note, item.event_id))
    if not ordered:
        return ()

    window = max(0.0, float(tolerance))
    groups: list[list[MidiNote]] = []
    group_start = ordered[0].start
    current: list[MidiNote] = []
    for note in ordered:
        if current and note.start - group_start > window:
            groups.append(current)
            current = []
            group_start = note.start
        if not current:
            group_start = note.start
        current.append(note)
    if current:
        groups.append(current)
    return tuple(tuple(group) for group in groups)


def practice_group_matches(
    expected_notes: Iterable[int],
    pressed_notes: Iterable[int],
    *,
    mode: str = "exact",
) -> bool:
    """Match pitch only; key hold duration is intentionally not considered."""
    pressed = {int(note) for note in pressed_notes}
    if not pressed:
        return False
    if str(mode or "exact").strip().lower() == "any":
        return True
    expected = {int(note) for note in expected_notes}
    return bool(expected) and expected.issubset(pressed)
