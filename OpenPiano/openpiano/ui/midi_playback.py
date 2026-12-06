from __future__ import annotations

import time
from bisect import bisect_left, bisect_right
from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from openpiano.core.midi_file import MidiFileData, MidiNote
from openpiano.core.midi_practice import group_midi_notes, practice_group_matches
from openpiano.core.theme import ThemePalette


_BLACK_PITCHES = {1, 3, 6, 8, 10}


class MidiPlaybackController(QObject):
    """Clocked MIDI playback plus two keyboard-practice modes."""

    noteOn = Signal(int, int, int)
    noteOff = Signal(int)
    positionChanged = Signal(float)
    stateChanged = Signal(str)
    activeNotesChanged = Signal(object)
    waitingNotesChanged = Signal(object, object)

    def __init__(self, data: MidiFileData, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._data = data
        self._position = 0.0
        self._speed = 1.0
        self._mode = "auto"
        self._match_mode = "exact"
        self._note_transform: Callable[[int], int] = lambda note: int(note)
        self._playing = False
        self._clock_started_at = 0.0
        self._clock_origin_position = 0.0
        self._active_ids: set[int] = set()
        self._waiting_ids: set[int] = set()
        self._matched_notes: set[int] = set()
        self._practice_groups = group_midi_notes(data.notes)
        self._group_cursor = 0
        self._notes_by_id = {note.event_id: note for note in data.notes}
        events: list[tuple[float, int, int]] = []
        for note in data.notes:
            events.append((note.start, 1, note.event_id))
            events.append((note.end, 0, note.event_id))
        self._events = sorted(events, key=lambda item: (item[0], item[1], item[2]))
        self._event_times = [item[0] for item in self._events]
        self._next_event = 0

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    @property
    def data(self) -> MidiFileData:
        return self._data

    @property
    def position(self) -> float:
        return self._position

    @property
    def duration(self) -> float:
        return self._data.duration

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def is_playing(self) -> bool:
        return self._playing

    @property
    def is_waiting(self) -> bool:
        return bool(self._waiting_ids)

    @property
    def visible_event_ids(self) -> set[int]:
        return set(self._active_ids | self._waiting_ids)

    def set_note_transform(self, transform: Callable[[int], int] | None) -> None:
        self._note_transform = transform or (lambda note: int(note))
        self._matched_notes.clear()
        if self._waiting_ids:
            self.waitingNotesChanged.emit(set(self._waiting_ids), set())

    def set_mode(self, mode: str) -> None:
        target = "practice" if str(mode or "").strip().lower() == "practice" else "auto"
        if target == self._mode:
            return
        self.stop()
        self._mode = target
        self.stateChanged.emit("ready")

    def set_match_mode(self, mode: str) -> None:
        self._match_mode = "any" if str(mode or "").strip().lower() == "any" else "exact"
        self._matched_notes.clear()
        if self._waiting_ids:
            self.waitingNotesChanged.emit(set(self._waiting_ids), set())

    def set_speed(self, speed: float) -> None:
        target = max(0.5, min(2.0, float(speed)))
        if abs(target - self._speed) < 0.001:
            return
        if self._playing:
            self._update_clock_position()
        if not self._playing:
            self._speed = target
            return
        self._speed = target
        self._clock_origin_position = self._position
        self._clock_started_at = time.monotonic()

    def toggle_playback(self) -> None:
        if self._playing:
            self.pause()
        else:
            self.play()

    def play(self) -> None:
        if self._playing or self._waiting_ids:
            return
        if self._position >= self._data.duration:
            self._reset_position()

        if self._mode == "auto":
            self._release_active()
            self._reset_event_cursor()
            self._start_active_at_position()
        elif self._group_cursor < len(self._practice_groups):
            group = self._practice_groups[self._group_cursor]
            if group[0].start <= self._position + 0.001:
                self._position = max(self._position, group[0].start)
                self._enter_waiting_group()
                return

        self._clock_origin_position = self._position
        self._clock_started_at = time.monotonic()
        self._playing = True
        self._timer.start()
        self.stateChanged.emit("playing")
        self.positionChanged.emit(self._position)

    def pause(self) -> None:
        if not self._playing:
            return
        self._update_clock_position()
        if not self._playing:
            return
        self._timer.stop()
        self._playing = False
        if self._mode == "auto":
            self._release_active()
        self.stateChanged.emit("paused")
        self.positionChanged.emit(self._position)

    def stop(self) -> None:
        self._timer.stop()
        self._playing = False
        self._release_active()
        self._position = 0.0
        self._group_cursor = 0
        self._waiting_ids.clear()
        self._matched_notes.clear()
        self._reset_event_cursor()
        self.activeNotesChanged.emit(set())
        self.waitingNotesChanged.emit(set(), set())
        self.positionChanged.emit(self._position)
        self.stateChanged.emit("ready")

    def register_inputs(self, notes: set[int] | tuple[int, ...] | list[int]) -> bool:
        """Accept one or more user note-ons while a practice chord is waiting."""
        if self._mode != "practice" or not self._waiting_ids:
            return False
        pressed = {int(note) for note in notes}
        if not pressed:
            return False
        group = self._practice_groups[self._group_cursor]
        expected = {self._note_transform(note.note) for note in group}
        accepted = pressed if self._match_mode == "any" else (pressed & expected)
        self._matched_notes.update(accepted)
        self.waitingNotesChanged.emit(set(self._waiting_ids), set(self._matched_notes))
        if not practice_group_matches(expected, self._matched_notes, mode=self._match_mode):
            return False
        self._waiting_ids.clear()
        self._matched_notes.clear()
        self._group_cursor += 1
        self.waitingNotesChanged.emit(set(), set())
        self.activeNotesChanged.emit(set())
        self.play()
        return True

    def _enter_waiting_group(self) -> None:
        if self._group_cursor >= len(self._practice_groups):
            return
        group = self._practice_groups[self._group_cursor]
        self._timer.stop()
        self._playing = False
        self._position = group[0].start
        self._waiting_ids = {note.event_id for note in group}
        self._matched_notes.clear()
        self.activeNotesChanged.emit(set())
        self.waitingNotesChanged.emit(set(self._waiting_ids), set())
        self.positionChanged.emit(self._position)
        self.stateChanged.emit("waiting")

    def _reset_position(self) -> None:
        self._position = 0.0
        self._group_cursor = 0
        self._waiting_ids.clear()
        self._matched_notes.clear()
        self._reset_event_cursor()

    def _reset_event_cursor(self) -> None:
        self._next_event = bisect_right(self._event_times, self._position)

    def _active_notes_at_position(self) -> set[int]:
        return {
            note.event_id
            for note in self._data.notes
            if note.start <= self._position < note.end
        }

    def _start_active_at_position(self) -> None:
        self._active_ids = self._active_notes_at_position()
        for event_id in sorted(self._active_ids):
            note = self._notes_by_id[event_id]
            self.noteOn.emit(event_id, note.note, note.velocity)
        self.activeNotesChanged.emit(set(self._active_ids))

    def _release_active(self) -> None:
        for event_id in tuple(self._active_ids):
            self.noteOff.emit(event_id)
        self._active_ids.clear()
        self.activeNotesChanged.emit(set())

    def _update_clock_position(self) -> None:
        if not self._playing:
            return
        elapsed = max(0.0, time.monotonic() - self._clock_started_at)
        target = min(
            self._data.duration,
            self._clock_origin_position + elapsed * self._speed,
        )

        if self._mode == "practice" and self._group_cursor < len(self._practice_groups):
            next_group = self._practice_groups[self._group_cursor]
            if next_group[0].start <= target:
                self._enter_waiting_group()
                return

        self._position = target
        if self._mode == "auto":
            self._process_due_events()
        self.positionChanged.emit(self._position)
        if self._position >= self._data.duration:
            self._finish_playback()

    def _process_due_events(self) -> None:
        changed = False
        while self._next_event < len(self._events):
            event_time, event_kind, event_id = self._events[self._next_event]
            if event_time > self._position:
                break
            self._next_event += 1
            note = self._notes_by_id[event_id]
            if event_kind == 0:
                if event_id in self._active_ids:
                    self._active_ids.remove(event_id)
                    self.noteOff.emit(event_id)
                    changed = True
            elif event_id not in self._active_ids:
                self._active_ids.add(event_id)
                self.noteOn.emit(event_id, note.note, note.velocity)
                changed = True
        if changed:
            self.activeNotesChanged.emit(set(self._active_ids))

    def _tick(self) -> None:
        self._update_clock_position()

    def _finish_playback(self) -> None:
        self._timer.stop()
        self._playing = False
        self._release_active()
        self._position = self._data.duration
        self._waiting_ids.clear()
        self._matched_notes.clear()
        self.waitingNotesChanged.emit(set(), set())
        self.positionChanged.emit(self._position)
        self.stateChanged.emit("finished")


class MidiWaterfallOverlay(QWidget):
    """Falling-note layer aligned directly with the active OpenPiano key geometry."""

    TOP_MARGIN = 12
    VISIBLE_SECONDS = 5.2

    def __init__(self, piano_widget: QWidget, theme: ThemePalette) -> None:
        super().__init__(piano_widget)
        self._piano = piano_widget
        self._theme = theme
        self._data: MidiFileData | None = None
        self._position = 0.0
        self._active_ids: set[int] = set()
        self._waiting_ids: set[int] = set()
        self._matched_notes: set[int] = set()
        self._notes_by_id: dict[int, MidiNote] = {}
        self._notes_by_start: tuple[MidiNote, ...] = ()
        self._note_start_times: list[float] = []
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        self._piano.installEventFilter(self)
        self.update_bounds()
        self.hide()

    @property
    def has_data(self) -> bool:
        return self._data is not None

    def eventFilter(self, watched: QObject, event) -> bool:
        if watched is self._piano and event.type() == QEvent.Type.Resize:
            QTimer.singleShot(0, self, self.update_bounds)
        return super().eventFilter(watched, event)

    def update_bounds(self) -> None:
        top = max(0, int(self._piano.key_top_y()) - 2)
        self.setGeometry(0, 0, max(1, self._piano.width()), top)
        if self.isVisible():
            self.raise_()
        self.update()

    def set_theme(self, theme: ThemePalette) -> None:
        self._theme = theme
        self.update()

    def set_data(self, data: MidiFileData | None) -> None:
        self._data = data
        self._position = 0.0
        self._active_ids.clear()
        self._waiting_ids.clear()
        self._matched_notes.clear()
        self._notes_by_id = {note.event_id: note for note in data.notes} if data else {}
        self._notes_by_start = tuple(sorted(data.notes, key=lambda item: (item.start, item.event_id))) if data else ()
        self._note_start_times = [item.start for item in self._notes_by_start]
        self.update()

    def clear(self) -> None:
        self.set_data(None)
        self.hide()

    def set_position(self, seconds: float) -> None:
        if self._data is None:
            return
        self._position = max(0.0, min(self._data.duration, float(seconds)))
        self.update()

    def set_active_event_ids(self, event_ids: object) -> None:
        self._active_ids = {int(value) for value in (event_ids or set())}
        self.update()

    def set_waiting_state(self, event_ids: object, matched_notes: object) -> None:
        self._waiting_ids = {int(value) for value in (event_ids or set())}
        self._matched_notes = {int(value) for value in (matched_notes or set())}
        self.update()

    def _visible_notes(self, window_end: float) -> list[MidiNote]:
        first = bisect_left(self._note_start_times, self._position)
        last = bisect_right(self._note_start_times, float(window_end))
        visible = {
            item.event_id: item
            for item in self._notes_by_start[first:last]
        }
        for event_id in self._active_ids | self._waiting_ids:
            item = self._notes_by_id.get(event_id)
            if item is not None:
                visible[event_id] = item
        return sorted(visible.values(), key=lambda item: (item.start, item.note, item.event_id))

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        data = self._data
        key_rects = getattr(self._piano, "_rect_by_note", {})
        if data is None or not key_rects or self.height() <= self.TOP_MARGIN:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        hit_line = float(self.height() - 2)
        pixels_per_second = max(
            40.0,
            min(150.0, (hit_line - self.TOP_MARGIN) / self.VISIBLE_SECONDS),
        )
        accent = QColor(self._theme.accent)

        # Subtle key lanes use the exact centres of the real piano keys.
        for note, key_rect in key_rects.items():
            if int(note) % 12 not in _BLACK_PITCHES:
                lane = QColor(accent)
                lane.setAlpha(18)
                painter.setPen(QPen(lane, 1))
                painter.drawLine(
                    int(round(key_rect.center().x())),
                    self.TOP_MARGIN,
                    int(round(key_rect.center().x())),
                    int(round(hit_line)),
                )

        first_second = max(0, int(self._position))
        last_second = min(
            int(data.duration) + 1,
            int(self._position + self.VISIBLE_SECONDS) + 1,
        )
        for second in range(first_second, last_second + 1):
            y = hit_line - (second - self._position) * pixels_per_second
            if self.TOP_MARGIN <= y <= hit_line:
                guide = QColor(self._theme.text_secondary)
                guide.setAlpha(55)
                painter.setPen(QPen(guide, 1, Qt.PenStyle.DotLine))
                painter.drawLine(0, int(round(y)), self.width(), int(round(y)))

        painter.save()
        painter.setClipRect(0, self.TOP_MARGIN, self.width(), max(1, int(hit_line - self.TOP_MARGIN)))
        for note in self._visible_notes(self._position + self.VISIBLE_SECONDS):
            key_rect = key_rects.get(note.note)
            if key_rect is None:
                continue
            if note.end <= self._position:
                continue
            note_bottom = hit_line - (note.start - self._position) * pixels_per_second
            note_top = hit_line - (note.end - self._position) * pixels_per_second
            left = float(key_rect.left())
            width = float(key_rect.width())
            inset_ratio = 0.19 if note.note % 12 in _BLACK_PITCHES else 0.10
            note_width = max(4.0, width * (1.0 - inset_ratio * 2.0))
            x = float(key_rect.center().x()) - note_width / 2.0
            top = max(float(self.TOP_MARGIN), note_top)
            bottom = min(hit_line, note_bottom)
            if bottom <= top:
                continue

            color = QColor(accent)
            if note.event_id in self._waiting_ids:
                color.setAlpha(250)
            else:
                color.setAlpha(max(145, min(230, 110 + int(note.velocity * 0.9))))
            border = QColor(color.lighter(135))
            if note.note in self._matched_notes:
                color.setAlpha(90)
                border.setAlpha(130)
            painter.setPen(QPen(border, 1))
            painter.setBrush(color)
            painter.drawRoundedRect(
                int(round(x)),
                int(round(top)),
                max(3, int(round(note_width))),
                max(3, int(round(bottom - top))),
                3.5,
                3.5,
            )
        painter.restore()

        painter.setPen(QPen(accent, 2))
        painter.drawLine(0, int(round(hit_line)), self.width(), int(round(hit_line)))
        painter.end()
