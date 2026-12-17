"""The desktop launcher starts OmniRoute only when Friday is configured to use it."""

from __future__ import annotations

import pytest

friday_desktop = pytest.importorskip("friday.friday_desktop")


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (None, True),
        ("http://127.0.0.1:20128", True),
        ("http://localhost:20128/", True),
        ("http://127.0.0.1:4000", False),
        ("http://router.example:20128", False),
        ("https://api.example.com/201280", False),
    ],
)
def test_uses_local_omniroute(monkeypatch, url, expected):
    monkeypatch.delenv("FRIDAY_PROVIDER", raising=False)
    if url is None:
        monkeypatch.delenv("OMNIROUTE_URL", raising=False)
    else:
        monkeypatch.setenv("OMNIROUTE_URL", url)
    assert friday_desktop._uses_local_omniroute() is expected


def test_a_direct_provider_skips_omniroute(monkeypatch):
    monkeypatch.delenv("OMNIROUTE_URL", raising=False)
    monkeypatch.setenv("FRIDAY_PROVIDER", "gemini")
    assert friday_desktop._uses_local_omniroute() is False
