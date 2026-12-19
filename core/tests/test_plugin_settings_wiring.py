# SPDX-License-Identifier: GPL-3.0-or-later
"""**A plugin whose rows the registry refuses stops nothing** (the review of
1.16.1, critical). `Settings.with_plugins` dropped it with the reason logged,
and `main()` wired its keys all the same: `Settings` refused to start, the
core with it at every boot, and no screen was left to remove the plugin
from."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from gexis_core import plugins
from gexis_core.__main__ import _row_keys, _settled
from gexis_core.settings import SettingsStore
from gexis_core.settings_registry import Settings, load_registry

SOURCE = Path(__file__).resolve().parents[1] / "src" / "gexis_core" / "__main__.py"


def _plugin(plugin_id, rows):
    return plugins.parse({"id": plugin_id, "name": plugin_id.title(), "kind": "service",
                          "unit": f"{plugin_id}.service", "settings": rows})


REFUSED = [
    [{"key": "interval", "type": "number", "label": "Every (s)"}],
    [{"key": "mode", "type": "choice", "label": "Mode"}],
    [{"key": "a", "type": "text", "label": "A"}, {"key": "a", "type": "text", "label": "A again"}],
    [{"key": "a", "type": "text", "label": "A", "onlyWhen": ["nowhere", True]}],
]


@pytest.mark.parametrize("rows", REFUSED)
def test_settings_start_with_a_plugin_the_registry_refused(tmp_path, rows):
    good = _plugin("radio", [{"key": "station", "type": "text", "label": "Station"}])
    bad = _plugin("weather", rows)
    registry = Settings.with_plugins(load_registry(), [good, bad])

    settled = _settled([good, bad], registry)
    assert [p.id for p in settled] == ["radio"]
    wired = {key: (lambda value: None) for p in settled
             for key in (p.enabled_row or f"{p.id}.enabled", *_row_keys(p))}
    settings = Settings(SettingsStore(tmp_path / "s.db"), registry=registry, wired=wired,
                        seed_path=tmp_path / "none.json")
    assert settings.value("radio.station") is None


def test_a_row_named_enabled_never_takes_the_switch_s_place():
    """The registry keeps the core's switch over a manifest's own `enabled`
    row; wired after the switch, the row's callback replaced the switch's,
    and switching the plugin never started or stopped its unit."""
    radio = _plugin("radio", [{"key": "enabled", "type": "toggle", "label": "On"},
                              {"key": "station", "type": "text", "label": "Station"}])
    assert _row_keys(radio) == ["radio.station"]


def test_main_wires_only_the_plugins_the_registry_took():
    """Every plugin-derived key `main()` hands `Settings` comes from
    `settled`, not from every plugin installed."""
    tree = ast.parse(SOURCE.read_text())
    main = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "main")
    names = {"plugin_switches", "plugin_switch_defaults", "plugin_rows"}
    checked = [n.value for n in ast.walk(main) if isinstance(n, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id in names for t in n.targets)]
    checked += [k.value for n in ast.walk(main) if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Name) and n.func.id == "Settings"
                for k in n.keywords if k.arg != "shown"]
    assert len(checked) >= 4
    over = {g.iter.id for value in checked for c in ast.walk(value)
            if isinstance(c, (ast.DictComp, ast.ListComp, ast.SetComp, ast.GeneratorExp))
            for g in c.generators if isinstance(g.iter, ast.Name)}
    assert "installed_plugins" not in over and "settled" in over


# --- ADR-0198 F22: a plugin never stops the core from starting -------------

#: Accepted by an upload through 1.22.1, refused at every start after: the
#: `software` it downloads gives it a Retry row, `<id>.download`, which its
#: own `download` row then clashes with (the full check of 2026-12-15, H7).
CLASHING = {"id": "demo", "name": "Demo", "kind": "service", "version": "1.0.0", "run": "run.sh",
            "software": "Demo agent",
            "settings": [{"key": "download", "type": "text", "label": "Download folder"},
                         {"key": "token", "type": "text", "label": "Token", "env": "DEMO_TOKEN"}]}


def _archive(manifest) -> bytes:
    import io
    import json
    import tarfile
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in (("plugin.json", json.dumps(manifest).encode()), ("run.sh", b"#!/bin/sh\nexit 0\n")):
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o755
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def _installed_before_the_check(tmp_path, monkeypatch, manifest):
    """Through the real upload code, as a core without ADR-0178 decision 4's
    check installed it - or one whose registry was less strict than the one
    starting now."""
    from gexis_core import settings_registry, uploads
    with monkeypatch.context() as m:
        m.setattr(settings_registry.Settings, "with_plugins", staticmethod(lambda *a, **k: []))
        uploads.install(_archive(manifest), ours=set(), root=tmp_path / "up")
    return uploads.installed(tmp_path / "up", known=tmp_path / "known.json")


def _start(tmp_path, installed):
    """`main()`'s steps from the plugin list to `Settings`."""
    downloads = {p.id: p.id for p in installed if p.uploaded and p.downloads}
    registry = Settings.with_plugins(load_registry(), installed, downloads, missing=[])
    settled = _settled(installed, registry)
    wired = {key: (lambda value: None) for p in settled
             for key in (p.enabled_row or f"{p.id}.enabled", *_row_keys(p))}
    store = SettingsStore(tmp_path / "s.db")
    return Settings(store, registry=registry, wired=wired, seed_path=tmp_path / "none.json"), settled, store


def test_a_plugin_refused_at_start_runs_without_its_rows(tmp_path, monkeypatch):
    """`main()` wrote every plugin's environment reading its rows unguarded:
    one refused at this start raised `UnknownSetting`, and the core stopped
    at every boot with nothing on screen to remove it from."""
    from gexis_core import __main__ as core_main
    from gexis_core import plugin_env
    [demo] = _installed_before_the_check(tmp_path, monkeypatch, CLASHING)
    settings, settled, store = _start(tmp_path, [demo])
    assert settled == [] and plugin_env.has_env(demo)
    store.set("demo.token", "kept for when it is fixed")
    values = core_main._env_values(demo, settings)
    assert values == {}, "none of the rows the registry refused"
    assert plugin_env.write(demo, values, directory=tmp_path / "run")
    assert (tmp_path / "run" / "demo.env").read_text() == ""
    assert store.get("demo.token") == "kept for when it is fixed", "its stored values are not touched"


def test_a_settled_plugin_still_exports_its_rows(tmp_path):
    from gexis_core import __main__ as core_main
    radio = plugins.parse({"id": "radio", "name": "Radio", "kind": "service", "unit": "radio.service",
                           "settings": [{"key": "station", "type": "text", "label": "Station", "env": "STATION"}]})
    settings, settled, store = _start(tmp_path, [radio])
    store.set("radio.station", "Somewhere FM")
    assert settled == [radio]
    assert core_main._env_values(radio, settings) == {"radio.station": "Somewhere FM"}


def test_a_plugin_refused_at_start_is_shown_as_needing_attention(tmp_path, monkeypatch):
    """On the Plugins page as a plugin a restore brought back without its
    package is shown: a row of its own, read-only, saying what is wrong, with
    Remove beside an uploaded one."""
    [demo] = _installed_before_the_check(tmp_path, monkeypatch, CLASHING)
    settings, _settled_now, _store = _start(tmp_path, [demo])
    page = next(g for g in settings.to_json() if g["id"] == "plugins")
    rows = [r for r in page["rows"] if r.get("key", "").startswith("demo.")]
    assert [r["key"] for r in rows] == ["demo.missing"]
    row = rows[0]
    assert row["type"] == "readonly" and row["label"] == "Demo" and row["uploaded"] is True
    assert row["value"] == "Needs attention" and row["visible"]
    assert "runs without them" in row["note"]
    shipped = plugins.parse({"id": "weather", "name": "Weather", "kind": "service", "unit": "w.service",
                             "settings": REFUSED[0]})
    registry = Settings.with_plugins(load_registry(), [shipped])
    [ours] = [r for g in registry for r in g["rows"] if r.get("key", "").startswith("weather.")]
    assert ours["type"] == "readonly" and not ours.get("uploaded"), "nothing to remove: an update fixes it"


def test_main_reads_no_switch_in_a_loop_over_every_plugin():
    """The stand-in pass at start and the units' reconciliation read each
    installed plugin's switch; a refused plugin has none. A loop over
    `installed_plugins` reads a switch only through `_switched_on`, or under
    a guard."""
    tree = ast.parse(SOURCE.read_text())
    main = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "main")

    def guarded(node, parents):
        return any(isinstance(p, ast.Try) and any(
            isinstance(h.type, ast.Name) and h.type.id in ("Exception", "UnknownSetting") for h in p.handlers)
            for p in parents)

    loops = [n for n in ast.walk(main) if isinstance(n, (ast.For, ast.comprehension))
             and isinstance(n.iter, ast.Name) and n.iter.id == "installed_plugins"]
    assert len(loops) >= 5
    unguarded = []

    def visit(node, parents):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "value"
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "settings"
                and not guarded(node, parents)):
            unguarded.append(node.lineno)
        for child in ast.iter_child_nodes(node):
            visit(child, parents + [node])

    for loop in loops:
        for part in ([*loop.body, *loop.orelse] if isinstance(loop, ast.For) else loop.ifs):
            visit(part, [])
    comprehensions = [n for n in ast.walk(main) if isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp,
                                                                  ast.GeneratorExp))
                      and any(g in loops for g in n.generators)]
    for comp in comprehensions:
        for part in ([comp.key, comp.value] if isinstance(comp, ast.DictComp) else [comp.elt]):
            visit(part, [])
    assert unguarded == []


def test_an_upload_whose_rows_clash_with_its_download_is_refused(tmp_path):
    """ADR-0178 decision 4, checked as the start builds the rows: with the
    Retry row a plugin that downloads its software gets."""
    import pytest as _pytest
    from gexis_core import uploads
    with _pytest.raises(uploads.Refused, match=r"plugin.json: .*demo\.download"):
        uploads.install(_archive(CLASHING), ours=set(), root=tmp_path / "up")
    assert not (tmp_path / "up" / "demo").exists(), "nothing written"
    fine = {**CLASHING, "settings": [{"key": "folder", "type": "text", "label": "Download folder"}]}
    assert uploads.install(_archive(fine), ours=set(), root=tmp_path / "up").id == "demo"
