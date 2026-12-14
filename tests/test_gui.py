"""GUI-rooktest: opent het hoofdvenster en laat elk tabblad zijn gegevens laden (alleen-lezen)."""
import time

import pytest

tk = pytest.importorskip("tkinter")
pytest.importorskip("customtkinter")


@pytest.fixture(scope="module")
def app():
    try:
        from sierra.app import SierraApp
        a = SierraApp()
    except tk.TclError as e:  # geen beeldscherm
        pytest.skip(f"geen display: {e}")
    a.update()
    yield a
    a.destroy()


def pump(app, cond, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        app.update()
        if cond():
            return True
        time.sleep(0.05)
    return False


def test_all_tabs_exist(app):
    from sierra.app import TABS
    assert list(app.tabs) == TABS


def test_processen_loads_and_explains(app):
    t = app.tabs["Processen"]
    app.tabview.set("Processen"); app._on_tab()
    assert pump(app, lambda: t.rows)
    assert t.table.tree.get_children()
    t.table.tree.selection_set(t.table.tree.get_children()[0])
    app.update()
    assert t.detail.get("0.0", "end").strip()


def test_netwerk_loads(app):
    t = app.tabs["Netwerk"]
    app.tabview.set("Netwerk"); app._on_tab()
    assert pump(app, lambda: t.loaded and not t.bg.busy)
    assert "verbindingen" in t.tb.status.cget("text") or t.tb.status.cget("text")


def test_restanten_scan_runs(app):
    t = app.tabs["Restanten"]
    t.scan()
    assert pump(app, lambda: not t.bg.busy)
    assert t.tb.status.cget("text")


def test_beveiliging_and_others_handle_missing_windows(app):
    from sierra.common import IS_WINDOWS
    for name, action in (("Beveiliging", "run"), ("Onderdelen", "read_state"), ("Drivers", "read")):
        t = app.tabs[name]
        getattr(t, action)()
        assert pump(app, lambda: not t.bg.busy, 120), name
        if not IS_WINDOWS:
            assert t.tb.status.cget("text")   # een nette melding, geen crash


def test_stop_button_blocks_protected_process(app, monkeypatch):
    from sierra.tabs import processen
    t = app.tabs["Processen"]
    shown = []
    monkeypatch.setattr(processen, "info", lambda w, title, text: shown.append(text))
    t.rows = [dict(pid=4, ppid=0, name="System", exe="", user="", cpu=0, mem_mb=0, services=[], connections=0, parent="", children=0,
                   uitleg="kern", categorie="Windows-kern", niveau="blocked", waarschuwing="")]
    t._apply()
    t.table.tree.selection_set(t.table.tree.get_children()[0])
    app.update()
    t.stop_selected()
    assert shown and "kern-onderdeel" in shown[0]
