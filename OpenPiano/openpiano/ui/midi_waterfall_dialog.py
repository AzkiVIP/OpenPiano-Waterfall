from __future__ import annotations

import math
import time
from bisect import bisect_left, bisect_right

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from openpiano.core.midi_file import MidiFileData
from openpiano.core.theme import ThemePalette


_BLACK_PITCHES = {1, 3, 6, 8, 10}


class MidiWaterfallCanvas(QWidget):
    """A lightweight piano-roll waterfall rendered with Qt's painter."""

    KEYBOARD_HEIGHT = 56
    TOP_MARGIN = 12
    VISIBLE_SECONDS = 4.8

    def __init__(self, data: MidiFileData, theme: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._data = data
        self._theme = theme
        self._position = 0.0
        self._active_notes: set[int] = set()
        self._visible_event_ids: set[int] = set()
        self._notes_by_start = tuple(sorted(data.notes, key=lambda item: (item.start, item.event_id)))
        self._note_start_times = [item.start for item in self._notes_by_start]
        self._notes_by_id = {item.event_id: item for item in self._notes_by_start}
        lowest = min(note.note for note in data.notes)
        highest = max(note.note for note in data.notes)
        self._note_min = max(0, lowest - 2)
        self._note_max = min(127, highest + 2)
        if self._note_max - self._note_min < 12:
            padding = (12 - (self._note_max - self._note_min)) // 2
            self._note_min = max(0, self._note_min - padding)
            self._note_max = min(127, self._note_max + padding + 1)
        self.setMinimumHeight(300)
        self.setMinimumWidth(620)
        self.setAutoFillBackground(False)

    def set_position(self, seconds: float) -> None:
        self._position = max(0.0, min(float(self._data.duration), float(seconds)))
        self.update()

    def set_active_notes(self, notes: set[int]) -> None:
        self._active_notes = {int(note) for note in notes}
        self.update()

    def set_visible_event_ids(self, event_ids: set[int]) -> None:
        self._visible_event_ids = {int(event_id) for event_id in event_ids}
        self.update()

    def _visible_notes(self, window_end: float):
        """Return only future-in-window notes and notes active at the playhead."""
        first = bisect_left(self._note_start_times, self._position)
        last = bisect_right(self._note_start_times, float(window_end))
        visible = {
            item.event_id: item
            for item in self._notes_by_start[first:last]
        }
        for event_id in self._visible_event_ids:
            item = self._notes_by_id.get(event_id)
            if item is not None:
                visible[event_id] = item
        return sorted(visible.values(), key=lambda item: (item.start, item.note, item.event_id))

    def _lane_width(self) -> float:
        count = max(1, self._note_max - self._note_min + 1)
        return float(self.width()) / count

    def _x_for_note(self, note: int) -> float:
        return (int(note) - self._note_min) * self._lane_width()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(self._theme.app_bg))

        keyboard_top = max(self.TOP_MARGIN + 80, self.height() - self.KEYBOARD_HEIGHT)
        hit_line = float(keyboard_top - 8)
        lane_width = self._lane_width()
        pixels_per_second = max(48.0, min(120.0, (hit_line - self.TOP_MARGIN) / self.VISIBLE_SECONDS))

        # Pitch lanes and time guides.
        for note in range(self._note_min, self._note_max + 1):
            x = self._x_for_note(note)
            pitch_class = note % 12
            lane_color = QColor(self._theme.panel_bg if pitch_class in _BLACK_PITCHES else self._theme.app_bg)
            painter.fillRect(int(x), self.TOP_MARGIN, max(1, int(lane_width + 1)),
                             int(hit_line - self.TOP_MARGIN), lane_color)
            line_color = QColor(self._theme.text_secondary if pitch_class == 0 else self._theme.border)
            painter.setPen(QPen(line_color, 1))
            painter.drawLine(int(round(x)), self.TOP_MARGIN, int(round(x)), int(hit_line))

        visible_seconds = max(0.0, (hit_line - self.TOP_MARGIN) / pixels_per_second)
        first_second = max(0, int(math.floor(self._position)))
        last_second = min(
            int(math.ceil(self._data.duration)),
            int(math.ceil(self._position + visible_seconds)),
        )
        for second in range(first_second, last_second + 1):
            y = hit_line - (second - self._position) * pixels_per_second
            if self.TOP_MARGIN <= y <= hit_line:
                painter.setPen(QPen(QColor(self._theme.border), 1, Qt.PenStyle.DotLine))
                painter.drawLine(0, int(round(y)), self.width(), int(round(y)))
                painter.setPen(QColor(self._theme.text_secondary))
                painter.setFont(QFont("Segoe UI", 8))
                painter.drawText(6, int(y) - 3, f"{second}s")

        painter.save()
        painter.setClipRect(0, self.TOP_MARGIN, self.width(), max(1, int(hit_line - self.TOP_MARGIN)))
        accent = QColor(self._theme.accent)
        for item in self._visible_notes(self._position + visible_seconds):
            note_bottom = hit_line - (item.start - self._position) * pixels_per_second
            note_top = hit_line - (item.end - self._position) * pixels_per_second
            if note_bottom < self.TOP_MARGIN or note_top > hit_line:
                continue
            x = self._x_for_note(item.note)
            width = max(3.0, lane_width * (0.76 if item.note % 12 in _BLACK_PITCHES else 0.84))
            rect_x = x + (lane_width - width) / 2.0
            top = max(float(self.TOP_MARGIN), note_top)
            bottom = min(hit_line, note_bottom)
            if bottom <= top:
                continue
            color = QColor(accent)
            color.setAlpha(max(115, min(245, 105 + int(item.velocity * 1.1))))
            painter.setPen(QPen(color.lighter(125), 1))
            painter.setBrush(color)
            painter.drawRoundedRect(
                int(round(rect_x)), int(round(top)), max(2, int(round(width))),
                max(3, int(round(bottom - top))), 3.5, 3.5,
            )
        painter.restore()

        # The strike line stays fixed while notes descend toward it.
        painter.setPen(QPen(QColor(self._theme.accent), 2))
        painter.drawLine(0, int(round(hit_line)), self.width(), int(round(hit_line)))

        # Compact keyboard strip aligned to the note lanes.
        for note in range(self._note_min, self._note_max + 1):
            x = self._x_for_note(note)
            pitch_class = note % 12
            black = pitch_class in _BLACK_PITCHES
            key_width = lane_width * (0.56 if black else 0.96)
            key_x = x + (lane_width - key_width) / 2.0
            pressed = note in self._active_notes
            if black:
                fill = QColor(self._theme.black_key_pressed if pressed else self._theme.black_key)
                key_height = self.KEYBOARD_HEIGHT * 0.66
                painter.setPen(QPen(QColor(self._theme.border), 1))
                painter.setBrush(fill)
                painter.drawRoundedRect(int(key_x), int(keyboard_top), max(2, int(key_width)),
                                        int(key_height), 2, 2)
            else:
                fill = QColor(self._theme.white_key_pressed if pressed else self._theme.white_key)
                painter.setPen(QPen(QColor(self._theme.border), 1))
                painter.setBrush(fill)
                painter.drawRoundedRect(int(key_x), int(keyboard_top), max(2, int(key_width)),
                                        self.KEYBOARD_HEIGHT - 1, 2, 2)
                if pitch_class == 0 and lane_width >= 18:
                    painter.setPen(QColor(self._theme.text_primary))
                    painter.setFont(QFont("Segoe UI", 7))
                    painter.drawText(int(key_x) + 2, keyboard_top + self.KEYBOARD_HEIGHT - 7,
                                     f"C{note // 12 - 1}")

        painter.end()


class MidiWaterfallDialog(QDialog):
    """Non-modal MIDI player with an absolute-clock scheduler and waterfall view."""

    noteOn = Signal(int, int, int)  # event id, MIDI note, velocity
    noteOff = Signal(int)  # event id

    def __init__(self, data: MidiFileData, theme: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._data = data
        self._position = 0.0
        self._speed = 1.0
        self._playing = False
        self._clock_started_at = 0.0
        self._clock_origin_position = 0.0
        self._active_ids: set[int] = set()
        self._paused_visual_ids: set[int] = set()
        self._notes_by_id = {note.event_id: note for note in data.notes}
        events: list[tuple[float, int, int]] = []
        for note in data.notes:
            events.append((note.start, 1, note.event_id))
            events.append((note.end, 0, note.event_id))
        # Note-offs at the same timestamp are applied before new note-ons.
        self._events = sorted(events, key=lambda item: (item[0], item[1], item[2]))
        self._event_times = [item[0] for item in self._events]
        self._next_event = 0
        self._updating_slider = False

        self.setWindowTitle(f"MIDI Waterfall — {data.path.name}")
        self.setMinimumSize(760, 480)
        self.resize(1080, 640)
        self.setModal(False)
        self.setStyleSheet(
            "QDialog { background: %s; color: %s; }"
            "QLabel { color: %s; }"
            "QPushButton, QComboBox { background: %s; color: %s; border: 1px solid %s; "
            "padding: 7px 12px; border-radius: 5px; }"
            "QPushButton:hover { border-color: %s; }"
            "QPushButton:disabled { color: %s; }"
            "QSlider::groove:horizontal { height: 5px; background: %s; border-radius: 2px; }"
            "QSlider::sub-page:horizontal { background: %s; border-radius: 2px; }"
            "QSlider::handle:horizontal { width: 13px; margin: -5px 0; border-radius: 6px; background: %s; }"
            % (
                theme.app_bg, theme.text_primary, theme.text_primary, theme.panel_bg,
                theme.text_primary, theme.border, theme.accent, theme.text_secondary,
                theme.border, theme.accent, theme.accent,
            )
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 14)
        root.setSpacing(12)

        header = QHBoxLayout()
        title_column = QVBoxLayout()
        title = QLabel(data.path.name, self)
        title.setFont(QFont("Segoe UI", 13, QFont.Weight.DemiBold))
        subtitle = QLabel(
            f"{len(data.notes):,} notes  ·  {data.track_count} tracks  ·  {self._format_time(data.duration)}",
            self,
        )
        subtitle.setStyleSheet(f"color: {theme.text_secondary};")
        title_column.addWidget(title)
        title_column.addWidget(subtitle)
        header.addLayout(title_column, 1)
        self.status_label = QLabel("Ready", self)
        self.status_label.setStyleSheet(f"color: {theme.text_secondary};")
        header.addWidget(self.status_label, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header)

        self.canvas = MidiWaterfallCanvas(data, theme, self)
        root.addWidget(self.canvas, 1)

        self.position_slider = QSlider(Qt.Orientation.Horizontal, self)
        self.position_slider.setRange(0, max(1, int(round(data.duration * 1000))))
        self.position_slider.setValue(0)
        self.position_slider.valueChanged.connect(self._on_slider_changed)
        root.addWidget(self.position_slider)

        controls = QHBoxLayout()
        self.play_button = QPushButton("Play", self)
        self.play_button.setMinimumWidth(92)
        self.play_button.clicked.connect(self.toggle_playback)
        self.stop_button = QPushButton("Stop", self)
        self.stop_button.clicked.connect(self.stop)
        controls.addWidget(self.play_button)
        controls.addWidget(self.stop_button)
        controls.addSpacing(10)
        controls.addWidget(QLabel("Speed", self))
        self.speed_combo = QComboBox(self)
        for value in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0):
            self.speed_combo.addItem(f"{value:g}×", userData=value)
        self.speed_combo.setCurrentIndex(2)
        self.speed_combo.currentIndexChanged.connect(self._on_speed_changed)
        controls.addWidget(self.speed_combo)
        controls.addStretch(1)
        self.time_label = QLabel(f"00:00 / {self._format_time(data.duration)}", self)
        self.time_label.setStyleSheet(f"color: {theme.text_secondary}; font-variant-numeric: tabular-nums;")
        controls.addWidget(self.time_label)
        root.addLayout(controls)

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    @staticmethod
    def _format_time(seconds: float) -> str:
        total = max(0, int(seconds))
        minutes, secs = divmod(total, 60)
        hours, minutes = divmod(minutes, 60)
        return f"{hours:d}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"

    def _set_position_ui(self) -> None:
        self.canvas.set_position(self._position)
        self._updating_slider = True
        try:
            self.position_slider.setValue(int(round(self._position * 1000)))
        finally:
            self._updating_slider = False
        self.time_label.setText(
            f"{self._format_time(self._position)} / {self._format_time(self._data.duration)}"
        )

    def _active_notes_at(self, position: float) -> set[int]:
        return {
            note.event_id for note in self._data.notes
            if note.start <= position < note.end
        }

    def _sync_active_visuals(self) -> None:
        self.canvas.set_active_notes({self._notes_by_id[event_id].note for event_id in self._active_ids})
        self.canvas.set_visible_event_ids(self._active_ids | self._paused_visual_ids)

    def _release_active(self, *, preserve_visual: bool = False) -> None:
        if preserve_visual:
            self._paused_visual_ids = set(self._active_ids)
        else:
            self._paused_visual_ids.clear()
        for event_id in tuple(self._active_ids):
            self.noteOff.emit(event_id)
        self._active_ids.clear()
        self._sync_active_visuals()

    def _start_active_at_position(self) -> None:
        self._paused_visual_ids.clear()
        self._active_ids = self._active_notes_at(self._position)
        for event_id in sorted(self._active_ids):
            note = self._notes_by_id[event_id]
            self.noteOn.emit(event_id, note.note, note.velocity)
        self._sync_active_visuals()

    def _reset_event_cursor(self) -> None:
        self._next_event = bisect_right(self._event_times, self._position)

    def toggle_playback(self) -> None:
        if self._playing:
            self.pause()
        else:
            self.play()

    def play(self) -> None:
        if self._playing:
            return
        if self._position >= self._data.duration:
            self._position = 0.0
        self._release_active()
        self._reset_event_cursor()
        self._start_active_at_position()
        self._clock_origin_position = self._position
        self._clock_started_at = time.monotonic()
        self._playing = True
        self.play_button.setText("Pause")
        self.status_label.setText("Playing")
        self._timer.start()
        self._set_position_ui()

    def pause(self) -> None:
        if not self._playing:
            return
        self._update_clock_position()
        if not self._playing:
            return
        self._timer.stop()
        self._playing = False
        self._release_active(preserve_visual=True)
        self.play_button.setText("Play")
        self.status_label.setText("Paused")
        self._set_position_ui()

    def stop(self) -> None:
        self._timer.stop()
        self._playing = False
        self._release_active()
        self._position = 0.0
        self._reset_event_cursor()
        self.play_button.setText("Play")
        self.status_label.setText("Ready")
        self._set_position_ui()

    def seek(self, seconds: float) -> None:
        was_playing = self._playing
        if was_playing:
            self._update_clock_position()
            was_playing = self._playing
        self._release_active()
        self._position = max(0.0, min(self._data.duration, float(seconds)))
        self._reset_event_cursor()
        if was_playing:
            self._start_active_at_position()
            self._clock_origin_position = self._position
            self._clock_started_at = time.monotonic()
            self._timer.start()
            self._playing = True
            self.play_button.setText("Pause")
            self.status_label.setText("Playing")
        else:
            self._paused_visual_ids = self._active_notes_at(self._position)
            self._sync_active_visuals()
        self._set_position_ui()

    def _on_slider_changed(self, value: int) -> None:
        if self._updating_slider:
            return
        self.seek(value / 1000.0)

    def _on_speed_changed(self, _index: int) -> None:
        if self._playing:
            self._update_clock_position()
        self._speed = float(self.speed_combo.currentData() or 1.0)
        if self._playing:
            self._clock_origin_position = self._position
            self._clock_started_at = time.monotonic()

    def _update_clock_position(self) -> None:
        if not self._playing:
            return
        elapsed = max(0.0, time.monotonic() - self._clock_started_at)
        self._position = min(
            self._data.duration,
            self._clock_origin_position + elapsed * self._speed,
        )
        self._process_due_events()
        self._set_position_ui()
        if self._position >= self._data.duration:
            self._finish_playback()

    def _process_due_events(self) -> None:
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
            elif event_id not in self._active_ids:
                self._active_ids.add(event_id)
                self.noteOn.emit(event_id, note.note, note.velocity)
        self._sync_active_visuals()

    def _tick(self) -> None:
        self._update_clock_position()

    def _finish_playback(self) -> None:
        self._timer.stop()
        self._playing = False
        self._release_active()
        self._position = self._data.duration
        self.play_button.setText("Play")
        self.status_label.setText("Finished")
        self._set_position_ui()

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt override
        self.stop()
        super().closeEvent(event)
