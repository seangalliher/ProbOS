"""1:1 session management for ProbOSShell (AD-397)."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from rich.console import Console

if TYPE_CHECKING:
    from probos.runtime import ProbOSRuntime

logger = logging.getLogger(__name__)


class SessionManager:
    """Manages 1:1 @callsign agent sessions."""

    def __init__(self) -> None:
        self.callsign: str | None = None
        self.agent_id: str | None = None
        self.agent_type: str | None = None
        self.department: str | None = None
        self.history: list[dict[str, str]] = []

    @property
    def active(self) -> bool:
        return bool(self.callsign)

    async def handle_at(self, line: str, runtime: ProbOSRuntime, console: Console) -> None:
        """Parse @callsign and enter 1:1 session mode."""
        from probos.crew_profile import extract_callsign_mention
        # BF-1057 (#2142) slice 2a (D4-D5): the callsigns of the registry handle_at_parsed looks the name up in
        known_callsigns = runtime.callsign_registry.all_callsigns().values() if "@" in line else ()
        mention = extract_callsign_mention(line, known_callsigns=known_callsigns)
        if not mention:
            console.print("[red]Usage: @callsign [message][/red]")
            return
        await self.handle_at_parsed(mention[0], mention[1], runtime, console)

    async def handle_at_parsed(
        self, callsign: str, message: str, runtime: ProbOSRuntime, console: Console
    ) -> None:
        """Resolve callsign and enter 1:1 session mode (BF-009)."""
        if not callsign:
            console.print("[red]Usage: @callsign [message][/red]")
            return

        resolved = runtime.callsign_registry.resolve(callsign)
        if resolved is None:
            console.print(
                f"[red]Unknown crew member: @{callsign}. Use /agents to see available crew.[/red]"
            )
            return

        if resolved["agent_id"] is None:
            console.print(
                f"[yellow]{resolved['callsign']} is not currently on duty.[/yellow]"
            )
            return

        # Enter 1:1 session
        self.callsign = resolved["callsign"]
        self.agent_id = resolved["agent_id"]
        self.agent_type = resolved["agent_type"]
        self.department = resolved["department"]
        self.history = []

        # BF-138: Resolve to sovereign_id for episodic memory operations
        from probos.cognitive.episodic import resolve_sovereign_id
        agent = runtime.registry.get(self.agent_id) if hasattr(runtime, 'registry') else None
        self._sovereign_id = resolve_sovereign_id(agent) if agent else self.agent_id

        # Cross-session recall — seed with agent's own past memories
        if runtime.episodic_memory and hasattr(runtime.episodic_memory, "recall_for_agent"):
            try:
                past = await runtime.episodic_memory.recall_for_agent(
                    agent_id=self._sovereign_id,
                    query=f"1:1 with {resolved['callsign']}",
                    k=3,
                )
                # BF-028: Fallback to recent episodes when semantic recall misses
                if not past and hasattr(runtime.episodic_memory, 'recent_for_agent'):
                    past = await runtime.episodic_memory.recent_for_agent(
                        self._sovereign_id, k=3
                    )
                for ep in past:
                    self.history.append({
                        "role": "system",
                        "text": f"[Your memory of a previous conversation] {ep.user_input}",
                    })
            except Exception:
                logger.debug("Loading past episodic memory failed", exc_info=True)

        if message:
            await self.handle_message(message, runtime, console)
        else:
            dept = resolved["department"] or "unknown"
            console.print(
                f"[cyan][1:1 with {resolved['callsign']} ({dept})] "
                f"Type /bridge to return to the bridge.[/cyan]"
            )

    async def handle_message(
        self, text: str, runtime: ProbOSRuntime, console: Console
    ) -> None:
        """Dispatch a message to the current 1:1 session agent."""
        if not self.agent_id or not self.callsign:
            return

        from probos.types import IntentMessage, Episode, AnchorFrame, EPISODE_PLAN_MODE_KEY
        from probos.cycle_trace import result_cycle_id  # AD-1360 (#1828)
        from probos.execution.turn_provenance import captain_conversation

        intent = IntentMessage(
            intent="direct_message",
            params={
                "text": text,
                "from": "captain",
                "session": True,
                "session_history": self.history,
            },
            target_agent_id=self.agent_id,
            ttl_seconds=60.0,  # AD-636: Extended TTL for Captain DMs
        )

        # AD-1156 A-5: the session has no thread of its own, so the agent runs its turn
        # under its default thread's mode; read that mode as the route reads its thread's,
        # before sending and once the answer is back. ``None``, reading nothing, with modes off.
        from probos.cognitive.agent_mode import AGENT_MODE_FLOOR_PARAM, open_plan_mode_session_gate
        from probos.threads.agent_mode import AGENT_MODE_PLAN

        plan_gate = open_plan_mode_session_gate(
            runtime, getattr(runtime, "chat_thread_store", None), self.agent_id, self.callsign,
        )
        # A-6: the turn runs on the thread the gate read -- the agent takes a thread id in
        # its params before looking up its default thread -- and, like the route's, in plan
        # mode at least when the gate read plan mode or could not confirm the mode.
        if plan_gate is not None and plan_gate.thread_id:
            intent.params["thread_id"] = plan_gate.thread_id
        if plan_gate is not None and plan_gate.planned_at_dispatch:
            intent.params[AGENT_MODE_FLOOR_PARAM] = AGENT_MODE_PLAN
        with captain_conversation(self.agent_id):
            result = await runtime.intent_bus.send(intent)
        response_text = ""
        if result is not None:
            # AD-1248: the shell is an egress sink -- it bypasses the reply
            # pipeline, so it composes the disclosure itself. Composed before
            # the emptiness test below: a failures-only reply has the
            # disclosure as its only truthful content, and gating on
            # ``result.result`` first turns that into a false "(no response)".
            from probos.dm_reply import DmReply

            response_text = str(DmReply.from_intent_result(result).render())
        if not response_text:
            response_text = "(no response)"

        # Display with callsign
        dept = self.department or ""
        dept_colors = {
            "science": "blue",
            "engineering": "yellow",
            "medical": "green",
            "security": "red",
        }
        color = dept_colors.get(dept, "white")
        console.print(f"[{color}]{self.callsign}[/{color}]: {response_text}")

        # Accumulate session history
        self.history.append({"role": "captain", "text": text})
        self.history.append({"role": self.callsign, "text": response_text})

        # Store episodic memory
        if runtime.episodic_memory:
            try:
                import time as _time
                episode = Episode(
                    user_input=f"[1:1 with {self.callsign}] Captain: {text}",
                    timestamp=_time.time(),
                    agent_ids=[self._sovereign_id],
                    outcomes=[{
                        "intent": "direct_message",
                        "success": True,
                        "response": response_text,
                        "session_type": "1:1",
                        "callsign": self.callsign,
                        "agent_type": self.agent_type,
                        # AD-1156 A-5: a turn plan mode governed is a conversation,
                        # not work done, so dreaming passes over it.
                        **({EPISODE_PLAN_MODE_KEY: True} if plan_gate is not None and plan_gate.withholds() else {}),
                    }],
                    reflection=f"Captain had a 1:1 conversation with {self.callsign}.",
                    source="direct",
                    correlation_id=result_cycle_id(result),  # AD-1360 (#1828): the agent cycle that answered
                    anchors=AnchorFrame(
                        channel="dm",
                        department=self.department or "",
                        trigger_type="direct_message",
                        trigger_agent="captain",
                        participants=["captain", self.callsign],
                    ),
                )
                await runtime.episodic_memory.store(episode)
            except Exception:
                logger.debug("Storing conversation episode failed", exc_info=True)

    def exit_session(self, console: Console) -> None:
        """Return to bridge — exit 1:1 session (/bridge)."""
        if self.callsign:
            console.print("[cyan]Returned to bridge.[/cyan]")
            self.callsign = None
            self.agent_id = None
            self.agent_type = None
            self.department = None
            self.history = []
        else:
            console.print("[dim]You're already on the bridge.[/dim]")
