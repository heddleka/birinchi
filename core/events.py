"""Thread-safe in-process event bus used to decouple voice, brain and UI."""

from __future__ import annotations

import threading
import traceback
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

Handler = Callable[["Event"], None]


@dataclass
class Event:
    topic: str
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = ""

    def __post_init__(self) -> None:
        self.topic = str(self.topic).strip().lower()


class EventBus:
    """Simple pub/sub bus. Handlers never break publishing when they fail."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)
        self._lock = threading.RLock()
        self.on_error: Callable[[str, Exception], None] | None = None

    def subscribe(self, topic: str, handler: Handler) -> None:
        topic = topic.lower()
        with self._lock:
            if handler not in self._handlers[topic]:
                self._handlers[topic].append(handler)

    def unsubscribe(self, topic: str, handler: Handler) -> None:
        with self._lock:
            handlers = self._handlers.get(topic.lower(), [])
            if handler in handlers:
                handlers.remove(handler)

    def publish(self, topic: str, **payload: Any) -> Event:
        event = Event(topic=topic, payload=payload)
        with self._lock:
            handlers = list(self._handlers.get(event.topic, []))
            handlers += list(self._handlers.get("*", []))
        for handler in handlers:
            try:
                handler(event)
            except Exception as exc:  # isolate UI/plugin failures
                if self.on_error:
                    self.on_error(event.topic, exc)
                else:
                    traceback.print_exc()
        return event

    def handler_count(self, topic: str) -> int:
        with self._lock:
            return len(self._handlers.get(topic.lower(), []))
