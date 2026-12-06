from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path


MAX_MIDI_FILE_BYTES = 32 * 1024 * 1024
MAX_MIDI_EVENTS = 400_000
MAX_MIDI_NOTES = 100_000
MAX_MIDI_DURATION_SECONDS = 6 * 60 * 60
MIN_NOTE_DURATION_SECONDS = 0.04
DEFAULT_TEMPO = 500_000


@dataclass(frozen=True, slots=True)
class MidiNote:
    """A note event ready for visualization and timed playback."""

    event_id: int
    note: int
    velocity: int
    start: float
    end: float
    channel: int
    track: int
    track_name: str = ""


@dataclass(frozen=True, slots=True)
class MidiFileData:
    """Parsed, tempo-normalized data from a Standard MIDI File."""

    path: Path
    duration: float
    notes: tuple[MidiNote, ...]
    track_count: int


def load_midi_file(path: str | Path) -> MidiFileData:
    """Load a type 0/1 MIDI file and convert note events to absolute seconds.

    MIDI controller messages and program changes are intentionally ignored: the
    playback is rendered with the instrument currently selected in OpenPiano.
    """

    source = Path(path).expanduser()
    if source.suffix.lower() not in {".mid", ".midi"}:
        raise ValueError("Choose a Standard MIDI file (.mid or .midi).")
    try:
        file_size = source.stat().st_size
    except OSError as exc:
        raise ValueError(f"Could not access the MIDI file: {exc}") from exc
    if file_size <= 0:
        raise ValueError("The selected MIDI file is empty.")
    if file_size > MAX_MIDI_FILE_BYTES:
        raise ValueError("The MIDI file is larger than the 32 MB safety limit.")

    try:
        import mido
    except Exception as exc:  # pragma: no cover - dependency is part of the app requirements
        raise RuntimeError("MIDI playback requires the 'mido' package.") from exc

    try:
        midi = mido.MidiFile(str(source))
    except Exception as exc:
        raise ValueError(f"The MIDI file could not be read: {exc}") from exc

    if int(getattr(midi, "type", 1)) == 2:
        raise ValueError("Type 2 MIDI files contain independent patterns and are not supported yet.")
    ticks_per_beat = int(getattr(midi, "ticks_per_beat", 0) or 0)
    if ticks_per_beat <= 0:
        raise ValueError("The MIDI file has an invalid ticks-per-beat value.")

    raw_events: list[tuple[int, int, int, object]] = []
    track_names: dict[int, str] = {}
    for track_index, track in enumerate(midi.tracks):
        absolute_tick = 0
        for sequence, message in enumerate(track):
            delta_ticks = int(getattr(message, "time", 0))
            if delta_ticks < 0:
                raise ValueError("The MIDI file contains a negative event time.")
            absolute_tick += delta_ticks
            if absolute_tick > 2**53:
                raise ValueError("The MIDI file contains an event outside the supported timeline.")
            if getattr(message, "type", "") == "track_name" and track_index not in track_names:
                track_names[track_index] = str(getattr(message, "name", "") or "").strip()
            raw_events.append((absolute_tick, track_index, sequence, message))
            if len(raw_events) > MAX_MIDI_EVENTS:
                raise ValueError("The MIDI file contains too many events (limit: 400,000).")

    if not raw_events:
        raise ValueError("The MIDI file does not contain any events.")

    raw_events.sort(key=lambda item: (item[0], item[1], item[2]))

    # Convert the merged absolute-tick timeline to seconds. Tempo changes apply
    # from their tick onward and therefore affect every track consistently.
    tempo = DEFAULT_TEMPO
    previous_tick = 0
    elapsed_seconds = 0.0
    pending: dict[tuple[int, int], deque[tuple[int, float, int, int, int]]] = defaultdict(deque)
    parsed_notes: list[MidiNote] = []
    next_note_id = 0

    for absolute_tick, track_index, _sequence, message in raw_events:
        tick_delta = absolute_tick - previous_tick
        if tick_delta < 0:
            raise ValueError("The MIDI file event order is invalid.")
        elapsed_seconds += (tick_delta * tempo) / (1_000_000.0 * ticks_per_beat)
        previous_tick = absolute_tick
        if elapsed_seconds > MAX_MIDI_DURATION_SECONDS:
            raise ValueError("The MIDI file is longer than the six-hour safety limit.")

        message_type = str(getattr(message, "type", ""))
        if message_type == "set_tempo":
            new_tempo = int(getattr(message, "tempo", 0) or 0)
            if new_tempo <= 0:
                raise ValueError("The MIDI file contains an invalid tempo event.")
            tempo = new_tempo
            continue

        if message_type not in {"note_on", "note_off"}:
            continue

        note = int(getattr(message, "note", -1))
        channel = int(getattr(message, "channel", 0))
        velocity = max(0, min(127, int(getattr(message, "velocity", 0))))
        if not 0 <= note <= 127 or not 0 <= channel <= 15:
            continue

        is_note_on = message_type == "note_on" and velocity > 0
        key = (channel, note)
        if is_note_on:
            pending[key].append((next_note_id, elapsed_seconds, velocity, track_index, channel))
            next_note_id += 1
            if next_note_id > MAX_MIDI_NOTES:
                raise ValueError("The MIDI file contains too many notes (limit: 100,000).")
            continue

        queue = pending.get(key)
        if not queue:
            continue
        event_id, start_seconds, start_velocity, start_track, start_channel = queue.popleft()
        end_seconds = max(elapsed_seconds, start_seconds + MIN_NOTE_DURATION_SECONDS)
        parsed_notes.append(MidiNote(
            event_id=event_id,
            note=note,
            velocity=start_velocity,
            start=start_seconds,
            end=end_seconds,
            channel=start_channel,
            track=start_track,
            track_name=track_names.get(start_track, ""),
        ))

    song_end = elapsed_seconds
    # MIDI files occasionally omit the matching note-off. Close those notes at
    # the end of the file instead of leaving them sounding forever.
    for (channel, note), queue in pending.items():
        while queue:
            event_id, start_seconds, start_velocity, track_index, start_channel = queue.popleft()
            end_seconds = max(song_end, start_seconds + MIN_NOTE_DURATION_SECONDS)
            parsed_notes.append(MidiNote(
                event_id=event_id,
                note=note,
                velocity=start_velocity,
                start=start_seconds,
                end=end_seconds,
                channel=start_channel,
                track=track_index,
                track_name=track_names.get(track_index, ""),
            ))

    if not parsed_notes:
        raise ValueError("No playable piano notes were found in this MIDI file.")

    parsed_notes.sort(key=lambda item: (item.start, item.note, item.event_id))
    duration = max(song_end, max(note.end for note in parsed_notes))
    return MidiFileData(
        path=source.resolve(),
        duration=max(0.1, float(duration)),
        notes=tuple(parsed_notes),
        track_count=len(midi.tracks),
    )
