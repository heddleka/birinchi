from config import Settings
from core.brain import Brain, detect_language
from core.planner import Planner
from core.router import IntentRouter, strip_wake_phrase
from core.tooling import ToolRegistry


class FakeBrain:
    def __init__(self, candidate=None):
        self.candidate = candidate

    def choose_tool(self, text, schemas):
        return self.candidate

    def respond(self, text, context=None, language=""):
        return "mock response"

    def language(self, text):
        return "en"


class FakeMemory:
    def __init__(self, shortcuts=None):
        self._shortcuts = shortcuts or []

    def shortcuts(self):
        return self._shortcuts


def make_router(candidate=None, shortcuts=None):
    registry = ToolRegistry()
    for name in ("open_application", "system_info", "search_web", "sleep_system"):
        registry.register(type("T", (), {"name": name, "schema": lambda self: {"name": self.name}})())
    return IntentRouter(Settings(), FakeBrain(candidate), FakeMemory(shortcuts), registry)


def test_strip_wake_phrase():
    assert strip_wake_phrase("Hey Birinchi, open firefox", "hey birinchi") == "open firefox"
    assert strip_wake_phrase("Birinchi: what time", "hey birinchi") == "what time"


def test_safety_rules_win():
    router = make_router()
    assert router.classify("Hey Birinchi, stop listening").tool == "pause_listening"
    assert router.classify("eshitishni to‘xtat").tool == "pause_listening"
    assert router.classify("eshitishni davom ettir").tool == "resume_listening"
    assert router.classify("yo‘q").tool == "cancel_action"
    assert router.classify("Birinchi, sleep mode").tool == "sleep_system"
    assert router.classify("yes").tool == "confirm_action"
    assert router.classify("cancel").tool == "cancel_action"
    assert router.classify("restart the computer").tool == "restart_system"
    assert router.classify("shut down the computer").tool == "shutdown_system"


def test_application_and_system_rules():
    router = make_router()
    assert router.classify("open firefox").tool == "open_application"
    assert router.classify("close the file manager").args["name"] == "file manager"
    assert router.classify("set volume to 45").args["level"] == "45"
    assert router.classify("show cpu usage").tool == "system_info"


def test_browser_and_file_rules():
    router = make_router()
    assert router.classify("search the web for python tips").args["query"] == "python tips"
    assert router.classify("go to example.com").tool == "open_website"
    assert router.classify("create folder named ProjectX").args["path"].endswith("ProjectX")
    assert router.classify("find file report").tool == "search_files"
    assert router.classify("move notes.txt to Documents").tool == "move_file"


def test_memory_rules_and_shortcuts():
    router = make_router(shortcuts=[{"phrase": "focus mode", "action": "open code"}])
    assert router.classify("remember that I like tea").tool == "remember_fact"
    assert router.classify("focus mode").tool == "open_application"


def test_llm_fallback_and_conversation():
    router = make_router(candidate={"tool": "system_info", "args": {}, "reason": "cpu"})
    assert router.classify("how is the machine doing?").source == "llm"
    plain = make_router()
    assert plain.classify("tell me a story").tool == "conversation"


def test_planner_splits_multi_step():
    router = make_router()
    plan = Planner(router).plan("open firefox then check cpu")
    assert plan.is_multi_step
    assert [step.tool for step in plan.steps] == ["open_application", "system_info"]
    assert "→" in plan.describe()


def test_language_detection():
    assert detect_language("mening kompyuterim qanday ishlayapti") == "uz"
    assert detect_language("как дела, компьютер") == "ru"
    assert detect_language("please open the browser") == "en"
