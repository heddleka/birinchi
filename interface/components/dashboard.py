"""Live telemetry and status cards."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QProgressBar, QVBoxLayout, QWidget

from ..i18n import tr


class MetricCard(QFrame):
    def __init__(self, title: str, value: str = "—", meter: bool = False) -> None:
        super().__init__()
        self.setObjectName("panel_alt")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        self.title_label = QLabel(title.upper())
        self.title_label.setObjectName("metric_title")
        layout.addWidget(self.title_label)
        self.value = QLabel(value)
        self.value.setObjectName("metric_value")
        self.value.setWordWrap(True)
        layout.addWidget(self.value)
        self.bar = None
        if meter:
            self.bar = QProgressBar()
            self.bar.setRange(0, 100)
            self.bar.setValue(0)
            layout.addWidget(self.bar)

    def set_value(self, text: str) -> None:
        self.value.setText(str(text))

    def set_title(self, text: str) -> None:
        self.title_label.setText(str(text).upper())

    def set_meter(self, value: float) -> None:
        if self.bar is not None:
            self.bar.setValue(int(max(0, min(100, value))))


class DashboardPanel(QWidget):
    def __init__(self, parent=None, language: str = "uz") -> None:
        super().__init__(parent)
        self.language = language
        self.setObjectName("panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        self.heading = QLabel(tr("telemetry", language))
        self.heading.setObjectName("heading")
        layout.addWidget(self.heading)

        grid = QGridLayout()
        grid.setSpacing(9)
        self.state = MetricCard(tr("metric_state", language), tr("status_idle", language))
        self.mic = MetricCard(tr("metric_mic", language), tr("mic_ready", language))
        self.model = MetricCard(tr("metric_model", language), "—")
        self.cpu = MetricCard(tr("metric_cpu", language), "0%", meter=True)
        self.ram = MetricCard(tr("metric_ram", language), "0%", meter=True)
        self.clock = MetricCard(tr("metric_clock", language), "--:--")
        for index, card in enumerate((self.state, self.mic, self.model, self.cpu, self.ram, self.clock)):
            grid.addWidget(card, index // 2, index % 2)
        layout.addLayout(grid)
        layout.addStretch(1)
        self.hint = QLabel(f"{tr('wake_label', language)}: “Hey Birinchi”  ·  "
                           f"{tr('powered', language)}")
        self.hint.setObjectName("subtle")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

    def update_metrics(self, cpu: float, ram: float) -> None:
        self.cpu.set_value(f"{cpu:.0f}%")
        self.cpu.set_meter(cpu)
        self.ram.set_value(f"{ram:.0f}%")
        self.ram.set_meter(ram)

    def update_status(self, status: dict) -> None:
        self._last_status = dict(status)
        state = str(status.get("state", "idle")).upper()
        self.state.set_value(state)
        paused = bool(status.get("paused", False))
        self.mic.set_value(tr("mic_paused", self.language) if paused
                           else tr("mic_listening", self.language))
        model = str(status.get("model", "—"))
        reachable = bool(status.get("ollama_reachable", False))
        self.model.set_value(model if reachable else f"{model}\n{tr('ollama_offline', self.language)}")
        self.hint.setText(f"{tr('wake_label', self.language)}: “{status.get('wake_phrase', 'hey birinchi')}” · "
                          f"{tr('model_ready' if status.get('model_present') else 'model_missing', self.language)}")

    def set_language(self, language: str) -> None:
        """Switch all telemetry labels to another language immediately."""
        self.language = language
        self.heading.setText(tr("telemetry", language))
        titles = {
            "state": "metric_state", "mic": "metric_mic", "model": "metric_model",
            "cpu": "metric_cpu", "ram": "metric_ram", "clock": "metric_clock",
        }
        for attribute, key in titles.items():
            getattr(self, attribute).set_title(tr(key, language))
        self.hint.setText(f"{tr('wake_label', language)}: “Hey Birinchi”  ·  "
                          f"{tr('powered', language)}")
        if getattr(self, "_last_status", None):
            self.update_status(self._last_status)

    def update_clock(self, text: str) -> None:
        self.clock.set_value(text)
