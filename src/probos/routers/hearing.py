"""AD-1378 S1 (#1935): the Captain's mute of hearing, and what the HXI shows of it.

    GET  /api/hearing/state            each allowlisted crew agent's hearing state, and the input the profile names
    POST /api/hearing/{agent_id}/mute    mute one agent's hearing (slot id, certificate UUID or did:probos DID)
    POST /api/hearing/{agent_id}/unmute  unmute it

Every route is under ``require_crew_scope``, as the camera binding is (P10, P15): hearing is on by default for an enabled,
allowlisted agent, so unmuting needs no token the default does not already allow, and a mute must never be refused. The
routes emit nothing: ``HearingControl`` is the one owner of ``hearing_mute_changed`` and ``hearing_listening_changed``
(Section 0), so a snapshot from here and the live events cannot disagree.

A refusal answers ``{"detail": "<code>"}``, or ``{"detail": {"code": "<code>", ...}}`` when it carries fields (R17). The
``agent_id`` of every answer is the runtime agent id, never a certificate UUID or DID (R18). ``GET /state`` reads the
profile file for the input's label, device and channel only; it opens no device and starts no process.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from probos.audio.hearing.control import HearingControl, MuteNotSavedError, ProfileMissingError, iso_z
from probos.audio.tts.piper_backend import anchor_install_path
from probos.crew_utils import is_crew_agent
from probos.routers.auth import require_crew_scope
from probos.routers.deps import get_runtime

router = APIRouter(prefix="/api/hearing", tags=["hearing"])


def _control(runtime: Any) -> HearingControl:
    """The control, or 503: it exists only while hearing is enabled and wired."""
    control = getattr(runtime, "hearing_control", None)
    if control is None:
        raise HTTPException(status_code=503, detail="hearing_unavailable")
    return control


def _allowlist(runtime: Any) -> list[str]:
    return list(runtime.config.hearing.crew_allowlist)


def _slot_id(runtime: Any, agent_id: str) -> str:
    """The slot id an agent id, certificate UUID or did:probos DID names (BF-907 resolver, as ``agent_stop`` does)."""
    identities = getattr(runtime, "identity_registry", None)
    slot = identities.resolve_slot_id(agent_id) if identities is not None else None
    return slot or agent_id


def _enabled_agent_id(runtime: Any, agent_id: str) -> str:
    """The runtime id of an agent whose type is on the allowlist: 404 for no such agent, 422 for one hearing is not enabled for."""
    agent = runtime.registry.get(_slot_id(runtime, agent_id))
    if agent is None:
        raise HTTPException(status_code=404, detail="agent_not_found")
    if getattr(agent, "agent_type", None) not in _allowlist(runtime):
        raise HTTPException(status_code=422, detail="not_enabled_for_agent")
    return str(agent.id)


def _entry(control: HearingControl, agent: Any) -> dict[str, Any]:
    state = control.state(agent.id)
    return {
        "agent_id": agent.id,
        "agent_type": agent.agent_type,
        "callsign": getattr(agent, "callsign", "") or "",
        "hearing": "muted" if state.muted else "on",
        "muted": state.muted,
        "mute_changed_at": iso_z(state.mute_changed_at) if state.mute_changed_at else None,
        "mute_durable": state.mute_durable,
        "problem": state.problem,
        "listening": state.listening,
        "listen_id": state.listen_id,
        "listen_started_at": iso_z(state.listen_started_at) if state.listen_started_at is not None else None,
    }


def _read_input(path: str) -> tuple[dict[str, Any] | None, str | None]:
    """The profile's input as the HXI shows it, and the problem when there is none. Reads one small file; opens nothing else."""
    try:
        text = anchor_install_path(path).read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return None, "profile_missing"
    except (OSError, ValueError):
        return None, "profile_unreadable"
    try:
        profile = json.loads(text)
    except ValueError:
        return None, "profile_invalid"
    source = profile.get("input") if isinstance(profile, dict) else None
    label = profile.get("label") if isinstance(profile, dict) else None
    if not isinstance(source, dict) or not isinstance(label, str):
        return None, "profile_invalid"
    if isinstance(source.get("clip"), str):
        return {"label": label, "clip": source["clip"], "channel": 1}, None
    device, channel = source.get("device"), source.get("channel")
    if isinstance(device, str) and type(channel) is int:
        return {"label": label, "device": device, "channel": channel}, None
    return None, "profile_invalid"


async def _change(agent_id: str, muted: bool, runtime: Any) -> dict[str, Any]:
    control = _control(runtime)
    runtime_id = _enabled_agent_id(runtime, agent_id)
    try:
        outcome = control.set_muted(runtime_id, muted)
    except ProfileMissingError:
        raise HTTPException(status_code=404, detail="profile_not_found") from None
    except MuteNotSavedError:
        raise HTTPException(status_code=503, detail="mute_store_write_failed") from None
    if muted and outcome.changed and not outcome.durable:
        raise HTTPException(status_code=503, detail={"code": "mute_not_durable", "applied_until_restart": True})
    return {
        "agent_id": runtime_id,
        "muted": control.muted(runtime_id),
        "changed": outcome.changed,
        "changed_at": iso_z(outcome.changed_at) if outcome.changed_at else None,
        "durable": outcome.durable,
    }


@router.get("/state", dependencies=[Depends(require_crew_scope)])
async def get_hearing_state(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Every allowlisted crew agent's hearing, and the profile's input (``input: null`` with ``input_problem`` when it has none)."""
    control = _control(runtime)
    allowlist = _allowlist(runtime)
    ontology = getattr(runtime, "ontology", None)
    crew = [agent for agent in runtime.registry.all() if agent.agent_type in allowlist and is_crew_agent(agent, ontology)]
    body: dict[str, Any] = {"agents": [_entry(control, agent) for agent in sorted(crew, key=lambda agent: agent.id)]}
    source, problem = await asyncio.to_thread(_read_input, runtime.config.hearing.profile_path)
    body["input"] = source
    if problem is not None:
        body["input_problem"] = problem
    return body


@router.post("/{agent_id}/mute", dependencies=[Depends(require_crew_scope)])
async def mute_hearing(agent_id: str, runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Mute one agent's hearing now: a listen in flight is killed and what it captured is discarded."""
    return await _change(agent_id, True, runtime)


@router.post("/{agent_id}/unmute", dependencies=[Depends(require_crew_scope)])
async def unmute_hearing(agent_id: str, runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Unmute one agent's hearing. A listen that was muted while it ran stays discarded."""
    return await _change(agent_id, False, runtime)
