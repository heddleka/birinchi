"""Deterministic-first command routing with an LLM fallback."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .brain import Brain, detect_language


@dataclass
class Intent:
    tool: str
    args: dict[str, Any] = field(default_factory=dict)
    confidence: float = 1.0
    source: str = "rule"
    raw_text: str = ""

    @property
    def is_conversation(self) -> bool:
        return self.tool == "conversation"


Rule = tuple[str, re.Pattern[str], str, Callable[[re.Match[str]], dict[str, Any]] | None]


def _arg(*names: str) -> Callable[[re.Match[str]], dict[str, Any]]:
    def extractor(match: re.Match[str]) -> dict[str, Any]:
        return {name: match.group(name).strip().strip("'\"") for name in names}
    return extractor


def _clean_named(value: str) -> str:
    value = re.sub(r"^(?:the|my|a|an)\s+", "", value.strip(), flags=re.I)
    return value.strip(" .'\"!")


RULES: list[Rule] = [
    ("pause", re.compile(r"^(?:stop listening|pause listening|stop (?:the )?microphone|"
                         r"don't listen|quit listening|eshitishni (?:to['‘’]?xtat|toxtat)|"
                         r"tinglashni to['‘’]?xtat|перестань слушать)", re.I), "pause_listening", None),
    ("resume", re.compile(r"^(?:resume|start listening|continue listening|keep listening|"
                          r"eshitishni davom ettir|продолжай слушать)", re.I), "resume_listening", None),
    ("restart_assistant", re.compile(r"^(?:restart (?:yourself|birinchi|assistant)|"
                                     r"qayta (?:ishga tush|boshlan)|перезапусти(?:сь|idir))", re.I),
     "restart_assistant", None),
    ("shutdown_assistant", re.compile(r"^(?:shut down (?:yourself|birinchi|assistant)|"
                                      r"exit birinchi|quit birinchi|birinchidan chiq|"
                                      r"выключи себя)", re.I), "shutdown_assistant", None),
    ("confirm", re.compile(r"^(?:yes|yeah|yep|ok|okay|confirm|do it|go ahead|proceed|"
                           r"ha|xa|tasdiqlayman|да|подтверждаю)\b", re.I), "confirm_action", None),
    ("cancel", re.compile(r"^(?:no|nope|cancel|never mind|forget it|abort|stop that|"
                          r"yo['‘’]?q|bekor qil|нет|отмена)\b", re.I), "cancel_action", None),
    ("sleep", re.compile(r"\b(?:sleep mode|go to sleep|put (?:the )?(?:pc|computer|laptop) to sleep|"
                         r"suspend (?:the )?(?:pc|computer|laptop)?|uxlash rejimi|uyqu rejimi|"
                         r"kompyuterni uxlat|спящий режим|усыпи computer)\b", re.I), "sleep_system", None),
    ("restart_system", re.compile(r"^(?:restart|reboot) (?:the )?(?:computer|laptop|pc|system)\b|"
                                  r"^restart\b(?! (?:yourself|birinchi|assistant))|"
                                  r"kompyuterni qayta ishga tushir|перезагрузи (?:компьютер|ноутбук)", re.I),
     "restart_system", None),
    ("shutdown_system", re.compile(r"^shut ?down (?:the )?(?:computer|laptop|pc|system)\b|"
                                   r"^power ?off (?:the )?(?:computer|laptop|pc)?\b|"
                                   r"kompyuterni o['‘’]?chir|выключи (?:компьютер|ноутбук)", re.I),
     "shutdown_system", None),
    ("lock", re.compile(r"\block (?:the )?screen\b|ekranni qulfla|заблокируй экран", re.I),
     "lock_screen", None),
    ("set_volume", re.compile(r"(?:set|change) (?:the )?volume (?:to )?(\d{1,3})\s*percent?\b|"
                              r"\bvolume (?:to )?(\d{1,3})\b|ovozni (\d{1,3})|"
                              r"громкость (?:на )?(\d{1,3})", re.I), "set_volume",
     lambda m: {"level": next(g for g in m.groups() if g is not None)}),
    ("get_volume", re.compile(r"\b(?:what(?:'s| is)? (?:the )?volume|volume level|"
                              r"ovoz qancha|какая громкость)\b", re.I), "get_volume", None),
    ("set_brightness", re.compile(r"(?:set|change) (?:the )?brightness (?:to )?(\d{1,3})\b|"
                                  r"\bbrightness (?:to )?(\d{1,3})\b|"
                                  r"yorug'likni (\d{1,3})|яркость (?:на )?(\d{1,3})", re.I),
     "set_brightness", lambda m: {"level": next(g for g in m.groups() if g is not None)}),
    ("get_brightness", re.compile(r"\b(?:what(?:'s| is)? (?:the )?brightness|yorug'lik qancha|"
                                  r"какая яркость)\b", re.I), "get_brightness", None),
    ("network", re.compile(r"\b(?:network status|internet status|is (?:the )?internet (?:up|working)|"
                           r"tarmoq holati|интернет работает)\b", re.I), "network_status", None),
    ("system_info", re.compile(r"\b(?:cpu|ram|memory usage|storage|disk space|battery|"
                               r"system (?:status|info|health)|resurslar|"
                               r"процессор|память|батарея)\b", re.I), "system_info", None),
    ("explain_command", re.compile(r"^(?:explain (?:this )?command|what does .* do)\s*[:\-]?\s*(.+)$", re.I),
     "explain_command", lambda m: {"command": m.group(1)}),
    ("run_command", re.compile(r"^(?:run (?:a )?(?:validated )?command|execute command)\s*[:\-]?\s*(.+)$", re.I),
     "run_command", lambda m: {"command": m.group(1)}),
    ("search_web", re.compile(r"^(?:search (?:the web|the internet|google)?\s*(?:for)?|"
                              r"google|find on the web|internetdan qidir|"
                              r"найди в интернете)\s+(.+)$", re.I),
     "search_web", lambda m: {"query": m.group(1)}),
    ("open_website", re.compile(r"^(?:open|visit|go to|browse)\s+(?:website|site|url)?\s*"
                                r"((?:https?://|www\.)?[\w.-]+\.[a-z]{2,}(?:/\S*)?)$", re.I),
     "open_website", lambda m: {"url": m.group(1)}),
    ("open_new_tab", re.compile(r"^open (?:a )?new tab(?: with| to)?\s+(.+)$", re.I),
     "open_new_tab", lambda m: {"url": m.group(1)}),
    ("close_application", re.compile(r"^(?:close|quit|kill|exit|yop|o'chir|закрой)\s+(.+)$", re.I),
     "close_application", lambda m: {"name": _clean_named(m.group(1))}),
    ("switch_application", re.compile(r"^(?:switch to|focus|bring up|almashtir|переключись на)\s+(.+)$", re.I),
     "switch_application", lambda m: {"name": _clean_named(m.group(1))}),
    ("application_status", re.compile(r"^(?:is|are)\s+(.+?)\s+running\?$|"
                                      r"^application status(?:\s+(.+))?$", re.I),
     "application_status", lambda m: {"name": _clean_named(m.group(2) or m.group(1) or "")}),
    ("create_folder", re.compile(r"^(?:create|make|new)\s+(?:a\s+)?folder\s+(?:named\s+|called\s+)?(.+)$", re.I),
     "create_folder", lambda m: {"path": str(Path.home() / _clean_named(m.group(1)))}),
    ("read_file", re.compile(r"^(?:read|open|show)\s+(?:the\s+)?(?:text\s+)?file\s+(.+)$", re.I),
     "read_file", lambda m: {"path": m.group(1)}),
    ("search_files", re.compile(r"^(?:find|search)\s+(?:for\s+)?(?:a\s+|the\s+)?(?:file|files)\s+(.+)$", re.I),
     "search_files", lambda m: {"query": m.group(1)}),
    ("move_file", re.compile(r"^(?:move|transfer)\s+(.+?)\s+to\s+(.+)$", re.I),
     "move_file", lambda m: {"source": m.group(1), "destination": m.group(2)}),
    ("rename_file", re.compile(r"^rename\s+(.+?)\s+to\s+(.+)$", re.I),
     "rename_file", lambda m: {"path": m.group(1), "new_name": m.group(2)}),
    ("organize_folder", re.compile(r"^organi[sz]e\s+(?:the\s+)?(?:folder\s+)?(.+)$", re.I),
     "organize_folder", lambda m: {"path": m.group(1)}),
    ("trash_file", re.compile(r"^(?:trash|delete|remove)\s+(?:the\s+)?(?:file\s+)?(.+)$", re.I),
     "trash_file", lambda m: {"path": m.group(1)}),
    ("remember", re.compile(r"^(?:remember(?: that)?|note that|eslab qol|запомни)\s+(.+)$", re.I),
     "remember_fact", lambda m: {"text": m.group(1)}),
    ("inspect_memory", re.compile(r"^(?:what do you remember|show (?:my )?memories|list memories|"
                                  r"memorlarni ko'rsat|покажи воспоминания)\b", re.I),
     "inspect_memory", None),
    ("forget", re.compile(r"^forget\s+(.+)$", re.I), "forget_memory", lambda m: {"search": m.group(1)}),
    ("add_note", re.compile(r"^(?:note that|write (?:a )?note|save (?:a )?note|"
                            r"eslatma yoz|запиши заметку)\s+(.+)$", re.I),
     "add_note", lambda m: {"text": m.group(1)}),
    ("add_todo", re.compile(r"^(?:add (?:a )?todo|add (?:a )?task|remind me to|"
                            r"vazifa qo'sh|добавь задачу)\s+(.+)$", re.I),
     "add_todo", lambda m: {"text": m.group(1)}),
    ("list_todos", re.compile(r"^(?:list (?:my )?(?:todos|tasks)|what are my tasks|"
                              r"vazifalarim|список задач)\b", re.I), "list_todos", None),
    ("git_status", re.compile(r"^(?:git status|show git status|project status)\b", re.I),
     "git_status", None),
    ("open_application", re.compile(r"^(?:open|launch|start|run)\s+(?:the\s+|an?\s+)?"
                                    r"(?:application|app|program)?\s*(.+)$", re.I),
     "open_application", lambda m: {"name": _clean_named(m.group(1))}),
]


def strip_wake_phrase(text: str, wake_phrase: str) -> str:
    result = str(text).strip()
    pattern = re.compile(r"^(?:hey|hi|ok|okay)?\s*" + re.escape(wake_phrase.split()[-1]) +
                         r"\s*[,:!.-]*\s*", re.I)
    result = pattern.sub("", result)
    return result.strip(" ,.!?:-")


class IntentRouter:
    def __init__(self, settings, brain: Brain | None = None, memory=None, registry=None) -> None:
        self.settings = settings
        self.brain = brain
        self.memory = memory
        self.registry = registry

    def classify(self, text: str, depth: int = 0) -> Intent:
        raw = str(text).strip()
        normalized = strip_wake_phrase(raw, self.settings.wake_phrase)
        if not normalized:
            return Intent("conversation", raw_text=raw)

        if depth == 0 and self.memory:
            for shortcut in self.memory.shortcuts():
                if normalized.lower() == shortcut["phrase"].lower():
                    return self.classify(shortcut["action"], depth=depth + 1)

        for name, pattern, tool, extractor in RULES:
            match = pattern.search(normalized)
            if not match:
                continue
            args = extractor(match) if extractor else {}
            confidence = 0.95 if match.start() == 0 else 0.85
            return Intent(tool, args, confidence, f"rule:{name}", raw_text=raw)

        if self.brain and self.registry:
            candidate = self.brain.choose_tool(normalized, self.registry.schemas())
            if candidate and candidate["tool"] in self.registry.names:
                return Intent(candidate["tool"], candidate["args"], 0.7, "llm", raw_text=raw)

        return Intent("conversation", {"text": normalized}, 0.5, "default", raw_text=raw)

    def language(self, text: str) -> str:
        return detect_language(text) if self.settings.language_detection else self.settings.language
