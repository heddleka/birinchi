"""Scrollable conversation panel with role-styled message bubbles."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from ..i18n import tr

MAX_MESSAGES = 120


class ConversationPanel(QWidget):
    def __init__(self, parent=None, language: str = "uz") -> None:
        super().__init__(parent)
        self.language = language
        self.setObjectName("panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        self.title = QLabel(tr("conversation", self.language))
        self.title.setObjectName("heading")
        layout.addWidget(self.title)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.container = QWidget()
        self.container.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.messages_layout = QVBoxLayout(self.container)
        self.messages_layout.setAlignment(Qt.AlignTop)
        self.messages_layout.setSpacing(8)
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll)
        self._count = 0
        self.add_message("system", tr("welcome", self.language))

    def add_message(self, role: str, text: str) -> None:
        bubble = QFrame()
        bubble.setObjectName(f"bubble_{role if role in {'user', 'assistant', 'system'} else 'system'}")
        bubble.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        inner = QVBoxLayout(bubble)
        inner.setContentsMargins(10, 7, 10, 7)
        prefix = {
            "user": tr("role_user", self.language),
            "assistant": "BIRINCHI",
            "system": tr("role_system", self.language),
        }.get(role, role.upper())
        label = QLabel(f"<b style='color:#5BC9E8;'>{prefix}</b> &nbsp; {text}")
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        inner.addWidget(label)
        self.messages_layout.addWidget(bubble)
        self._count += 1
        while self._count > MAX_MESSAGES:
            item = self.messages_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            self._count -= 1
        self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum())

    def set_language(self, language: str) -> None:
        self.language = language
        self.title.setText(tr("conversation", language))

    def clear(self) -> None:
        while self.messages_layout.count():
            item = self.messages_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._count = 0
