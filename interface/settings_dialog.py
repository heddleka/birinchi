"""Settings dialog that edits the same live Settings object used by the engine."""

from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFormLayout, QLabel, QLineEdit)

from config import Settings

from .i18n import tr


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        lang = settings.language
        self.setWindowTitle(tr("dialog_title", lang))
        self.setMinimumWidth(520)
        form = QFormLayout(self)

        self.wake = QLineEdit(settings.wake_phrase)
        form.addRow(tr("wake_phrase", lang), self.wake)
        self.language = QComboBox()
        self.language.addItems(settings.supported_languages)
        self.language.setCurrentText(settings.language)
        form.addRow(tr("language", lang), self.language)
        self.model = QLineEdit(settings.model)
        form.addRow(tr("ollama_model", lang), self.model)
        self.host = QLineEdit(settings.ollama_host)
        form.addRow(tr("ollama_host", lang), self.host)
        self.stt = QComboBox()
        self.stt.addItems(["tiny", "base", "small", "medium"])
        self.stt.setCurrentText(settings.stt_model)
        form.addRow(tr("speech_model", lang), self.stt)
        self.voice = QLineEdit(settings.tts_voice)
        self.voice.setPlaceholderText(tr("voice_auto_hint", lang))
        form.addRow(tr("piper_voice", lang), self.voice)
        self.sensitivity = QDoubleSpinBox()
        self.sensitivity.setRange(0.1, 10.0)
        self.sensitivity.setSingleStep(0.1)
        self.sensitivity.setValue(settings.mic_sensitivity)
        form.addRow(tr("mic_sensitivity", lang), self.sensitivity)
        self.silence = QDoubleSpinBox()
        self.silence.setRange(0.2, 5.0)
        self.silence.setSingleStep(0.1)
        self.silence.setValue(settings.silence_timeout)
        form.addRow(tr("silence_timeout", lang), self.silence)

        self.speak = QCheckBox(tr("speak_responses", lang))
        self.speak.setChecked(settings.speak_responses)
        form.addRow("", self.speak)
        self.barge = QCheckBox(tr("barge_in", lang))
        self.barge.setChecked(settings.barge_in)
        form.addRow("", self.barge)
        self.confirm = QCheckBox(tr("confirm_destructive", lang))
        self.confirm.setChecked(settings.confirm_destructive)
        form.addRow("", self.confirm)

        note = QLabel(tr("settings_path", lang) + str(settings.config_path))
        form.addRow(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText(tr("save", lang))
        buttons.button(QDialogButtonBox.Cancel).setText(tr("cancel", lang))
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _save(self) -> None:
        self.settings.update({
            "wake_phrase": self.wake.text(),
            "language": self.language.currentText(),
            "model": self.model.text(),
            "ollama_host": self.host.text(),
            "stt_model": self.stt.currentText(),
            "tts_voice": self.voice.text(),
            "mic_sensitivity": self.sensitivity.value(),
            "silence_timeout": self.silence.value(),
            "speak_responses": self.speak.isChecked(),
            "barge_in": self.barge.isChecked(),
            "confirm_destructive": self.confirm.isChecked(),
        })
        self.settings.save()
        self.accept()
