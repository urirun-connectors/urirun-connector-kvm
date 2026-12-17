# Author: Tom Sapletta · https://tom.sapletta.com
# Part of the ifURI solution.
"""A planner may read a declared route; it may not turn a matched command into an event."""
from __future__ import annotations

import pytest

pytest.importorskip("urirun")
pytest.importorskip("urirun_connectors_toolkit.contract_gate")

from urirun_connector_kvm import contracts, core, effects
from urirun_connector_kvm.effects import RouteRefused, effect_of, execute_uri, outcome

CAPTURE = "kvm://host/screen/query/capture"
CLICK = "kvm://host/input/command/click"
SHOT = {"ok": True, "kind": "screenshot", "path": "/s.png", "bytes": 204931, "fullSize": [2560, 1440], "via": "grim"}
LIVE = sorted(core.urirun_bindings()["bindings"])
UNDECLARED_COMMANDS = [uri for uri in LIVE if "/command/" in uri and effect_of(uri) == "undeclared"]


@pytest.fixture(autouse=True)
def no_device(monkeypatch):
    """Every backend entry point fails the test, so no event can reach a device."""
    monkeypatch.setattr(core.B, "dispatch", lambda *a, **k: pytest.fail(f"backend called: {a}"))


def _refusal(*args, **kwargs):
    with pytest.raises(RouteRefused) as caught:
        execute_uri(*args, **kwargs)
    return caught.value.code


def test_every_contract_belongs_to_a_live_route():
    declared = {route if "://" in route else "kvm://host/" + route for route in contracts.CONTRACTS}
    assert declared == {uri for uri in LIVE if effect_of(uri) != "undeclared"}


def test_three_kinds_are_told_apart():
    assert (effect_of(CAPTURE), effect_of(CLICK)) == ("query", "command")
    assert effect_of("app://host/desktop/command/launch") == "command"
    for uri in ("kvm://host/window/query/list", "kvm://other/screen/query/capture", "screen/query/capture", "", None):
        assert effect_of(uri) == "undeclared"


@pytest.mark.parametrize("uri", [uri for uri in LIVE if effect_of(uri) == "command"])
def test_a_declared_command_needs_an_explicit_permission(uri):
    assert _refusal(uri, {}) == "command-not-allowed"
    assert _refusal(uri, {}, allow_command="yes") == "command-not-allowed"


def test_an_undeclared_command_is_refused_even_with_permission():
    assert "kvm://host/runner/command/execute" in UNDECLARED_COMMANDS
    for uri in UNDECLARED_COMMANDS:
        assert _refusal(uri, {}, allow_command=True) == "undeclared-route"


@pytest.mark.parametrize("payload", [{"monitor": "1"}, {"execute": True}, ["monitor"]])
def test_a_payload_outside_the_contract_is_refused(payload):
    assert _refusal(CAPTURE, payload) == "invalid-payload"


@pytest.mark.parametrize(("result", "expected"), [
    (SHOT, "success"),
    ({"ok": True, "degraded": True, "degradedReason": "placeholder"}, "degraded-backend"),
    ({"ok": True, "degraded": True, "degradedReason": "portal denied", "need": {"id": "portal"}}, "precondition-unmet"),
    ({"ok": False, "remediation": {"class": "precondition-unmet"}}, "precondition-unmet"),
    ({"ok": False, "error": {"remediationClass": "degraded-backend"}}, "degraded-backend"),
    ({"ok": False, "error": "grim failed"}, "failed"),
    ({"ok": False, "remediation": {"class": "made-up"}}, "contract-violation"),
    ({"ok": True}, "contract-violation"),
    ({"isError": False}, "contract-violation"),
    (None, "contract-violation"),
])
def test_results_keep_their_meaning(monkeypatch, result, expected):
    assert outcome(CAPTURE, result) == expected
    monkeypatch.setattr(core, "capture", lambda **kwargs: result)
    assert execute_uri(CAPTURE, {"monitor": 1})["outcome"] == expected


def test_a_permitted_command_reaches_only_its_handler(monkeypatch):
    calls = []
    monkeypatch.setattr(core, "click", lambda **kwargs: calls.append(kwargs) or {"ok": True, "action": "click"})
    assert execute_uri(CLICK, {"x": 1, "y": 2}, allow_command=True)["outcome"] == "success"
    assert calls == [{"x": 1, "y": 2}]


def test_without_the_contract_toolkit_nothing_is_admitted(monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "urirun_connector_kvm.contracts", None)
    monkeypatch.delattr("urirun_connector_kvm.contracts")
    assert effects.effect_of(CAPTURE) == "undeclared" and _refusal(CAPTURE) == "undeclared-route"
