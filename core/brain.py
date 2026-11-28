"""Local AI reasoning via Ollama with an honest offline fallback."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

import requests

from config import Settings
from .security import SecurityPolicy

SYSTEM_PROMPT = """You are Birinchi, a concise, respectful personal AI assistant.
The user addresses you as 'sir'. Default greeting: "I'm listening, sir."
Answer in the user's language (Uzbek, English or Russian). Be brief and practical.
You may request computer actions only by returning the requested tool name and
arguments. Never claim an action succeeded unless a tool result confirmed it.
Never reveal passwords, keys or private data. Never suggest destructive commands.
"""


@dataclass
class BrainStatus:
    reachable: bool
    model_present: bool
    model: str
    detail: str = ""


def detect_language(text: str) -> str:
    """Lightweight language detection for Uzbek, Russian and English."""
    sample = text.lower()
    uz_markers = ("men", "siz", "assalomu", "ilhom", "qanday", "nima", "och", "yop", "keyin", "menga", "buyruq")
    ru_markers = ("привет", "как", "что", "открой", "закрой", "включи", "выключи", "пожалуйста", "мне", "это")
    en_markers = ("hello", "please", "open", "close", "what", "how", "the", "my", "show", "start")
    scores = {
        "uz": sum(1 for marker in uz_markers if re.search(rf"\b{marker}\b", sample)),
        "ru": sum(1 for marker in ru_markers if marker in sample),
        "en": sum(1 for marker in en_markers if re.search(rf"\b{marker}\b", sample)),
    }
    winner = max(scores, key=scores.get)
    return winner if scores[winner] else "en"


class Brain:
    """Talk to a locally running Ollama server; degrade gracefully when absent."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.session = requests.Session()

    def status(self) -> BrainStatus:
        try:
            response = self.session.get(f"{self.settings.ollama_host}/api/tags", timeout=2.0)
            response.raise_for_status()
            names = [model.get("name", "") for model in response.json().get("models", [])]
            base = self.settings.model.split(":")[0]
            present = any(name == self.settings.model or name.startswith(base + ":") for name in names)
            return BrainStatus(True, present, self.settings.model,
                               "" if present else f"Model '{self.settings.model}' is not pulled")
        except (requests.RequestException, ValueError) as exc:
            base = self.settings.model.split(":")[0]
            return BrainStatus(False, False, self.settings.model,
                               f"Ollama is not reachable at {self.settings.ollama_host}: {exc}")

    def _chat(self, messages: list[dict[str, str]], schema: dict[str, Any] | None = None,
              timeout: float | None = None) -> str | None:
        payload: dict[str, Any] = {
            "model": self.settings.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": self.settings.temperature},
        }
        if schema is not None:
            payload["format"] = schema
        try:
            response = self.session.post(
                f"{self.settings.ollama_host}/api/chat", json=payload,
                timeout=timeout or self.settings.request_timeout,
            )
            response.raise_for_status()
            content = response.json().get("message", {}).get("content", "")
            return str(content).strip() or None
        except (requests.RequestException, ValueError, KeyError):
            return None

    def respond(self, text: str, context: list[dict[str, str]] | None = None,
                language: str = "") -> str:
        language = language or detect_language(text) or self.settings.language
        lang_name = {"uz": "Uzbek", "en": "English", "ru": "Russian"}.get(language, language)
        messages: list[dict[str, str]] = [
            {"role": "system", "content": f"{SYSTEM_PROMPT}\nReply in {lang_name}."}
        ]
        for item in (context or [])[-self.settings.context_messages:]:
            if item.get("role") in {"user", "assistant"}:
                messages.append({"role": item["role"], "content": str(item.get("content", ""))[:4000]})
        messages.append({"role": "user", "content": text})
        content = self._chat(messages)
        if content:
            return content
        return self._offline_response(text, language)

    @staticmethod
    def _offline_response(text: str, language: str) -> str:
        note = {
            "uz": "Men hozir Ollama modeliga ulana olmayapman. Iltimos, 'ollama serve' ni ishga tushiring va modelni yuklang.",
            "ru": "Сейчас я не могу подключиться к модели Ollama. Запустите 'ollama serve' и загрузите модель.",
        }.get(language, "I cannot reach the local Ollama model right now. Please start 'ollama serve' and pull the configured model.")
        short = SecurityPolicy.redact(str(text))[:120]
        return f"{note} I heard: “{short}”"

    def choose_tool(self, text: str, schemas: list[dict[str, Any]]) -> dict[str, Any] | None:
        """Ask the model for a structured tool choice; validate the result."""
        if not schemas:
            return None
        tool_names = [str(schema.get("name")) for schema in schemas]
        schema = {
            "type": "object",
            "properties": {
                "tool": {"type": "string", "enum": tool_names + ["none"]},
                "args": {"type": "object"},
                "reason": {"type": "string"},
            },
            "required": ["tool", "args"],
        }
        messages = [
            {"role": "system", "content":
                "Select one tool for the user's request. Return JSON only. "
                "Use 'none' with empty args for ordinary conversation. "
                "Arguments must be literal values, never shell commands."},
            {"role": "user", "content": f"Tools:\n{json.dumps(schemas, ensure_ascii=False)}\n\nRequest: {text}"},
        ]
        raw = self._chat(messages, schema=schema, timeout=min(self.settings.request_timeout, 25.0))
        if not raw:
            return None
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", raw, re.S)
            if not match:
                return None
            try:
                parsed = json.loads(match.group(0))
            except json.JSONDecodeError:
                return None
        if not isinstance(parsed, dict):
            return None
        name = parsed.get("tool")
        args = parsed.get("args")
        if name not in tool_names or not isinstance(args, dict):
            return None
        cleaned = {key: value for key, value in args.items()
                   if isinstance(value, (str, int, float, bool))}
        return {"tool": name, "args": cleaned, "reason": str(parsed.get("reason", ""))}
