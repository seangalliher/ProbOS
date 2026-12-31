"""AD-1428 S2 (#2076): the census of every call in src/probos that credits an agent.

#2076's acceptance: no path rewards an agent for agreeing or for dissenting, and a test asserts this. This file is
that test. It parses every module under src/probos with ``ast`` and collects each call of the three methods that
write an agent's standing: ``record_outcome`` and ``record_outcome_once`` (the trust network and the registries that
wrap it) and ``record_interaction`` (the Hebbian router; the call's ``rel_type`` is read too). Each call is counted
in a row of ``CREDIT_CENSUS``, which gives its class and the reason it does not reward a position. A new call, a
removed call, a call moved to another file or a changed relationship type fails here until a row says why.

What the scan cannot see: a call through ``getattr`` with a computed name, ``importlib`` or ``exec``; a trust or
Hebbian write through another method name (``create_with_prior``, ``set_weight``, ``merge_identity_records``,
``decay_all``); who calls a wrapper whose own call is a row; the values a producer puts into an effect delivered
later (``crew_finalizer`` builds the crew-session effects ``record_outcome_once`` delivers); code outside
src/probos. Two guards narrow the first: no attribute named after a credit method is read without being called,
and no string equal to one appears outside the listed ``hasattr``.
"""

from __future__ import annotations

import ast
import functools
from collections import Counter
from pathlib import Path
from typing import Any, NamedTuple

from probos.config import TrustDampeningConfig, load_config
from probos.consensus.trust import TrustNetwork
from probos.consensus.trust_history import TRUST_RULES, TRUST_RULES_VERSION

_REPO = Path(__file__).absolute().parents[1]
_SRC = _REPO / "src" / "probos"

CREDIT_METHODS = frozenset({"record_outcome", "record_outcome_once", "record_interaction"})
_REL_POSITION = 3  # record_interaction(source, target, success, rel_type)
DEFAULT_REL = "<default: REL_INTENT>"
DYNAMIC_REL = "<dynamic>"
_THREAD_FANOUT = "src/probos/routers/thread_fanout.py"

CLASSES: dict[str, str] = {
    "verified-result": "a test, a verifier, an approver or the Captain decided the result the credit follows",
    "own-measure": "a reading of the agent's own activity or output; no peer's position enters it",
    "routing-weight": "a routing, strategy, builder-variant or avatar weight, not an agent's trust or social link",
    "peer-or-device": "the trust record of a federation peer or a device, not a crew agent",
    "social-link": "a REL_SOCIAL link strengthened on contact (a reply, a mention, a DM), whatever the message says",
    "peer-judgment": "a peer's vote on a post credits or debits the post's author, never the voter",
    "turned-off": "would reward agreement; config/system.yaml keeps its flag off, as the Captain decided",
}


class Row(NamedTuple):
    count: int
    kind: str
    reason: str


#: (path under the repository, method, relationship type) -> Row. The relationship type is "" for the two
#: record_outcome methods; for record_interaction it is the name or string the call passes, DEFAULT_REL when it
#: passes none, DYNAMIC_REL when the scan cannot read it.
CREDIT_CENSUS: dict[tuple[str, str, str], Row] = {
    ("src/probos/avatars/divergence_detector.py", "record_outcome", ""): Row(2, "own-measure",
        "AD-727 avatar divergence: the gap between one agent's avatar expression and its own measured state lowers or "
        "raises that agent's trust; no peer's view enters"),
    ("src/probos/avatars/divergence_detector.py", "record_interaction", "REL_AVATAR_INTENT"): Row(1, "routing-weight",
        "links an agent to an avatar emotion intent by the match score"),
    ("src/probos/capability_request.py", "record_outcome", ""): Row(1, "verified-result",
        "AD-853: the approver's decision on the agent's own capability request"),
    ("src/probos/cognitive/builder.py", "record_interaction", "REL_BUILDER_VARIANT"): Row(3, "routing-weight",
        "AD-353: build_code to the native or the visiting builder, by the build's result"),
    ("src/probos/cognitive/cognitive_agent.py", "record_outcome", ""): Row(1, "routing-weight",
        "AD-384: an applied strategy's outcome to the strategy advisor, not to the trust network"),
    ("src/probos/cognitive/crew_synth.py", "record_outcome", ""): Row(2, "verified-result",
        "AD-861: the producers of accepted crew-synthesis results (verifier-only agents excluded), and the durable "
        "replay of the same producer effect"),
    ("src/probos/cognitive/crew_trust.py", "record_outcome_once", ""): Row(1, "verified-result",
        "CrewSessionTrustRecorder.drain_pending delivers once each trust effect of a verified crew session result; "
        "crew_finalizer builds the effects from the result's manifest"),
    ("src/probos/cognitive/dreaming.py", "record_outcome", ""): Row(2, "own-measure",
        "_consolidate_trust: agents named in two or more all-success, or all-failed, episodes, while the weight of "
        "that side is above 0. The outcome is what the episode's writer set, and an echo of a peer's post "
        "(peer_repetition) is written as a success, so the credit can follow agreement. AD-1441 S2 (#2342) is to turn "
        "the credit off and to give this row its class"),
    ("src/probos/cognitive/feedback.py", "record_interaction", "'intent'"): Row(2, "routing-weight",
        "AD-234: the Captain's feedback and correction move an intent-to-agent routing weight"),
    ("src/probos/cognitive/feedback.py", "record_outcome", ""): Row(2, "verified-result",
        "the Captain's feedback on an executed plan (each participating agent) and on a correction's retry (the one "
        "agent of the corrected type)"),
    ("src/probos/cognitive/ground_truth.py", "record_outcome", ""): Row(1, "verified-result",
        "AD-528c: a ground-truth provider's VERIFICATION_PASSED or VERIFICATION_FAILED"),
    ("src/probos/cognitive/strategy_advisor.py", "record_interaction", "REL_STRATEGY"): Row(1, "routing-weight",
        "AD-384: whether an applied strategy helped an agent of a type moves the strategy-to-agent-type weight"),
    ("src/probos/federation/a2a/server.py", "record_outcome", ""): Row(1, "peer-or-device",
        "an A2A peer's call outcome, recorded on the federation peer registry"),
    ("src/probos/federation/bridge.py", "record_outcome", ""): Row(2, "peer-or-device",
        "AD-479b and AD-479c: a federation peer's outcome, to its trust record and to the federation Hebbian map"),
    ("src/probos/federation/mcp_server.py", "record_outcome", ""): Row(1, "peer-or-device",
        "an MCP peer's tool-call outcome, to the federation peer registry"),
    ("src/probos/federation/peer.py", "record_outcome", ""): Row(1, "peer-or-device",
        "the federation peer registry writes a peer's outcome to that peer's trust record"),
    ("src/probos/mesh/routing.py", "record_interaction", "REL_AGENT"): Row(1, "routing-weight",
        "record_verification: a verifier-to-target link weighted by a red-team verification result (REL_AGENT)"),
    ("src/probos/proactive.py", "record_interaction", "REL_SOCIAL"): Row(1, "social-link",
        "AD-453: a crew DM strengthens the sender-to-recipient link, whatever the message says"),
    ("src/probos/proactive.py", "record_outcome", ""): Row(2, "own-measure",
        "AD-414: a proactive think that ran (with its duty bonus), and a cycle that ends in silence while "
        "trust_no_response_weight is above 0; neither reads what a peer said"),
    (_THREAD_FANOUT, "record_outcome", ""): Row(1, "turned-off",
        "AD-958 _record_conversation_trust: a converged group chat would credit its distinct contributors, sorted and "
        "capped at conversation_trust_max_outcomes (default 4), which rewards agreement. The Captain's decision 1 on "
        "#2076 (2026-12-29, #2314) turned it off: conversation_trust_enabled is false in config/system.yaml and in "
        "the model, so the call is not reached"),
    ("src/probos/runtime.py", "record_interaction", DEFAULT_REL): Row(2, "routing-weight",
        "an intent name to the agent that served it, by the result's success"),
    ("src/probos/runtime.py", "record_outcome", ""): Row(3, "verified-result",
        "AD-1272: a red-team verdict on a produced result, weighted by its Shapley share; a device actuation after an "
        "approved vote (a device record); AD-155: QA test results"),
    ("src/probos/skill_request.py", "record_outcome", ""): Row(1, "verified-result",
        "the approver's decision on the agent's own skill request"),
    ("src/probos/substrate/device_service.py", "record_outcome", ""): Row(1, "peer-or-device",
        "AD-843c-1: a device's actuation result, to the device's trust record"),
    ("src/probos/ward_room/messages.py", "record_interaction", "REL_SOCIAL"): Row(2, "social-link",
        "AD-453: a Ward Room reply strengthens the author-to-thread-author link and a mention the author-to-mentioned "
        "link, whatever the reply says"),
    ("src/probos/ward_room_router.py", "record_outcome", ""): Row(1, "peer-judgment",
        "AD-426: a crew member's up or down vote on a post credits or debits the post's author, never the voter "
        "(BF-934: a repeated vote earns nothing). The Architect classed it outside the rule on 2026-12-18: it credits "
        "being judged useful by a peer, not taking a side. The Captain may reclassify it"),
}


NO_SOURCE = "<names none>"
DEFAULT_WEIGHT = "<default: 1.0>"
#: AD-1439: the receivers whose ``record_outcome`` is not the trust network's (rows above say what they are).
_NOT_THE_TRUST_NETWORK = frozenset({
    "self._strategy_advisor", "self._runtime.federation_peer_registry", "hebbian_map",
})

#: AD-1439 (#2344): the source and the weight of every call that reaches the trust network, by file and line order, as
#: the call writes them. A change here is a change of the scoring rules: see ``_RULES_MOVED``.
CREDIT_SOURCES: dict[str, tuple[tuple[str, str], ...]] = {
    "src/probos/avatars/divergence_detector.py": (
        ("avatar_divergence", "result.magnitude * neg_weight"), ("avatar_divergence", "result.magnitude * pos_weight"),
    ),
    "src/probos/capability_request.py": (("capability_request", "1.0"),),
    "src/probos/cognitive/crew_synth.py": (("payload['source']", DEFAULT_WEIGHT), ("crew_synth", DEFAULT_WEIGHT)),
    "src/probos/cognitive/dreaming.py": (
        ("dream_consolidation", "self.config.trust_boost"), ("dream_consolidation", "self.config.trust_penalty"),
    ),
    "src/probos/cognitive/feedback.py": (("captain_feedback", DEFAULT_WEIGHT), ("captain_correction", DEFAULT_WEIGHT)),
    "src/probos/cognitive/ground_truth.py": (("ground_truth_verification", "weight"),),
    "src/probos/federation/bridge.py": (("federation_outcome", "1.0"),),
    "src/probos/federation/peer.py": (("federation_outcome", "1.0"),),
    "src/probos/proactive.py": (("proactive_silence", "no_response_weight"), ("proactive_think", "trust_weight")),
    _THREAD_FANOUT: (("conversation", "o.weight"),),
    "src/probos/runtime.py": (
        ("red_team_verification", "shapley_weight"), ("device", DEFAULT_WEIGHT), ("system_qa", "weight"),
    ),
    "src/probos/skill_request.py": (("skill_request", "1.0"),),
    "src/probos/substrate/device_service.py": (("device", DEFAULT_WEIGHT),),
    "src/probos/ward_room_router.py": (("ward_room_endorsement", "0.05"),),
}
#: One kind of evidence that two files record: a device's result, and a peer ship's.
SHARED_SOURCES = {"device": 2, "federation_outcome": 2}

#: AD-1439: what is pinned of each rules version: the shipped settings, the (role, success, weight) of each crew-session
#: effect as cognitive/crew_trust.py writes it, and worked examples of the network's arithmetic (``_worked_examples``).
#: Not pinned: what a caller works out before it passes a weight, such as a Shapley share or an avatar's divergence.
#: An entry is never edited after its version has shipped; a change is a new entry.
SHIPPED_RULES: dict[int, dict[str, Any]] = {
    1: {
        "prior": (2.0, 2.0),
        "dream": (0.1, 0.1),
        "proactive": (0.1, 0.0, 0.1),
        "qa": (1.0, 2.0),
        "avatar": (0.4, 0.1),
        "ground_truth": (1.0, 0.5),
        "dampening": {
            "dampening_window_seconds": 300.0,
            "dampening_geometric_factors": (1.0, 0.75, 0.5, 0.25),
            "dampening_floor": 0.25,
            "hard_trust_floor": 0.05,
            "cascade_agent_threshold": 3,
            "cascade_department_threshold": 2,
            "cascade_delta_threshold": 0.15,
            "cascade_window_seconds": 300.0,
            "cascade_global_dampening": 0.5,
            "cascade_cooldown_seconds": 600.0,
            "cold_start_observation_threshold": 20.0,
            "cold_start_dampening_floor": 0.5,
        },
        "crew_session": (
            ("child_producer", "True", "max(float(shapley.get(vote_key, 0.0)), 0.1)"),
            ("child_verifier", "True", "1.0"),
            ("facilitator", "True", "max(float(shapley.get(facilitator_vote_key, 0.0)), 0.1)"),
            ("final_verifier", "True", "1.0"),
            ("child_producer", "False", "1.0"),
            ("child_verifier", "True", "1.0"),
            ("child_verifier", "True", "1.0"),
            ("facilitator", "False", "1.0"),
            ("final_verifier", "True", "1.0"),
        ),
        "worked": {
            "new agent": (5.25, 3.0),
            "mature agent": (22.75, 11.0),
            "at the hard floor": (2.0, 19.0),
            "in a cascade": (2.5, 2.0),
        },
    },
}
_RULES_MOVED = (
    "The scoring rules moved. Raise TRUST_RULES_VERSION in consensus/trust_history.py, add a line to TRUST_RULES that "
    "says what the new version means, and add its entry to SHIPPED_RULES here (AD-1439, #2344)."
)


def credit_sources(source: str) -> tuple[tuple[str, str], ...]:
    """The (source, weight) of each ``record_outcome`` call in ``source`` that reaches the trust network, by line."""
    found: list[tuple[int, str, str]] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr != "record_outcome" or ast.unparse(node.func.value) in _NOT_THE_TRUST_NETWORK:
            continue
        passed = {
            kw.arg: kw.value.value
            if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str) else ast.unparse(kw.value)
            for kw in node.keywords
        }
        found.append((node.lineno, passed.get("source", NO_SOURCE), passed.get("weight", DEFAULT_WEIGHT)))
    return tuple((name, weight) for _line, name, weight in sorted(found))


def crew_session_weights(source: str) -> tuple[tuple[str, str, str], ...]:
    """The (role, success, weight) of each crew-session effect that ``source`` makes, by line, as it writes them."""
    found: list[tuple[int, str, str, str]] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "CrewTrustEffect.create":
            passed = {kw.arg: ast.unparse(kw.value) for kw in node.keywords}
            found.append((node.lineno, passed["role"].strip("'"), passed["success"], passed["weight"]))
    return tuple((role, success, weight) for _line, role, success, weight in sorted(found))


def _pair(network: TrustNetwork, agent: str) -> tuple[float, float]:
    raw = network.raw_scores()[agent]
    return raw["alpha"], raw["beta"]


def _worked_examples(dampening: TrustDampeningConfig) -> dict[str, tuple[float, float]]:
    """What the network makes of outcomes of full weight, + a success and - a failure, from a start that is given."""
    worked: dict[str, tuple[float, float]] = {}
    for example, alpha, beta, outcomes in (
        ("new agent", 2.0, 2.0, "+++++-"),
        ("mature agent", 20.0, 10.0, "+++++-"),  # no cold start: the fourth and the fifth success count a quarter
        ("at the hard floor", 1.0, 19.0, "-+"),  # a score of exactly 0.05: the failure moves nothing
    ):
        network = TrustNetwork(dampening_config=dampening)
        network.create_with_prior("agent-a", alpha, beta)
        for outcome in outcomes:
            network.record_outcome("agent-a", outcome == "+")
        worked[example] = _pair(network, "agent-a")

    network = TrustNetwork(dampening_config=dampening)
    network.set_department_lookup({"agent-a": "science", "agent-b": "science", "agent-c": "medical"}.get)
    for agent in ("agent-a", "agent-b", "agent-c"):
        network.record_outcome(agent, True, weight=2.0)  # each moves far enough to count, and the third trips it
    network.record_outcome("agent-d", True)
    worked["in a cascade"] = _pair(network, "agent-d")
    return worked


def _rel_label(call: ast.Call) -> str:
    """The relationship type a ``record_interaction`` call passes, as the scan can read it."""
    if any(isinstance(arg, ast.Starred) for arg in call.args) or any(kw.arg is None for kw in call.keywords):
        return DYNAMIC_REL
    node = next((kw.value for kw in call.keywords if kw.arg == "rel_type"), None)
    if node is None and len(call.args) > _REL_POSITION:
        node = call.args[_REL_POSITION]
    if node is None:
        return DEFAULT_REL
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return repr(node.value)
    return DYNAMIC_REL


def credit_calls(source: str) -> list[tuple[str, str, int]]:
    """Each call of a credit method in ``source``, by line: (method, relationship type, line)."""
    found: list[tuple[str, str, int]] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""
        if name in CREDIT_METHODS:
            found.append((name, _rel_label(node) if name == "record_interaction" else "", node.lineno))
    return sorted(found, key=lambda item: item[2])


def uncalled_reads(source: str) -> list[tuple[str, str, int]]:
    """Each attribute named after a credit method that is not called, and each string equal to one."""
    tree = ast.parse(source)
    called = {id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
    found: list[tuple[str, str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr in CREDIT_METHODS and id(node) not in called:
            found.append(("attribute", node.attr, node.lineno))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in CREDIT_METHODS:
            found.append(("string", node.value, node.lineno))
    return sorted(found, key=lambda item: item[2])


@functools.cache
def _sources() -> dict[str, str]:
    return {
        path.relative_to(_REPO).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(_SRC.rglob("*.py"))
    }


def _measured() -> Counter[tuple[str, str, str]]:
    counts: Counter[tuple[str, str, str]] = Counter()
    for path, source in _sources().items():
        for name, rel, _line in credit_calls(source):
            counts[(path, name, rel)] += 1
    return counts


def _problem(key: tuple[str, str, str], measured: int, recorded: int) -> str:
    path, method, rel = key
    shown = f"{method} (rel_type {rel})" if rel else method
    return (
        f"{path}: {shown} is called {measured} time(s); CREDIT_CENSUS records {recorded}. A call that credits an "
        "agent needs a row in tests/test_ad1428_s2_credit_census.py with a class from CLASSES and a reason that says "
        "why it does not reward agreeing or dissenting (#2076). A call that rewards either is not allowed: ask the "
        "Architect first. A call removed, or moved to another file, changes its row's count."
    )


_SYNTHETIC = '''\
"""tn.record_outcome("a") in a docstring is not a call"""
from probos.mesh.routing import REL_SOCIAL
import probos.mesh.routing as routing

def credit(tn, hebb, kwargs, args):
    tn.record_outcome("a", success=True)
    record_outcome("b", True)
    tn._record_outcome("c", True)
    later = tn.record_outcome_once
    hebb.record_interaction("a", "b", True)
    hebb.record_interaction("a", "b", True, REL_SOCIAL)
    hebb.record_interaction(source="a", target="b", success=True, rel_type=routing.REL_SOCIAL)
    hebb.record_interaction("a", "b", True, rel_type="social")
    hebb.record_interaction("a", "b", True, **kwargs)
    hebb.record_interaction(*args)
    # tn.record_outcome("comment")
    return later
'''


def test_every_credit_call_in_src_is_a_census_row_and_every_row_is_one() -> None:
    """C1 (#2076 acceptance line 3): the AST count of each (path, method, relationship type) equals its row."""
    measured = _measured()
    recorded = Counter({key: row.count for key, row in CREDIT_CENSUS.items()})
    problems = [
        _problem(key, measured[key], recorded[key])
        for key in sorted(measured.keys() | recorded.keys())
        if measured[key] != recorded[key]
    ]
    assert problems == [], "\n".join(problems)
    assert (sum(recorded.values()), len(CREDIT_CENSUS)) == (39, 26)


def test_every_credit_names_its_own_source() -> None:
    """AD-1439 acceptance line 4: no call leaves its source out or takes another caller's."""
    measured = {path: found for path, text in _sources().items() if (found := credit_sources(text))}
    assert measured == CREDIT_SOURCES, _RULES_MOVED
    assert sum(len(calls) for calls in CREDIT_SOURCES.values()) == 21
    owners: dict[str, set[str]] = {}
    for path, calls in CREDIT_SOURCES.items():
        for name, _weight in calls:
            assert name not in {NO_SOURCE, "unnamed", "verification"}, path
            owners.setdefault(name, set()).add(path)
    assert {name: len(paths) for name, paths in owners.items() if len(paths) > 1} == SHARED_SOURCES
    # The one source that is read at run time is written by the same file.
    assert _sources()["src/probos/cognitive/crew_synth.py"].count('"source": "crew_synth",') == 1


def test_the_rules_version_names_the_scoring_rules_in_force() -> None:
    """AD-1439: a change of what SHIPPED_RULES pins fails here until the version goes up and says what it means.

    That is the settings, the crew-session effects and four worked examples; its comment names what is not pinned.
    """
    assert sorted(TRUST_RULES) == list(range(1, TRUST_RULES_VERSION + 1)) == sorted(SHIPPED_RULES), _RULES_MOVED
    assert all(len(meaning) >= 40 for meaning in TRUST_RULES.values())
    config = load_config(_REPO / "config" / "system.yaml")
    measured = {
        "prior": (config.consensus.trust_prior_alpha, config.consensus.trust_prior_beta),
        "dream": (config.dreaming.trust_boost, config.dreaming.trust_penalty),
        "proactive": (
            config.proactive_cognitive.trust_reward_weight, config.proactive_cognitive.trust_no_response_weight,
            config.proactive_cognitive.trust_duty_bonus,
        ),
        "qa": (config.qa.trust_reward_weight, config.qa.trust_penalty_weight),
        "avatar": (
            config.avatar_telemetry.divergence_negative_weight, config.avatar_telemetry.divergence_positive_weight,
        ),
        "ground_truth": (
            config.ground_truth.trust_feedback_success_weight, config.ground_truth.trust_feedback_failure_weight,
        ),
        "dampening": config.trust_dampening.model_dump(),
        "crew_session": crew_session_weights(_sources()["src/probos/cognitive/crew_trust.py"]),
        "worked": _worked_examples(config.trust_dampening),
    }
    assert measured == SHIPPED_RULES[TRUST_RULES_VERSION], _RULES_MOVED


def test_the_scan_on_a_synthetic_module() -> None:
    """C2: attribute and bare-name calls count; a docstring, a comment, another name and an uncalled read do not;
    each way of passing rel_type is read."""
    assert credit_calls(_SYNTHETIC) == [
        ("record_outcome", "", 6),
        ("record_outcome", "", 7),
        ("record_interaction", DEFAULT_REL, 10),
        ("record_interaction", "REL_SOCIAL", 11),
        ("record_interaction", "REL_SOCIAL", 12),
        ("record_interaction", "'social'", 13),
        ("record_interaction", DYNAMIC_REL, 14),
        ("record_interaction", DYNAMIC_REL, 15),
    ]
    assert uncalled_reads(_SYNTHETIC) == [("attribute", "record_outcome_once", 9)]


def test_no_credit_method_is_read_without_a_call_or_named_by_a_string() -> None:
    """C3: the guard on the scan's first gap. Every reference is listed, a repeat included: the one allowed is the
    string AD-958's ``hasattr`` check passes, once, inside ``_record_conversation_trust``."""
    found = [(path, kind, name) for path, source in _sources().items() for kind, name, _line in uncalled_reads(source)]
    assert found == [(_THREAD_FANOUT, "string", "record_outcome")]
    tree = ast.parse(_sources()[_THREAD_FANOUT])
    (holder,) = [
        fn for fn in tree.body
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name == "_record_conversation_trust"
    ]
    checks = [
        node for node in ast.walk(holder)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "hasattr"
        and any(isinstance(arg, ast.Constant) and arg.value == "record_outcome" for arg in node.args)
    ]
    assert len(checks) == 1  # with the one-entry list above, the module's only such string is this argument


def test_every_row_has_a_known_class_and_a_reason_and_only_social_links_are_social() -> None:
    """C4: a row is a judgment a reviewer can read; REL_SOCIAL rows are exactly the social-link rows."""
    for key, row in CREDIT_CENSUS.items():
        assert row.kind in CLASSES, key
        assert row.count >= 1 and len(row.reason) >= 40, key
        assert key[2] != DYNAMIC_REL, key
        assert (key[2] in {"REL_SOCIAL", "'social'"}) is (row.kind == "social-link"), key


def test_the_conversation_credit_is_the_one_call_that_rewards_agreement_and_it_is_turned_off() -> None:
    """C5: AD-958 is decided (#2314): one turned-off row, held by _record_conversation_trust, and the shipped flag."""
    turned_off = {key: row for key, row in CREDIT_CENSUS.items() if row.kind == "turned-off"}
    assert list(turned_off) == [(_THREAD_FANOUT, "record_outcome", "")]
    reason = turned_off[(_THREAD_FANOUT, "record_outcome", "")].reason
    assert "#2076" in reason and "Captain" in reason and "AD-958" in reason
    shipped = (_REPO / "config" / "system.yaml").read_text(encoding="utf-8")
    assert shipped.count("\n  conversation_trust_enabled: false\n") == 1
    tree = ast.parse(_sources()[_THREAD_FANOUT])
    holders = [
        fn.name for fn in tree.body
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and credit_calls(ast.unparse(fn))
    ]
    assert holders == ["_record_conversation_trust"]


def test_the_endorsement_credits_the_post_author_and_never_the_voter() -> None:
    """C6: AD-426 is recorded as a peer judgment of the author; its call names the author as the credited id."""
    row = CREDIT_CENSUS[("src/probos/ward_room_router.py", "record_outcome", "")]
    assert row.kind == "peer-judgment" and "AD-426" in row.reason
    calls = [
        node for node in ast.walk(ast.parse(_sources()["src/probos/ward_room_router.py"]))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "record_outcome"
    ]
    assert len(calls) == 1
    keywords = {kw.arg: kw.value for kw in calls[0].keywords}
    assert isinstance(keywords["agent_id"], ast.Name) and keywords["agent_id"].id == "author_id"
    assert isinstance(keywords["verifier_id"], ast.Name) and keywords["verifier_id"].id == "agent_id"
