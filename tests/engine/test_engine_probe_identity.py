"""Engine health probes check the service, not just an HTTP 200.

Regression for the QA finding where `friday doctor` called vLLM and Uzu
"Reachable" because their default port (8000) is Friday's own API.
"""

from __future__ import annotations

import httpx
import pytest

from friday.engine._openai_compat import FRIDAY_SERVER_HEADER
from friday.engine.openai_compat_engines import UzuEngine, VLLMEngine

MODELS = {"object": "list", "data": [{"id": "m", "object": "model"}]}


def engine_with(cls, handler):
    engine = cls(host="http://127.0.0.1:8000")
    engine._client = httpx.Client(
        base_url=engine._host, transport=httpx.MockTransport(handler)
    )
    return engine


def friday_server(request: httpx.Request) -> httpx.Response:
    """Friday's API: an OpenAI-style list at /v1/models, its web page elsewhere."""
    headers = {FRIDAY_SERVER_HEADER: "1"}
    if request.url.path == "/v1/models":
        return httpx.Response(200, json=MODELS, headers=headers)
    return httpx.Response(200, text="<!DOCTYPE html>", headers=headers)


def vllm_server(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/v1/models":
        return httpx.Response(
            200, json={**MODELS, "data": [{"id": "m", "owned_by": "vllm"}]}
        )
    return httpx.Response(404)


def uzu_server(request: httpx.Request) -> httpx.Response:
    return (
        httpx.Response(200, json=MODELS)
        if request.url.path == "/models"
        else httpx.Response(404)
    )


def web_page(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, text="<!DOCTYPE html><html></html>")


def refused(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("connection refused", request=request)


@pytest.mark.parametrize("cls", [VLLMEngine, UzuEngine])
def test_friday_own_server_is_not_an_engine(cls):
    assert engine_with(cls, friday_server).health() is False


@pytest.mark.parametrize("cls", [VLLMEngine, UzuEngine])
def test_a_web_page_answering_200_is_not_an_engine(cls):
    assert engine_with(cls, web_page).health() is False


@pytest.mark.parametrize("cls", [VLLMEngine, UzuEngine])
def test_an_unavailable_backend_is_unreachable(cls):
    assert engine_with(cls, refused).health() is False


def test_a_real_vllm_and_uzu_are_reachable():
    assert engine_with(VLLMEngine, vllm_server).health() is True
    assert engine_with(UzuEngine, uzu_server).health() is True


def test_friday_marks_its_responses():
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from friday.server.middleware import create_security_middleware

    app = FastAPI()
    app.add_middleware(create_security_middleware())
    app.get("/v1/models")(lambda: MODELS)
    with TestClient(app) as client:
        assert client.get("/v1/models").headers[FRIDAY_SERVER_HEADER] == "1"
