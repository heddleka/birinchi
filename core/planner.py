"""Small deterministic planner for multi-step requests."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .router import Intent, IntentRouter

SPLIT_PATTERN = re.compile(
    r"\s*(?:,\s*then\s+|,\s*after that\s+|\bthen\b|\band then\b|\bafter that\b|"
    r"\bkeyin\b|\bshundan keyin\b|\band keyin\b|\bзатем\b|\bпотом\b|;)\s*",
    re.I,
)


@dataclass
class Plan:
    steps: list[Intent]
    raw_text: str

    @property
    def is_multi_step(self) -> bool:
        return len(self.steps) > 1

    def describe(self) -> str:
        if not self.steps:
            return "Nothing to do."
        return " → ".join(step.tool for step in self.steps)


class Planner:
    def __init__(self, router: IntentRouter, max_steps: int = 5) -> None:
        self.router = router
        self.max_steps = max_steps

    def plan(self, text: str) -> Plan:
        segments = [part.strip() for part in SPLIT_PATTERN.split(str(text)) if part.strip()]
        if not segments:
            segments = [str(text).strip()]
        steps = [self.router.classify(segment) for segment in segments[:self.max_steps]]
        return Plan(steps=steps, raw_text=text)
