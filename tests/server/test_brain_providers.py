"""FRIDAY_PROVIDER sends the voice brain straight to a provider instead of OmniRoute."""

import contextlib

import pytest

from friday.server import friday_brain as b


@pytest.fixture(autouse=True)
def _no_provider(monkeypatch):
    for name in ("FRIDAY_PROVIDER", "FRIDAY_BRAIN_MODEL", "FRIDAY_API_BASE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(b, "_cloud_down_until", 0.0)


def test_default_is_omniroute():
    client, url, headers, model = b._endpoint()
    assert client is b._LOOP
    assert url == f"{b.OMNIROUTE}/v1/chat/completions"
    assert headers == {} and model == b.CLOUD_MODEL


def test_each_provider_gets_its_url_key_and_model(monkeypatch):
    for name, (base, key_name, default) in b.PROVIDERS.items():
        if name == "custom":
            continue
        monkeypatch.setenv("FRIDAY_PROVIDER", name.upper())
        monkeypatch.setenv(key_name, "test-key")
        client, url, headers, model = b._endpoint()
        assert client is b._WEB  # remote HTTPS honours the user's proxy settings
        assert url == f"{base}/chat/completions"
        assert headers == {"Authorization": "Bearer test-key"}
        assert model == default
    monkeypatch.setenv("FRIDAY_BRAIN_MODEL", "my-model")
    assert b._endpoint()[3] == "my-model"


def test_custom_provider_uses_its_base(monkeypatch):
    monkeypatch.setenv("FRIDAY_PROVIDER", "custom")
    monkeypatch.setenv("FRIDAY_API_BASE", "https://llm.example/v1/")
    monkeypatch.setenv("FRIDAY_API_KEY", "k")
    monkeypatch.setenv("FRIDAY_BRAIN_MODEL", "m")
    assert b._endpoint()[1] == "https://llm.example/v1/chat/completions"


@pytest.mark.parametrize(
    "env",
    [
        {"FRIDAY_PROVIDER": "gemini", "GEMINI_API_KEY": ""},
        {"FRIDAY_PROVIDER": "custom", "FRIDAY_API_KEY": "k"},  # no base URL
        {"FRIDAY_PROVIDER": "nonsense"},
    ],
)
def test_bad_provider_settings_fall_back_to_ollama_without_a_call(monkeypatch, env):
    for k, v in env.items():
        monkeypatch.setenv(k, v)

    calls = []
    monkeypatch.setattr(b._WEB, "post", lambda *a, **k: calls.append(a))
    monkeypatch.setattr(b._LOOP, "post", lambda *a, **k: calls.append(a))
    monkeypatch.setattr(b, "_local", lambda messages, tools=False: {"content": "local"})
    assert b._chat([{"role": "user", "content": "hi"}], tools=False) == {
        "content": "local"
    }
    assert calls == []  # a misconfigured provider never falls through to OmniRoute


def test_combo_name_follows_omniroute_models(monkeypatch):
    monkeypatch.setenv("OMNIROUTE_MODELS", " my-combo, other")
    assert b._combo() == "my-combo"
    monkeypatch.setenv("OMNIROUTE_MODELS", "")
    assert b._combo() == "friday-free"


def test_stream_goes_to_the_provider_with_its_key(monkeypatch):
    monkeypatch.setenv("FRIDAY_PROVIDER", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-key")
    sent = {}

    class Resp:
        def raise_for_status(self):
            pass

        def iter_lines(self):
            yield 'data: {"choices": [{"delta": {"content": "Hello"}}]}'
            yield "data: [DONE]"

    @contextlib.contextmanager
    def fake_stream(method, url, json, timeout, headers=None):
        sent.update(url=url, body=json, headers=headers)
        yield Resp()

    monkeypatch.setattr(b._WEB, "stream", fake_stream)
    gen = b._chat_stream([{"role": "user", "content": "hi"}])
    chunks = []
    try:
        while True:
            chunks.append(next(gen))
    except StopIteration as done:
        msg = done.value
    assert chunks == ["Hello"] and msg["content"] == "Hello"
    assert sent["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert sent["headers"] == {"Authorization": "Bearer or-key"}
    assert sent["body"]["model"] == b.PROVIDERS["openrouter"][2]
    assert "reasoning_effort" not in sent["body"]  # some providers reject it
