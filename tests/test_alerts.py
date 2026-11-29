import json

from sentinel.core.events import Event
from sentinel.io import alerts
from sentinel.io.alerts import AlertDispatcher


def test_alert_dispatcher_filters_and_sends_local_webhook_and_command(monkeypatch):
    requests = []
    commands = []

    def fake_webhook(url, payload):
        requests.append((url, payload))

    def fake_run(command, **kwargs):
        commands.append((command, kwargs))

    monkeypatch.setattr(alerts, "post_local_webhook", fake_webhook)
    monkeypatch.setattr(alerts.subprocess, "run", fake_run)
    dispatcher = AlertDispatcher(
        "http://127.0.0.1:8080/alert",
        ["sentinel-notify", "--event"],
        levels=["ALERTE"],
        event_types=["zone_intrusion"],
    )
    try:
        assert not dispatcher.emit(Event("line_crossing", "ALERTE", "ignored"))
        assert not dispatcher.emit(Event("zone_intrusion", "INFO", "ignored"))
        event = Event("zone_intrusion", "ALERTE", "perimeter entered", track_id="TGT-002")
        assert dispatcher.emit(event)
        dispatcher.pending.join()
    finally:
        dispatcher.close()

    assert len(requests) == len(commands) == 1
    url, payload = requests[0]
    assert url == "http://127.0.0.1:8080/alert"
    assert payload["track_id"] == "TGT-002"
    command, options = commands[0]
    assert command[:2] == ["sentinel-notify", "--event"]
    assert json.loads(command[-1])["type"] == "zone_intrusion"
    assert options["shell"] is False


def test_webhook_redirects_are_not_followed():
    handler = alerts._NoRedirect()
    assert handler.redirect_request(None, None, 302, "Found", {}, "http://example.com") is None


def test_alert_dispatcher_is_disabled_without_outputs():
    dispatcher = AlertDispatcher()
    assert not dispatcher.emit(Event("zone_intrusion", "ALERTE", "ignored"))
    dispatcher.close()
