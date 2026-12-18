"""AD-1426 (#2074) S4: ``corroboration_query``, the crew's corroboration check.

An agent gives one claim and learns whether other crew members hold memories that corroborate it, how independently,
and who holds them. A call that passes its input checks makes one ``SocialVerificationService.check_corroboration``
call, which runs one recall of up to ``RECALL_K`` crew memories nearest to the claim, the asker's among them. Given the
identity registry, the service leaves out the asker's memories under its slot id and the sovereign id that slot maps
to (BF-963) and counts each holder once, under its sovereign id.

AD-567f's privacy rule (``social_verification.py:7-8``) is the authority: agents learn whether corroborating evidence
exists and who has it, not what it is. The answer is built from the result's ``is_corroborated``,
``corroboration_score``, ``corroborating_agent_count``, ``independent_anchor_count``, ``cascade_risk``, the number of
``matching_departments`` and ``matching_agents``. A holder id is shown only as a callsign and a department, read
through its birth certificate's agent type; an id with no certificate or no callsign is counted and not shown. The
tool reads no episode text, episode id, channel, participant or ``anchor_summary``.

The tool writes to no store. The recall and the service may emit their existing live events (AD-607a's recall anomaly
events; AD-567f's ``corroboration_verified`` for a corroborated claim).
"""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Any

from probos.cognitive.social_verification import verification_summary
from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params

if TYPE_CHECKING:
    from probos.cognitive.social_verification import CorroborationResult, SocialVerificationService
    from probos.crew_profile import CallsignRegistry
    from probos.identity import AgentIdentityRegistry
    from probos.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

TOOL_ID = "corroboration_query"
MAX_CLAIM_CHARS = 500
RECALL_K = 10  # check_corroboration's default, passed so that the figure the answer states is the call's
# drill_query's scope (tools/drill_query_tool.py): the six crew departments, read from ensign up.
DEPARTMENTS = ("engineering", "science", "medical", "security", "operations", "bridge")
RANK_PERMISSIONS = {"ensign": "read", "lieutenant": "read", "commander": "read", "senior_officer": "read"}

PRIVACY_NOTE = "What they remember is not shown (AD-567f); ask a holder directly to learn more."
# tools/protocol.py: an error that starts with "corroboration_query_invalid:" is the caller's, not a tool defect.
UNKNOWN_PARAMETER = f"{TOOL_ID}_invalid: this tool takes only claim; remove any other parameter."
INVALID_CLAIM = f"{TOOL_ID}_invalid: claim must be text of 1 to {MAX_CLAIM_CHARS} characters; state one claim."
NO_ASKER = (
    f"{TOOL_ID} could not run: the call named no asking agent, so the asker's own memories could not be left out."
)
UNAVAILABLE = (
    f"{TOOL_ID} could not run: the corroboration check failed (the error is in the vessel log). This says nothing "
    "about the claim."
)


def _refused(error: str, started: float) -> ToolResult:
    return ToolResult(error=error, duration_ms=(time.monotonic() - started) * 1000.0)


def _answer(result: CorroborationResult, holders: list[tuple[str, str]], unnamed: int) -> str:
    """The answer: what the check read, the AD-567f summary line, the figures and the holders."""
    named = ", ".join(f"{callsign} ({department})" for callsign, department in holders) or "none"
    lines = [
        f"Corroboration of your claim in other crew members' memories: the check read up to {RECALL_K} crew "
        "memories nearest to the claim, yours among them, and left yours out.",
        verification_summary(result),
        f"Corroborated: {'yes' if result.is_corroborated else 'no'} (score {result.corroboration_score:.2f}).",
        f"Memories with an independent anchor: {result.independent_anchor_count}. Cascade risk (an echo without "
        f"independent evidence): {'yes' if result.cascade_risk else 'no'}.",
        f"Holders: {named}.",
    ]
    if unnamed:
        lines.append(f"Holders with no callsign on record, not named: {unnamed}.")
    lines.append(PRIVACY_NOTE)
    return "\n".join(lines)


def _metadata(result: CorroborationResult, holders: list[tuple[str, str]], unnamed: int) -> dict[str, Any]:
    """The answer's figures for the tool trace: the fields the text shows, and no id."""
    return {
        "is_corroborated": result.is_corroborated,
        "corroboration_score": result.corroboration_score,
        "corroborating_agent_count": result.corroborating_agent_count,
        "independent_anchor_count": result.independent_anchor_count,
        "cascade_risk": result.cascade_risk,
        "holders": [{"callsign": callsign, "department": department} for callsign, department in holders],
        "unnamed_holders": unnamed,
    }


class CorroborationQueryTool:
    """AD-1426 S4: the corroboration check (module docstring). Satisfies the AD-423a ``Tool`` protocol structurally.

    ``service`` is the runtime's ``SocialVerificationService``. ``identity_registry`` maps a holder id to its birth
    certificate and the asker's slot to its sovereign id; ``callsign_registry`` and ``ontology`` give a holder's live
    callsign and department. Each of those three may be None: with no identity registry every holder is counted and
    not named, and the asker's own memories are left out under its slot id alone.
    """

    def __init__(
        self,
        *,
        service: SocialVerificationService,
        identity_registry: AgentIdentityRegistry | None,
        callsign_registry: CallsignRegistry | None,
        ontology: Any,
    ) -> None:
        self._service = service
        self._identities = identity_registry
        self._callsigns = callsign_registry
        self._ontology = ontology

    @property
    def tool_id(self) -> str:
        return TOOL_ID

    @property
    def name(self) -> str:
        return "Corroboration Query"

    @property
    def tool_type(self) -> ToolType:
        return ToolType.INFRA_SERVICE

    @property
    def description(self) -> str:
        return (
            "Check whether other crew members hold memories that corroborate a claim, and how independently: "
            "corroborated or not, a score, how many of the matching memories have an independent anchor, whether it "
            "looks like an echo without independent evidence (cascade risk), and who holds them, by callsign and "
            "department. It shows no memory's content; ask a holder directly to learn more. Your own memories are "
            f"left out. It reads up to {RECALL_K} crew memories nearest to the claim. claim: one statement of at most "
            f"{MAX_CLAIM_CHARS} characters."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "required": ["claim"],
            "properties": {
                "claim": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": MAX_CLAIM_CHARS,
                    "description": "The one statement to check, in plain words.",
                },
            },
        }

    @property
    def output_schema(self) -> dict[str, Any]:
        return {
            "type": "string",
            "description": "Lines: the summary, the figures and the holders by callsign and department.",
        }

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        """One check (module docstring). An input the tool refuses gives an error starting
        ``corroboration_query_invalid:``; a call with no asking agent, or a check that raises, gives an error without
        that mark. Each refusal returns before the service is called."""
        started = time.monotonic()
        if refuse_undeclared_params(self, params) is not None:
            return _refused(UNKNOWN_PARAMETER, started)
        raw = params if type(params) is dict else {}
        claim = raw.get("claim")
        text = claim.strip() if type(claim) is str else ""
        if not text or len(text) > MAX_CLAIM_CHARS:
            return _refused(INVALID_CLAIM, started)
        asker = context.get("agent_id") if type(context) is dict else None
        if type(asker) is not str or not asker:
            return _refused(NO_ASKER, started)
        try:
            result = await self._service.check_corroboration(
                asker, text, k=RECALL_K, identity_registry=self._identities,
            )
            holders, unnamed = self._holders(result.matching_agents)
        except Exception:
            logger.warning("AD-1426 S4: the corroboration check failed for agent %s", asker[:64], exc_info=True)
            return _refused(UNAVAILABLE, started)
        return ToolResult(
            output=_answer(result, holders, unnamed),
            duration_ms=(time.monotonic() - started) * 1000.0,
            metadata=_metadata(result, holders, unnamed),
        )

    def _holders(self, agent_ids: list[str]) -> tuple[list[tuple[str, str]], int]:
        """Each holder id as (callsign, department), sorted, and the number of ids with no certificate or callsign.
        An id is looked up as a sovereign id, then as a slot id; the callsign is the live one for the certificate's
        agent type, else the certificate's own."""
        named: list[tuple[str, str]] = []
        unnamed = 0
        for agent_id in agent_ids:
            cert = None
            if self._identities is not None:
                cert = self._identities.get_by_uuid(agent_id) or self._identities.get_by_slot(agent_id)
            if cert is None:
                unnamed += 1
                continue
            live = self._callsigns.get_callsign(cert.agent_type) if self._callsigns is not None else ""
            callsign = live or cert.callsign
            if not callsign:
                unnamed += 1
                continue
            named.append((callsign, self._department(cert.agent_type)))
        return sorted(named), unnamed

    def _department(self, agent_type: str) -> str:
        """The ontology's department for ``agent_type``, else the standing orders', else ``no department`` (the order
        ``agentic_dispatch`` reads them in for an agent's own identity)."""
        from probos.cognitive.standing_orders import get_department  # at call time, as agentic_dispatch imports it

        found = self._ontology.get_agent_department(agent_type) if self._ontology is not None else None
        return found or get_department(agent_type) or "no department"


def register_corroboration_tool(
    tool_registry: ToolRegistry | None,
    *,
    enabled: bool,
    service: SocialVerificationService | None,
    identity_registry: AgentIdentityRegistry | None,
    callsign_registry: CallsignRegistry | None,
    ontology: Any,
) -> bool:
    """AD-1426 S4: register ``corroboration_query``. False, registering nothing, when ``enabled`` is false (the runtime
    passes ``belief_revision.enabled``), ``tool_registry`` or ``service`` is None, or the registry already holds
    ``TOOL_ID``; True otherwise.

    The scope is ``DEPARTMENTS`` with read for every rank in ``RANK_PERMISSIONS``, as ``drill_query``'s. The
    registry's permission check gives NONE outside that scope before it reads the Captain's grants
    (``drill_query_tool.py:376-377``).
    """
    if not enabled or tool_registry is None or service is None or tool_registry.get(TOOL_ID) is not None:
        return False
    tool_registry.register(
        CorroborationQueryTool(
            service=service, identity_registry=identity_registry, callsign_registry=callsign_registry,
            ontology=ontology,
        ),
        provider="social_verification",
        tags=[TOOL_ID, "corroboration", "read_only"],
        allowed_departments=DEPARTMENTS,
        default_permissions=dict(RANK_PERMISSIONS),
    )
    logger.info("AD-1426 S4: %s registered for the six crew departments (belief_revision.enabled is on)", TOOL_ID)
    return True
