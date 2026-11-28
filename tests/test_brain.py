import json

import pytest
import requests

from config import Settings
from core.brain import Brain


class FakeResponse:
    def __init__(self, payload=None, status=200):
        self.payload = payload or {}
        self.status = status

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError("bad status")

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, chat=None, tags=None):
        self.chat = chat
        self.tags = tags

    def post(self, *args, **kwargs):
        if isinstance(self.chat, Exception):
            raise self.chat
        return FakeResponse(self.chat)

    def get(self, *args, **kwargs):
        if isinstance(self.tags, Exception):
            raise self.tags
        return FakeResponse(self.tags)


def brain_with(chat=None, tags=None):
    brain = Brain(Settings())
    brain.session = FakeSession(chat, tags)
    return brain


def test_status_reachable_and_model_present():
    brain = brain_with(tags={"models": [{"name": "qwen2.5:3b-instruct"}]})
    status = brain.status()
    assert status.reachable and status.model_present


def test_status_unreachable():
    brain = brain_with(tags=requests.ConnectionError("offline"))
    status = brain.status()
    assert not status.reachable and "offline" in status.detail


def test_respond_uses_ollama():
    brain = brain_with(chat={"message": {"content": "Assalomu alaykum!"}})
    assert brain.respond("salom") == "Assalomu alaykum!"


def test_respond_offline_is_honest():
    brain = brain_with(chat=requests.ConnectionError("offline"))
    answer = brain.respond("what time is it", language="en")
    assert "Ollama" in answer and "cannot" in answer.lower()


def test_choose_tool_validates_model_output():
    payload = {"message": {"content": json.dumps(
        {"tool": "system_info", "args": {"level": 50}, "reason": "status"})}}
    result = brain_with(chat=payload).choose_tool("check cpu", [{"name": "system_info"}])
    assert result["tool"] == "system_info" and result["args"]["level"] == 50


def test_choose_tool_rejects_unknown_tool():
    payload = {"message": {"content": json.dumps({"tool": "rm_rf", "args": {}})}}
    assert brain_with(chat=payload).choose_tool("delete all", [{"name": "system_info"}]) is None


def test_choose_tool_handles_invalid_json():
    brain = brain_with(chat={"message": {"content": "not json"}})
    assert brain.choose_tool("hello", [{"name": "system_info"}]) is None
