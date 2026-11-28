"""Main futuristic desktop window for BIRINCHI."""

from __future__ import annotations

import json
from datetime import datetime

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import (QAction, QColor, QIcon, QPainter, QPixmap,
                           QShortcut, QKeySequence)
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QLineEdit,
                               QMainWindow, QMenu, QMessageBox, QPushButton,
                               QSystemTrayIcon, QVBoxLayout, QWidget)

import psutil

from config import APP_DISPLAY_NAME
from core.bootstrap import AppContext
from voice.pipeline import VoicePipeline

from .components.conversation import ConversationPanel
from .components.dashboard import DashboardPanel
from .components.visualizer import VoiceVisualizer
from .i18n import tr
from .settings_dialog import SettingsDialog
from .theme import NEBULA_QSS


class Bridge(QObject):
    """Carries event-bus messages into the Qt main thread."""

    event_received = Signal(str, str)

    def forward(self, event) -> None:
        try:
            payload = json.dumps(event.payload, ensure_ascii=False, default=str)
        except (TypeError, ValueError):
            payload = "{}"
        self.event_received.emit(event.topic, payload)


class WorkerSignals(QObject):
    finished = Signal(str)
    failed = Signal(str)


class CommandWorker(QRunnable):
    def __init__(self, pipeline: VoicePipeline, text: str) -> None:
        super().__init__()
        self.pipeline = pipeline
        self.text = text
        self.signals = WorkerSignals()

    def run(self) -> None:
        try:
            self.signals.finished.emit(self.pipeline.handle_text(self.text))
        except Exception as exc:
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


def make_icon() -> QIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QBrush, QPen, QPolygonF
    points = [QPointF(32 + 23 * __import__("math").cos(__import__("math").pi / 6 + i * __import__("math").pi / 3),
                      32 + 23 * __import__("math").sin(__import__("math").pi / 6 + i * __import__("math").pi / 3))
              for i in range(6)]
    painter.setBrush(QBrush(QColor(7, 20, 38)))
    painter.setPen(QPen(QColor(60, 220, 255), 3))
    painter.drawPolygon(QPolygonF(points))
    painter.setPen(QColor(220, 250, 255))
    painter.drawText(pixmap.rect(), Qt.AlignCenter, "B")
    painter.end()
    return QIcon(pixmap)


class MainWindow(QMainWindow):
    def __init__(self, context: AppContext, pipeline: VoicePipeline) -> None:
        super().__init__()
        self.context = context
        self.pipeline = pipeline
        self.language = context.settings.language
        self.bridge = Bridge()
        self.setWindowTitle(tr("window_title", self.language))
        self.setWindowIcon(make_icon())
        self.resize(1180, 780)
        self.setStyleSheet(NEBULA_QSS)
        self._build_ui()
        self._connect_events()
        self._setup_tray()
        QShortcut(QKeySequence("Ctrl+Shift+B"), self, activated=self.wake_now)
        QTimer.singleShot(0, self._refresh_status)

        self.metrics_timer = QTimer(self)
        self.metrics_timer.timeout.connect(self._update_metrics)
        self.metrics_timer.start(2000)
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start(1000)
        self._update_metrics()
        self._update_clock()

    # ------------------------------------------------------------------ build
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(22, 16, 22, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        brand_box = QVBoxLayout()
        brand = QLabel(APP_DISPLAY_NAME)
        brand.setObjectName("brand")
        self.tagline = QLabel(tr("tagline", self.language))
        self.tagline.setObjectName("tagline")
        brand_box.addWidget(brand)
        brand_box.addWidget(self.tagline)
        header.addLayout(brand_box)
        header.addStretch(1)
        self.status_pill = QLabel(tr("status_idle", self.language))
        self.status_pill.setObjectName("status_pill")
        header.addWidget(self.status_pill)
        self.settings_button = QPushButton(tr("settings", self.language))
        self.settings_button.clicked.connect(self.open_settings)
        header.addWidget(self.settings_button)
        root.addLayout(header)

        middle = QHBoxLayout()
        middle.setSpacing(16)
        visual_panel = QWidget()
        visual_panel.setObjectName("panel")
        visual_layout = QVBoxLayout(visual_panel)
        visual_layout.setContentsMargins(12, 12, 12, 12)
        self.visualizer = VoiceVisualizer()
        visual_layout.addWidget(self.visualizer, 1)
        state_row = QHBoxLayout()
        self.state_label = QLabel(tr("wake_hint", self.language))
        self.state_label.setObjectName("subtle")
        self.state_label.setAlignment(Qt.AlignCenter)
        state_row.addWidget(self.state_label)
        visual_layout.addLayout(state_row)
        middle.addWidget(visual_panel, 3)
        self.dashboard = DashboardPanel(language=self.language)
        middle.addWidget(self.dashboard, 2)
        root.addLayout(middle, 3)

        self.conversation = ConversationPanel(language=self.language)
        self.conversation.setMaximumHeight(240)
        root.addWidget(self.conversation, 2)

        input_row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText(tr("input_placeholder", self.language))
        self.input.returnPressed.connect(self.send_command)
        input_row.addWidget(self.input, 1)
        self.send_button = QPushButton(tr("send", self.language))
        self.send_button.setObjectName("primary")
        self.send_button.clicked.connect(self.send_command)
        input_row.addWidget(self.send_button)
        self.wake_button = QPushButton(tr("wake", self.language))
        self.wake_button.clicked.connect(self.wake_now)
        input_row.addWidget(self.wake_button)
        self.pause_button = QPushButton(tr("pause", self.language))
        self.pause_button.clicked.connect(self.toggle_pause)
        input_row.addWidget(self.pause_button)
        self.yes_button = QPushButton(tr("yes", self.language))
        self.yes_button.setObjectName("primary")
        self.yes_button.hide()
        self.yes_button.clicked.connect(lambda: self.send_command("yes"))
        input_row.addWidget(self.yes_button)
        self.no_button = QPushButton(tr("no", self.language))
        self.no_button.setObjectName("danger")
        self.no_button.hide()
        self.no_button.clicked.connect(lambda: self.send_command("no"))
        input_row.addWidget(self.no_button)
        root.addLayout(input_row)

    def _connect_events(self) -> None:
        self.context.bus.subscribe("*", self.bridge.forward)
        self.bridge.event_received.connect(self.on_event)

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(make_icon(), self)
        self.tray.setToolTip(tr("window_title", self.language))
        menu = QMenu()
        self.tray_show_action = QAction(tr("show_hide", self.language), self,
                                        triggered=self.toggle_visibility)
        self.tray_wake_action = QAction(tr("wake_label", self.language), self,
                                        triggered=self.wake_now)
        self.tray_settings_action = QAction(tr("settings", self.language), self,
                                            triggered=self.open_settings)
        self.tray_quit_action = QAction(tr("quit", self.language), self, triggered=self.close)
        menu.addAction(self.tray_show_action)
        menu.addAction(self.tray_wake_action)
        menu.addAction(self.tray_settings_action)
        menu.addSeparator()
        menu.addAction(self.tray_quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self.toggle_visibility()
                                    if reason == QSystemTrayIcon.DoubleClick else None)
        self.tray.show()

    def retranslate(self) -> None:
        """Apply the current language to every visible label without a restart."""
        lang = self.language
        self.setWindowTitle(tr("window_title", lang))
        self.tagline.setText(tr("tagline", lang))
        self.settings_button.setText(tr("settings", lang))
        self.status_pill.setText(tr("status_idle", lang))
        self.state_label.setText(tr("wake_hint", lang))
        self.input.setPlaceholderText(tr("input_placeholder", lang))
        self.send_button.setText(tr("send", lang))
        self.wake_button.setText(tr("wake", lang))
        self.pause_button.setText(
            tr("resume" if self.context.assistant.paused else "pause", lang))
        self.yes_button.setText(tr("yes", lang))
        self.no_button.setText(tr("no", lang))
        self.dashboard.set_language(lang)
        self.conversation.set_language(lang)
        if hasattr(self, "tray"):
            self.tray.setToolTip(tr("window_title", lang))
            self.tray_show_action.setText(tr("show_hide", lang))
            self.tray_wake_action.setText(tr("wake_label", lang))
            self.tray_settings_action.setText(tr("settings", lang))
            self.tray_quit_action.setText(tr("quit", lang))
        self._refresh_status()

    # ---------------------------------------------------------------- actions
    def send_command(self, text: str | None = None) -> None:
        command = (text if text is not None else self.input.text()).strip()
        if not command:
            return
        self.input.clear()
        self.conversation.add_message("user", command)
        worker = CommandWorker(self.pipeline, command)
        worker.signals.finished.connect(self.conversation.add_message)
        worker.signals.failed.connect(lambda error: self.conversation.add_message("system", error))
        QThreadPool.globalInstance().start(worker)

    def wake_now(self) -> None:
        self.pipeline.trigger_wake()

    def toggle_pause(self) -> None:
        paused = self.context.assistant.paused
        self.send_command(tr("cmd_resume" if paused else "cmd_pause", self.language))
        self.pause_button.setText(tr("resume" if paused else "pause", self.language))

    def toggle_visibility(self) -> None:
        self.hide() if self.isVisible() else self.show()

    def open_settings(self) -> None:
        dialog = SettingsDialog(self.context.settings, self)
        if dialog.exec():
            self.pipeline.wake.set_phrase(self.context.settings.wake_phrase)
            self.language = self.context.settings.language
            self.retranslate()
            self.conversation.add_message("system", tr("saved", self.language))

    def _refresh_status(self) -> None:
        self.dashboard.update_status(self.context.status())

    def _update_metrics(self) -> None:
        self.dashboard.update_metrics(psutil.cpu_percent(interval=0.1),
                                      psutil.virtual_memory().percent)

    def _update_clock(self) -> None:
        self.dashboard.update_clock(datetime.now().strftime("%H:%M:%S"))

    def on_event(self, topic: str, payload_json: str) -> None:
        try:
            payload = json.loads(payload_json)
        except json.JSONDecodeError:
            payload = {}
        if topic == "state":
            state = str(payload.get("state", "idle"))
            self.visualizer.set_state(state)
            self.status_pill.setText(
                state.upper() + (tr("paused_suffix", self.language)
                                 if self.context.assistant.paused else ""))
            self.status_pill.setProperty("paused", self.context.assistant.paused)
            self.status_pill.setProperty("active", state in {"listening", "speaking"})
            self.status_pill.style().unpolish(self.status_pill)
            self.status_pill.style().polish(self.status_pill)
            self.dashboard.state.set_value(state.upper())
            state_key = {
                "listening": "state_listening",
                "thinking": "state_thinking",
                "speaking": "state_speaking",
            }.get(state, "state_idle")
            self.state_label.setText(tr(state_key, self.language))
        elif topic == "transcript" and payload.get("source") == "voice":
            self.conversation.add_message("user", str(payload.get("text", "")))
        elif topic == "response":
            self.conversation.add_message("assistant", str(payload.get("text", "")))
        elif topic == "confirmation" and payload.get("required"):
            self.conversation.add_message("system", str(payload.get("message", tr("confirm", self.language))))
            self.yes_button.show()
            self.no_button.show()
        elif topic == "confirmation" and not payload.get("required"):
            self.yes_button.hide()
            self.no_button.hide()
        elif topic == "error":
            self.conversation.add_message("system", str(payload.get("message", tr("unknown_error", self.language))))
        elif topic == "interrupted":
            self.state_label.setText(tr("interrupted", self.language))

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API
        self.pipeline.stop()
        event.accept()


def launch_window(context: AppContext, pipeline: VoicePipeline) -> int:
    app = QApplication.instance() or QApplication([])
    app.setApplicationName(APP_DISPLAY_NAME)
    window = MainWindow(context, pipeline)
    window.show()
    pipeline.start()
    return app.exec()
