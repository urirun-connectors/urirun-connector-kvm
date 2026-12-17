# Author: Tom Sapletta · https://tom.sapletta.com
# Part of the ifURI solution.
"""Declared effect and outcome of a kvm route, for callers that plan from prompts.

``contracts.CONTRACTS`` is the only source. A route is a read (``query``), a
``command`` or ``undeclared``; the verb in an unknown URI is never a substitute
for a declaration. ``execute_uri`` runs declared reads. A command needs the
caller's explicit ``allow_command=True``, so a planner that merely matched a
command to a prompt cannot change state.
"""
from __future__ import annotations

from typing import Any

UNDECLARED = "undeclared"
SUCCESS = "success"
FAILED = "failed"
VIOLATION = "contract-violation"
_LOCAL = "kvm://host/"


class RouteRefused(PermissionError):
    """The route was not dispatched. ``code`` is stable, the message is for people."""

    def __init__(self, code: str, uri: str) -> None:
        self.code, self.uri = code, uri
        super().__init__(f"{code}: {uri}")


def _contract(uri: str) -> Any:
    try:
        from .contracts import CONTRACTS
    except ImportError:  # no contract toolkit: nothing is declared, so nothing is admitted
        return None
    if not isinstance(uri, str):
        return None
    # Only a full URI of this host counts: another node's route is not ours to run.
    return CONTRACTS.get(uri[len(_LOCAL):] if uri.startswith(_LOCAL) else uri if "://" in uri else "")


def effect_of(uri: str) -> str:
    """``query``, ``command`` or ``undeclared`` for a full route URI."""
    contract = _contract(uri)
    return contract.effect if contract is not None else UNDECLARED


def admit(uri: str, payload: dict | None = None, *, allow_command: bool = False) -> None:
    """Raise :class:`RouteRefused` unless the call matches the declaration."""
    contract = _contract(uri)
    if contract is None:
        raise RouteRefused("undeclared-route", uri)
    if contract.effect != "query" and allow_command is not True:
        raise RouteRefused("command-not-allowed", uri)
    from urirun_connectors_toolkit.contract_gate import check

    payload = {} if payload is None else payload
    try:
        check(contract.inp, payload, "payload")
        unknown = set(payload) - set(contract.inp)
    except AssertionError as exc:
        raise RouteRefused("invalid-payload", uri) from exc
    if unknown:
        raise RouteRefused("invalid-payload", uri)


def outcome(uri: str, result: Any) -> str:
    """Name what a result means: ``success``, a declared error class, ``failed`` or a violation.

    ``ok: true`` with ``degraded: true`` is a valid envelope but not a success.
    """
    contract = _contract(uri)
    if contract is None or not isinstance(result, dict) or not isinstance(result.get("ok"), bool):
        return VIOLATION
    from urirun_connectors_toolkit.contract_gate import envelope_violation

    if envelope_violation(contract, result) is not None:
        return VIOLATION
    if result["ok"]:
        if result.get("degraded") is not True:
            return SUCCESS
        return "precondition-unmet" if result.get("need") else "degraded-backend"
    for holder, key in (("remediation", "class"), ("error", "remediationClass")):
        detail = result.get(holder)
        if isinstance(detail, dict) and detail.get(key) in contract.errors:
            return detail[key]
    return FAILED


def execute_uri(uri: str, payload: dict | None = None, *, allow_command: bool = False) -> dict[str, Any]:
    """Run one admitted route in this process and add its ``outcome`` to the envelope."""
    admit(uri, payload, allow_command=allow_command)
    from . import core

    result = getattr(core, core.urirun_bindings()["bindings"][uri]["python"]["export"])(**(payload or {}))
    name = outcome(uri, result)
    return {**(result if isinstance(result, dict) else {"ok": False}), "outcome": name}
