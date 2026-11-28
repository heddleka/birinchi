"""Live telemetry and status cards."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QProgressBar, QVBoxLayout, QWidget


class MetricCard(QFrame):
    def __init__(self, title: str, value: str = "—", meter: bool = False) -> None:
        super().__init__()
        self.setObjectName("panel_alt")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        label = QLabel(title.upper())
        label.setObjectName("metric_title")
        layout.addWidget(label)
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

    def set_meter(self, value: float) -> None:
        if self.bar is not None:
            self.bar.setValue(int(max(0, min(100, value))))


class DashboardPanel(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        heading = QLabel("SYSTEM TELEMETRY")
        heading.setObjectName("heading")
        layout.addWidget(heading)

        grid = QGridLayout()
        grid.setSpacing(9)
        self.state = MetricCard("Assistant state", "IDLE")
        self.mic = MetricCard("Microphone", "READY")
        self.model = MetricCard("AI model", "—")
        self.cpu = MetricCard("CPU load", "0%", meter=True)
        self.ram = MetricCard("Memory", "0%", meter=True)
        self.clock = MetricCard("Local time", "--:--")
        for index, card in enumerate((self.state, self.mic, self.model, self.cpu, self.ram, self.clock)):
            grid.addWidget(card, index // 2, index % 2)
        layout.addLayout(grid)
        layout.addStretch(1)
        self.hint = QLabel("Wake: “Hey Birinchi”  ·  Powered by local Ollama")
        self.hint.setObjectName("subtle")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

    def update_metrics(self, cpu: float, ram: float) -> None:
        self.cpu.set_value(f"{cpu:.0f}%")
        self.cpu.set_meter(cpu)
        self.ram.set_value(f"{ram:.0f}%")
        self.ram.set_meter(ram)

    def update_status(self, status: dict) -> None:
        state = str(status.get("state", "idle")).upper()
        self.state.set_value(state)
        paused = bool(status.get("paused", False))
        self.mic.set_value("PAUSED" if paused else "LISTENING")
        model = str(status.get("model", "—"))
        reachable = bool(status.get("ollama_reachable", False))
        self.model.set_value(model if reachable else f"{model}\n(OLLAMA OFFLINE)")
        self.hint.setText(f"Wake: “{status.get('wake_phrase', 'hey birinchi')}” · "
                          f"{'Model ready' if status.get('model_present') else 'Model not loaded'}")

    def update_clock(self, text: str) -> None:
        self.clock.set_value(text)
