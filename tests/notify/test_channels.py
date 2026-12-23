import json
import threading
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from autoalarms.notify import channels
from autoalarms.notify.message import Delivery, Message, Tone, load

FIRED = Message(
    title="db<1>: cpu alarm",
    tone=Tone.CRITICAL,
    text="CPU & more <b>",
    facts=(("Region", "eu-west-1"),),
    link="https://example.com/a?b=1&c=2",
)


@pytest.fixture
def server():
    """A real HTTP server that answers with ``server.status``."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            self.server.received.append(json.loads(body))
            self.send_response(self.server.status)
            self.end_headers()

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.status, server.received = 200, []
    server.url = f"http://127.0.0.1:{server.server_port}/SECRET"
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    yield server
    server.shutdown()
    thread.join()
    server.server_close()


@pytest.mark.parametrize("status", [200, 202, 204])
def test_accepted(server, status):
    server.status = status
    channels.post(server.url, {"a": 1})
    assert server.received == [{"a": 1}]


@pytest.mark.parametrize(
    ("status", "temporary"), [(400, False), (404, False), (429, True), (500, True), (503, True)]
)
def test_refused(server, status, temporary):
    server.status = status
    with pytest.raises(channels.DeliveryError, match=str(status)) as caught:
        channels.post(server.url, {})
    assert caught.value.temporary is temporary


@pytest.mark.parametrize(
    ("url", "temporary"),
    [("http://127.0.0.1:1/SECRET", True), ("http://exa mple/SECRET\n", False), ("SECRET", False)],
)
def test_no_failure_ever_shows_the_url(url, temporary):
    with pytest.raises(channels.DeliveryError) as caught:
        channels.post(url, {})
    assert caught.value.temporary is temporary
    assert "SECRET" not in "".join(traceback.format_exception(caught.value))
    assert caught.value.__context__ is None


@pytest.fixture
def sent(monkeypatch):
    calls = []
    monkeypatch.setattr(channels, "post", lambda url, payload: calls.append((url, payload)))
    return calls


def test_teams(sent):
    channels.send("teams", {"webhook": "https://example.com/hook\n"}, FIRED)
    [(url, payload)] = sent
    assert url == "https://example.com/hook"
    [attachment] = payload["attachments"]
    assert (payload["type"], attachment["contentType"]) == (
        "message",
        "application/vnd.microsoft.card.adaptive",
    )
    card = attachment["content"]
    assert [b["type"] for b in card["body"]] == ["TextBlock", "TextBlock", "FactSet"]
    assert card["body"][0]["text"] == "🔴 db<1>: cpu alarm"
    assert card["actions"][0]["url"] == FIRED.link


def test_slack_escapes_its_markup(sent):
    channels.send("slack", {"webhook": "https://example.com/hook"}, FIRED)
    payload = sent[0][1]
    assert payload["text"] == "🔴 db&lt;1&gt;: cpu alarm"
    text = payload["attachments"][0]["blocks"][0]["text"]["text"]
    assert text.splitlines() == [
        "CPU &amp; more &lt;b&gt;",
        "*Region:* eu-west-1",
        "<https://example.com/a?b=1&c=2|Open>",
    ]


def test_discord_cannot_mention_people(sent):
    channels.send("discord", {"webhook": "https://example.com/hook"}, FIRED)
    payload = sent[0][1]
    assert payload["allowed_mentions"] == {"parse": []}
    assert payload["embeds"][0]["fields"] == [
        {"name": "Region", "value": "eu-west-1", "inline": True}
    ]


def test_telegram(sent):
    channels.send("telegram", {"bot_token": "12:ab", "chat_id": "-100"}, FIRED)
    [(url, payload)] = sent
    assert url == "https://api.telegram.org/bot12:ab/sendMessage"
    assert (payload["chat_id"], payload["parse_mode"]) == ("-100", "HTML")
    assert "CPU &amp; more &lt;b&gt;" in payload["text"]


@pytest.mark.parametrize("kind", ["teams", "slack", "discord", "telegram"])
def test_bare_and_very_long_messages(sent, kind):
    settings = {"webhook": "https://example.com/h", "bot_token": "1", "chat_id": "2"}
    channels.send(kind, settings, Message("t", Tone.GOOD))
    channels.send(kind, settings, Message("t", Tone.GOOD, text="x" * 9000))
    assert len(json.dumps(sent[1][1])) < 3000


def test_only_https_is_used():
    with pytest.raises(channels.DeliveryError, match="not an https URL") as caught:
        channels.send("slack", {"webhook": "http://example.com/SECRET"}, FIRED)
    assert "SECRET" not in str(caught.value)


def test_messages_survive_the_queue():
    delivery = Delivery("ops", FIRED)
    assert load(json.loads(delivery.dump())) == delivery
    assert load({"source": "x"}) is None
    assert load([]) is None
