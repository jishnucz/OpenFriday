"""Offline: when the cloud brain is down, the local Ollama model still gets tools."""

from __future__ import annotations

import json

import httpx
import pytest

from friday.server import friday_brain, friday_models, friday_safety


@pytest.fixture(autouse=True)
def isolated_models(monkeypatch):
    monkeypatch.setenv("OMNIROUTE_LOCAL_FALLBACK", "qwen3.5:2b")


def test_select_model_respects_pins_and_skips_cloud(monkeypatch):
    url = "http://localhost:11434"
    monkeypatch.delenv("FRIDAY_VISION_MODEL", raising=False)
    tags = [
        {"name": "qwen3.5:2b", "remote_host": "https://example.invalid"},
        {"name": "other:cloud"},
        {"name": "qwen3:4b"},
    ]
    monkeypatch.setattr(
        friday_models._CLIENT, "get", lambda *a, **k: _Resp({"models": tags})
    )
    assert friday_models.select_model(url) == "qwen3.5:2b"
    monkeypatch.delenv("OMNIROUTE_LOCAL_FALLBACK")
    assert friday_models.select_model(url) == "qwen3:4b"
    assert friday_models.select_model(url, vision=True) == "qwen3.5:2b"
    tags.append({"name": "qwen3.5:4b"})
    assert friday_models.select_model(url, vision=True) == "qwen3.5:4b"
    assert friday_models.select_model(url) == "qwen3.5:4b"
    tags.append({"name": "qwen3.5:2b"})
    assert friday_models.select_model(url) == "qwen3.5:2b"


class _Resp:
    def __init__(self, data: dict) -> None:
        self._data = data

    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict:
        return self._data


def test_local_model_calls_tools_when_the_cloud_is_down(tmp_path, monkeypatch):
    monkeypatch.setattr(friday_safety, "DB_PATH", tmp_path / "friday.db")
    monkeypatch.setattr(friday_brain, "_prefetch", lambda conv, said: None)
    monkeypatch.setattr(friday_brain, "log_action", lambda *a: None)

    def cloud_down(*args, **kwargs):
        raise httpx.ConnectError("OmniRoute isn't running")

    replies = iter(
        [
            {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {
                            "function": {
                                "name": "add_task",
                                "arguments": {
                                    "title": "submit the lab report",
                                    "due": "tomorrow",
                                },
                            }
                        }
                    ],
                }
            },
            {"message": {"content": "Added it to your list for tomorrow."}},
        ]
    )
    sent = []

    def ollama(url, json=None, timeout=None, **kwargs):
        if "/api/chat" not in url:
            cloud_down()
        sent.append(json)
        return _Resp(next(replies))

    monkeypatch.setattr(friday_brain._LOOP, "stream", cloud_down)
    monkeypatch.setattr(friday_brain._LOOP, "post", ollama)

    said = "Could you put 'submit the lab report' on my to-do list for tomorrow?"
    text, _ = friday_brain.reply("t", [{"role": "user", "content": said}])

    assert text == "Added it to your list for tomorrow."
    with friday_safety.db() as con:
        assert con.execute("SELECT title FROM tasks").fetchall() == [
            ("submit the lab report",)
        ]
    first, second = sent
    names = {t["function"]["name"] for t in first["tools"]}
    assert "add_task" in names and not any(
        n.startswith(("browser_", "bugbounty_")) for n in names
    )
    assert first["think"] is False and first["options"]["num_ctx"] == 8192
    # Ollama expects arguments as an object followed by the tool result.
    assistant, tool = second["messages"][-2:]
    assert (
        assistant["tool_calls"][0]["function"]["arguments"]["title"]
        == "submit the lab report"
    )
    assert tool["role"] == "tool" and tool["content"].startswith("Added task 1")


def test_ollama_tool_calls_come_back_in_openai_shape(monkeypatch):
    monkeypatch.setattr(
        friday_brain._LOOP,
        "post",
        lambda *a, **k: _Resp(
            {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {
                            "function": {
                                "name": "log_expense",
                                "arguments": {"amount": 350},
                            }
                        }
                    ],
                }
            }
        ),
    )
    msg = friday_brain._local(
        [{"role": "user", "content": "I bought a book for 350"}], tools=True
    )
    [call] = msg["tool_calls"]
    assert call["type"] == "function" and call["id"] == "local-0"
    assert json.loads(call["function"]["arguments"]) == {"amount": 350}


@pytest.mark.parametrize("args", ['{"x": 1}', {"x": 1}, "not json"])
def test_tool_call_arguments_are_sent_to_ollama_as_objects(args):
    out = friday_brain._to_ollama(
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [{"function": {"name": "f", "arguments": args}}],
        }
    )
    assert out["content"] == "" and isinstance(
        out["tool_calls"][0]["function"]["arguments"], dict
    )


def test_both_brains_down_gives_a_clear_answer_not_a_crash(monkeypatch):
    req = httpx.Request("POST", "http://localhost:11434/api/chat")

    def missing(*a, **k):
        raise httpx.HTTPStatusError(
            "404", request=req, response=httpx.Response(404, request=req)
        )

    monkeypatch.setattr(friday_brain._LOOP, "post", missing)
    assert (
        "ollama pull"
        in friday_brain._local([{"role": "user", "content": "hi"}])["content"]
    )

    def refused(*a, **k):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(friday_brain._LOOP, "post", refused)
    assert (
        "start Ollama"
        in friday_brain._local([{"role": "user", "content": "hi"}])["content"]
    )


def test_key_file_fills_unset_settings_only(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENJARVIS_HOME", str(tmp_path))
    (tmp_path / "cloud-keys.env").write_text(
        "# comment\nFRIDAY_T_A=from-file\nFRIDAY_T_B=from-file\nFRIDAY_T_EMPTY=\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("FRIDAY_T_B", "already-set")
    monkeypatch.delenv("FRIDAY_T_A", raising=False)
    monkeypatch.delenv("FRIDAY_T_EMPTY", raising=False)
    friday_brain._load_key_file()
    import os

    assert (
        os.environ["FRIDAY_T_A"] == "from-file"
        and os.environ["FRIDAY_T_B"] == "already-set"
    )
    assert "FRIDAY_T_EMPTY" not in os.environ
    monkeypatch.delenv("FRIDAY_T_A")


def test_refused_cloud_is_skipped_for_a_while(monkeypatch):
    tries = []

    def refused(*a, **k):
        tries.append(1)
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(
        friday_brain._LOOP,
        "post",
        lambda url, **k: (
            refused()
            if "20128" in url or "/v1/" in url
            else _Resp({"message": {"content": "hi"}})
        ),
    )
    assert (
        friday_brain._chat([{"role": "user", "content": "hi"}], tools=False)["content"]
        == "hi"
    )
    assert (
        friday_brain._chat([{"role": "user", "content": "hi"}], tools=False)["content"]
        == "hi"
    )
    assert len(tries) == 1  # the second call went straight to the local model
    monkeypatch.setattr(
        friday_brain, "_cloud_down_until", 0.0
    )  # after the minute: try the cloud again
    friday_brain._chat([{"role": "user", "content": "hi"}], tools=False)
    assert len(tries) == 2


def test_local_only_mode_names_ollama_not_the_cloud(tmp_path, monkeypatch):
    """Settings -> Local only never asks the cloud, so the error mustn't blame it."""
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    monkeypatch.setattr(friday_safety, "DB_PATH", tmp_path / "friday.db")

    def ollama_down(*args, **kwargs):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(friday_brain._LOOP, "post", ollama_down)
    monkeypatch.setattr(friday_brain._LOOP, "stream", ollama_down)
    app = FastAPI()
    app.include_router(friday_brain.friday_router)
    with TestClient(app, base_url="http://127.0.0.1") as http:
        body = {"messages": [{"role": "user", "content": "Why is the sky blue?"}]}
        reply = http.post("/v1/friday/local", json=body)
    assert reply.text == "I can't reach Ollama on this PC. Start Ollama and try again."
    # The cloud-first fallback keeps its wording: there, both were tried.
    assert (
        "cloud" in friday_brain._local([{"role": "user", "content": "hi"}])["content"]
    )
