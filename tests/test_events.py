from core.events import EventBus


def test_subscribe_and_publish():
    bus = EventBus()
    seen = []
    bus.subscribe("state", lambda event: seen.append(event.payload["value"]))
    bus.publish("state", value="listening")
    assert seen == ["listening"]


def test_failing_handler_does_not_break_others():
    bus = EventBus()
    errors = []
    bus.on_error = lambda topic, exc: errors.append(topic)
    seen = []

    def broken(event):
        raise RuntimeError("boom")

    bus.subscribe("test", broken)
    bus.subscribe("test", lambda event: seen.append(1))
    bus.publish("test")
    assert seen == [1] and errors == ["test"]


def test_unsubscribe():
    bus = EventBus()
    seen = []
    handler = lambda event: seen.append(1)
    bus.subscribe("x", handler)
    bus.unsubscribe("x", handler)
    bus.publish("x")
    assert seen == []
