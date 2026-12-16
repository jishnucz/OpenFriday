"""Desktop startup must not depend on an optional gateway."""

from friday import friday_desktop as desktop


def test_boot_without_omniroute(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(desktop, "HOME_DIR", tmp_path)
    monkeypatch.setattr(desktop, "_api_port", lambda: 8000)
    monkeypatch.setattr(desktop, "_pick_port", lambda *args: 5173)
    monkeypatch.setattr(desktop, "_CHILDREN", [])
    for name in ("API", "HUD", "HUD_PORT"):
        monkeypatch.setattr(desktop, name, getattr(desktop, name))
    launched = []
    monkeypatch.setattr(desktop, "_port_open", lambda p: bool(launched) and p != 20128)
    monkeypatch.setattr(
        desktop.subprocess, "Popen", lambda cmd, **kw: launched.append(cmd)
    )
    sleeps = []
    monkeypatch.setattr(desktop.time, "sleep", sleeps.append)
    desktop.ensure_services()
    assert not sleeps
    assert len(launched) == 1 and "gui" in launched[0]
