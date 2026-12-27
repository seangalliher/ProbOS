"""ProbOS API — Chat & Self-Mod routes (AD-247, AD-308)."""

from __future__ import annotations

import asyncio
import dataclasses
import logging
import time
from typing import Any, Callable

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from probos.api_models import (
    BuildRequest, ChatRequest, ChatToolGrantRequest, DesignRequest,
    EnrichRequest, SelfModRequest,
)
from probos.events import EventType
from probos.execution.turn_provenance import captain_conversation
# BF-790: the fan-out branch must tell a policy refusal from an outage.
from probos.mesh.pre_intent_auth import IntentAuthorizationDenied
from probos.cognitive.commands.personality_command import (
    handle_personality_command,
    is_personality_command,
)
from probos.cognitive.live_call import mark_live_call  # AD-1436
from probos.routers.deps import (
    WebSocketBroadcast, broadcast_ws_event, get_pending_designs, get_runtime,
    get_task_tracker, get_ws_broadcast,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])

# #1794: how much of an agent's own reply its @-mention fan-out episode
# indexes (the reflection). 600 is the cap the group fan-out applies as
# shipped (memory.group_reflection_max_chars with enrichment enabled in
# config/system.yaml), so a reply is indexed to the same length whichever
# fan-out stored it.
_MENTION_REFLECTION_MAX_CHARS = 600


@router.post("/chat")
async def chat(
    req: ChatRequest,
    runtime: Any = Depends(get_runtime),
    track_task: Callable = Depends(get_task_tracker),
    broadcast: WebSocketBroadcast | None = Depends(get_ws_broadcast),
    pending_designs: dict = Depends(get_pending_designs),
) -> dict[str, Any]:
    text = req.message.strip()

    # Handle slash commands directly (don't send through NL decomposer)
    if text.startswith('/'):
        # /build command handled here (needs _run_build closure) — AD-304
        parts = text.split(None, 1)
        if parts[0].lower() == "/build":
            args = parts[1] if len(parts) > 1 else ""
            build_parts = args.split(":", 1) if args else ["", ""]
            title = build_parts[0].strip()
            description = build_parts[1].strip() if len(build_parts) > 1 else ""
            if not title:
                return {"response": "Usage: /build <title>: <description>", "dag": None, "results": None}
            import uuid
            from probos.routers.build import _run_build
            build_id = uuid.uuid4().hex[:12]
            track_task(_run_build(
                BuildRequest(title=title, description=description),
                build_id,
                runtime,
            ), name=f"build-{build_id}")
            return {
                "response": f"Build '{title}' submitted (id: {build_id}). Progress will appear below.",
                "build_id": build_id,
                "dag": None,
                "results": None,
            }
        # /design command handled here (needs _run_design closure) — AD-308
        elif parts[0].lower() == "/design":
            args = parts[1] if len(parts) > 1 else ""
            design_parts = args.split(":", 1) if args else ["", ""]
            feature = design_parts[0].strip()
            phase = ""
            if len(design_parts) > 1:
                feature = design_parts[1].strip()
                phase = design_parts[0].strip()
                if not phase.lower().startswith("phase") and not phase.isdigit():
                    feature = args.strip()
                    phase = ""
            elif feature:
                pass
            if not feature:
                return {"response": "Usage: /design <feature description> or /design phase 31: <feature>", "dag": None, "results": None}
            import uuid as _uuid_design
            from probos.routers.design import _run_design
            design_id = _uuid_design.uuid4().hex[:12]
            track_task(_run_design(
                DesignRequest(feature=feature, phase=phase),
                design_id,
                runtime,
                pending_designs,
            ), name=f"design-{design_id}")
            return {
                "response": f"Design request submitted (id: {design_id}). The Architect is analyzing...",
                "design_id": design_id,
                "dag": None,
                "results": None,
            }
        from probos.api import _handle_slash_command
        return await _handle_slash_command(text, runtime)

    # AD-397/BF-009: @callsign direct message routing
    # BF #467: only treat as DM directive when @callsign is the leading token.
    # "@Tucker hello" -> DM. "Hello @Tucker, can you help?" -> broadcast.
    from probos.crew_profile import (
        extract_all_leading_callsign_mentions,
        extract_callsign_mention,
        is_directed_mention,
    )

    # BF-1057 (#2142) slice 2a (D4-D5): the registry's callsigns, read for this message, so that every parser below
    # reads @O'Brien and @Number One whole; each name is then looked up in this same registry. Read only when the text
    # holds an "@" (every mention begins with one), so a plain message leaves the registry unread, as before.
    known_callsigns = runtime.callsign_registry.all_callsigns().values() if "@" in text else ()

    # BF (2026-05-11): Attachment augmentation for callsign-DM paths.
    # The mention-fan-out and legacy single-mention branches below early-return
    # without running the attachment pipeline at line ~257, silently dropping
    # any image / PDF / text attachment when the message starts with @callsign.
    # When a mention is present AND there are attachments, augment `text`
    # (and `req.message`) with extracted attachment text + image markers so
    # the receiving agent at least sees the attachment in its prompt.
    # Tier-2 log-and-degrade: failures fall back to original text.
    if req.attachment_ids and is_directed_mention(text, known_callsigns=known_callsigns):
        _cfg_attach = getattr(runtime.config, "attachments", None)
        if _cfg_attach is not None and getattr(_cfg_attach, "enabled", False):
            from probos.cognitive.vision_dispatch import (
                augment_prompt_with_attachment_text,
            )
            _store = _get_attachment_store(runtime)

            async def _mime_lookup_dm(content_hash: str) -> str | None:
                return await _store.mime_for(content_hash)

            augmented = await augment_prompt_with_attachment_text(
                prompt=text,
                attachment_ids=list(req.attachment_ids),
                store=_store,
                mime_lookup=_mime_lookup_dm,
                text_extraction_max_bytes=_cfg_attach.text_extraction_max_bytes,
                pdf_extraction_enabled=_cfg_attach.pdf_extraction_enabled,
            )
            if augmented != text:
                text = augmented
                req = req.model_copy(update={"message": augmented})

    # AD-719: multi-mention fan-out branch — also handles SINGLE mentions
    # (>= 1) so attribution + episodic-write parity is consistent. The legacy
    # single-mention DM path below is kept only as fall-through for unrelated
    # callsign edge cases (parse misses).
    if is_directed_mention(text, known_callsigns=known_callsigns):
        all_callsigns, remaining_message = extract_all_leading_callsign_mentions(text, known_callsigns=known_callsigns)
        # BF-287 (2026-05-13): AD-719 spec was single-mention → legacy DM
        # path (response field), multi-mention → fan-out (per_agent_replies).
        # The original implementation used ``>= 1`` which caught EVERY mention
        # in the fan-out branch, breaking the four AD-719 single-mention
        # contract tests + producing "(callsign not recognized)" stubs for
        # unresolved single mentions instead of falling through to NL. ``>= 2``
        # restores the documented behavior.
        if len(all_callsigns) >= 2:
            t_start_fanout = time.monotonic()
            from probos.api_models import PerAgentReply
            from probos.types import IntentMessage as _IntentMessage

            # AD-791g (#792): seed the single shared main-chat thread and log
            # the Captain's turn into it. Flag-less honest-degrade — gated only
            # on store-presence (mirrors AD-791a). Store absent → thread_id on
            # the N intents stays None and the fan-out episode keeps
            # chat_thread_id="" (byte-identical to pre-AD-791g). Tier-2: any
            # store failure logs + drops back to the store-absent path; replies
            # are never blocked.
            _main_thread_store = getattr(runtime, "chat_thread_store", None)
            # #1794 A5: the main-chat thread as the seed resolved it, for the
            # plan-mode gate each recipient's turn opens below.
            _main_thread: Any = None
            if _main_thread_store is not None:
                from probos.threads import MAIN_CHAT_THREAD_ID
                try:
                    _main_thread = _main_thread_store.get_or_create_system_thread(
                        MAIN_CHAT_THREAD_ID, title="Main Chat",
                    )
                    _main_thread_store.append_message(
                        MAIN_CHAT_THREAD_ID,
                        author_id="captain",
                        role="captain",
                        body=remaining_message,
                        metadata={
                            "source": "multi_agent_chat",
                            "mentions": all_callsigns,
                        },
                    )
                except Exception as e:
                    logger.warning(
                        "AD-791g: main-chat thread seed/append failed: %s: %s; "
                        "continuing flag-less — intents carry thread_id=None, "
                        "replies unaffected",
                        type(e).__name__, e,
                    )
                    _main_thread_store = None

            resolved_list: list[tuple[str, dict[str, Any] | None]] = []
            for cs in all_callsigns:
                resolved_list.append((cs, runtime.callsign_registry.resolve(cs)))

            # #1794 A5: the recipients whose turn plan mode may have governed,
            # read by the episode loop below, which marks their episodes so
            # dreaming keeps them as memory and learns nothing from them
            # (AD-1156 A-4). Keyed by agent id: a recipient named twice is
            # marked if either turn was governed (plan mode only withholds,
            # so marking errs safe).
            _plan_governed: set[str] = set()
            from probos.cognitive.agent_mode import (
                open_plan_mode_reply_gate,
                open_plan_mode_session_gate,
            )

            async def _send_one(callsign: str, resolved: dict[str, Any] | None) -> PerAgentReply:
                if resolved is None:
                    return PerAgentReply(
                        agent_id="",
                        callsign=callsign,
                        text="(callsign not recognized)",
                        status="unresolved",
                    )
                if resolved.get("agent_id") is None:
                    return PerAgentReply(
                        agent_id="",
                        callsign=resolved.get("callsign", callsign),
                        text="(not currently on duty)",
                        status="off_duty",
                    )
                if not remaining_message:
                    return PerAgentReply(
                        agent_id=resolved["agent_id"],
                        callsign=resolved["callsign"],
                        text="(no message — append text after the mentions)",
                        status="no_message",
                    )
                # #1794 A5: this turn reads its mode itself (it sends no
                # is_group_chat): on the main-chat thread while the seed holds,
                # otherwise on the agent's own default thread (BF-698's third
                # source). Open the gate on that same thread before the send and
                # ask it once the answer is back, as the one-to-one route and the
                # CLI session do. None, reading nothing, unless agent modes and
                # the dm_agentic loop are on and a thread store exists.
                if _main_thread_store is not None:
                    plan_gate = open_plan_mode_reply_gate(
                        runtime, _main_thread_store, _main_thread,
                        agent_id=resolved["agent_id"],
                    )
                else:
                    plan_gate = open_plan_mode_session_gate(
                        runtime, getattr(runtime, "chat_thread_store", None),
                        resolved["agent_id"], resolved["callsign"],
                    )
                intent = _IntentMessage(
                    intent="direct_message",
                    params={
                        "text": remaining_message,
                        "from": "hxi_profile",  # match per-agent chat path so agent direct_message handler treats it as a real DM
                        "session": True,
                        "session_history": [],
                    },
                    target_agent_id=resolved["agent_id"],
                    ttl_seconds=60.0,  # AD-636
                    thread_id=(MAIN_CHAT_THREAD_ID if _main_thread_store is not None else None),  # AD-791g
                )
                # AD-1436 (#2262): spoken when the main chat's thread, as the seed above read it, is in a live call.
                mark_live_call(intent.params, _main_thread)
                try:
                    with captain_conversation(resolved["agent_id"]):
                        result = await runtime.intent_bus.send(
                            intent, raise_on_denial=True,
                        )
                except IntentAuthorizationDenied:
                    # BF-790: caught HERE, ahead of the broad catch below, for
                    # two reasons. Without the opt-in a denial returned ``None``
                    # and this recipient rendered as an ordinary empty reply --
                    # a refusal wearing an outage costume (DP 13(c)). And unlike
                    # the two single-agent routes, this one must NOT reach the
                    # app-wide 403: a fan-out has other recipients, and letting
                    # one denial 403 the whole request would erase replies that
                    # were authorised and did arrive. Per-recipient refusal is
                    # the honest shape for a per-recipient decision.
                    logger.info(
                        "BF-790: fan-out to %s denied by policy; the other "
                        "recipients are unaffected",
                        resolved.get("callsign", callsign),
                    )
                    return PerAgentReply(
                        agent_id=resolved["agent_id"],
                        callsign=resolved["callsign"],
                        text="(refused -- not permitted)",
                        # BF-813: the agent never saw this request, so it never
                        # said this. Without the marker the placeholder was
                        # persisted as a role="agent" transcript row AND written
                        # to episodic memory, where it becomes recallable
                        # context -- the ship manufacturing a memory of an agent
                        # announcing its own refusal. Measured against a bus
                        # denying one of two recipients.
                        status="refused",
                    )
                except Exception as e:
                    logger.warning(
                        "AD-719 fan-out send failed for %s: %s: %s; "
                        "returning stub reply, other recipients unaffected",
                        resolved.get("callsign", callsign), type(e).__name__, e,
                    )
                    return PerAgentReply(
                        agent_id=resolved["agent_id"],
                        callsign=resolved["callsign"],
                        text="(delivery failed)",
                        status="delivery_failed",
                    )
                # AD-1248: composed ONCE here, so both sinks on this route --
                # the per-agent HTTP reply and the main-chat thread append
                # below -- carry the same text. Composed whenever a result
                # exists, THEN tested for emptiness: a run that produced no
                # prose but DID fail a tool has the disclosure as its only
                # truthful content, and gating on ``result.result`` first turns
                # that into a false "(no response)".
                from probos.dm_reply import DmReply

                _rendered = (
                    str(DmReply.from_intent_result(result).render())
                    if result is not None else ""
                )
                # #1794 A5: the gate's second read, after the agent's last pass.
                if plan_gate is not None and plan_gate.withholds():
                    _plan_governed.add(resolved["agent_id"])
                return PerAgentReply(
                    agent_id=resolved["agent_id"],
                    callsign=resolved["callsign"],
                    text=str(_rendered or "(no response)"),
                    # BF-813: typed, so the sinks below never have to decide
                    # from prose whether an agent spoke. An agent that genuinely
                    # replies with the literal text of a placeholder was being
                    # dropped from the transcript by the string match.
                    status="" if _rendered else "no_response",
                )

            per_agent_replies_list = await asyncio.gather(
                *[_send_one(cs, r) for cs, r in resolved_list],
            )
            per_agent_replies = list(per_agent_replies_list)

            # AD-791g (#792): log each REAL agent reply into the shared
            # main-chat thread. Skip stub/placeholder replies (unresolved,
            # off-duty, no-message, delivery-failed, empty) so the thread
            # carries only genuine turns. Gated on store-presence; tier-2
            # honest-degrade per reply (one failure never blocks the others
            # or the HTTP response).
            #
            # BF-813: the same predicate now also gates the episodic sink
            # below, which previously admitted every reply carrying an
            # agent_id -- so "(delivery failed)" and "(refused -- not
            # permitted)" were skipped here and stored there. It is typed
            # rather than string-matched, because an agent that genuinely
            # replied with a placeholder's exact text was being dropped.
            def _is_genuine_agent_turn(reply: PerAgentReply) -> bool:
                """Did the agent actually say this?"""
                return bool(reply.agent_id) and not getattr(reply, "status", "")

            if _main_thread_store is not None:
                for _reply in per_agent_replies:
                    if not _is_genuine_agent_turn(_reply):
                        continue
                    try:
                        _main_thread_store.append_message(
                            MAIN_CHAT_THREAD_ID,
                            author_id=_reply.agent_id,
                            role="agent",
                            body=_reply.text,
                            metadata={
                                "source": "multi_agent_chat",
                                "callsign": _reply.callsign,
                            },
                        )
                    except Exception as e:
                        logger.warning(
                            "AD-791g: main-chat reply append failed for %s: "
                            "%s: %s; continuing — thread gap accepted, replies "
                            "still returned",
                            _reply.callsign, type(e).__name__, e,
                        )
                        continue

            # Episodic write per resolved fan-out reply (one episode per
            # (captain_turn, replying_agent) pair). Stubs (unresolved /
            # off-duty / delivery-failed without an agent_id) are skipped.
            #
            # BF-813: gated on the SAME predicate as the transcript above. It
            # used to skip only on a missing agent_id, so a refused or
            # failed-delivery placeholder was written as though the agent had
            # spoken it -- a fabricated utterance in recallable memory.
            episodic_memory = getattr(runtime, "episodic_memory", None)
            if episodic_memory is not None:
                t_end_fanout = time.monotonic()
                # #1794: ONE Episode construction, no adapter branch.
                # DreamAdapter.build_episode reads only the dag, results and
                # reflection keys, so on a started vessel (which has an
                # adapter) the old branch stored an episode with no owner, a
                # dag frame and none of the reply. Same shape as the group
                # fan-out (AD-933a, routers/thread_fanout.py).
                from probos.cognitive.episodic import resolve_sovereign_id_from_slot
                from probos.types import EPISODE_PLAN_MODE_KEY, AnchorFrame, Episode
                for reply in per_agent_replies:
                    if not _is_genuine_agent_turn(reply):
                        continue
                    try:
                        episode_input = f"@{reply.callsign} {remaining_message}"
                        # The owner is the agent's sovereign id where its slot
                        # has a certificate, the slot id otherwise.
                        owner_id = resolve_sovereign_id_from_slot(
                            reply.agent_id, runtime.identity_registry,
                        )
                        speaker = reply.callsign or owner_id
                        episode = Episode(
                            timestamp=time.time(),
                            user_input=episode_input,
                            dag_summary={},
                            outcomes=[{
                                "intent": "direct_message",
                                "success": True,
                                "response": reply.text[:500],
                                "callsign": reply.callsign,
                                "source": "multi_agent_chat",
                                # #1794 A5 (AD-1156 A-4): a turn plan mode may have
                                # governed is a conversation, not work done, so
                                # dreaming keeps it as memory and learns nothing.
                                **({EPISODE_PLAN_MODE_KEY: True} if reply.agent_id in _plan_governed else {}),
                            }],
                            agent_ids=[owner_id],
                            duration_ms=(t_end_fanout - t_start_fanout) * 1000,
                            # AD-977 parity: index the agent's own reply, so
                            # its episode is findable by its words, not only
                            # by the Captain's.
                            reflection=f"{speaker} said: {reply.text[:_MENTION_REFLECTION_MAX_CHARS]}",
                            source="multi_agent_chat",  # AD-719 distinct tag
                            anchors=AnchorFrame(
                                channel="chat",
                                trigger_type="at_mention_fanout",
                                participants=["captain", speaker],
                            ),
                        )
                        # AD-791g: anchor the episode to the shared main-chat
                        # thread. Episode + AnchorFrame are BOTH frozen
                        # dataclasses, so we rebuild via
                        # ``dataclasses.replace`` rather than assign in place.
                        # Gated on store-presence → episode is left untouched
                        # (stays chat_thread_id="") when absent, byte-identical
                        # to pre-AD-791g.
                        if (
                            _main_thread_store is not None
                            and episode.anchors is not None
                        ):
                            episode = dataclasses.replace(
                                episode,
                                anchors=dataclasses.replace(
                                    episode.anchors,
                                    chat_thread_id=MAIN_CHAT_THREAD_ID,
                                ),
                            )
                        await episodic_memory.store(episode)
                    except Exception as e:
                        logger.warning(
                            "AD-719 fan-out episode store failed for %s: %s: %s; "
                            "continuing — episodic gap accepted, replies still returned",
                            reply.callsign, type(e).__name__, e,
                        )

            return {
                "response": "",
                "dag": None,
                "results": None,
                "mentions": all_callsigns,
                "per_agent_replies": [r.model_dump() for r in per_agent_replies],
                "thread_id": MAIN_CHAT_THREAD_ID if _main_thread_store is not None else None,  # AD-791g
            }

    mention = extract_callsign_mention(text, known_callsigns=known_callsigns)
    if mention and is_directed_mention(text, known_callsigns=known_callsigns):
        callsign, message_text = mention
        resolved = runtime.callsign_registry.resolve(callsign)
        if resolved is not None:
            if resolved["agent_id"] is None:
                return {
                    "response": f"{resolved['callsign']} is not currently on duty.",
                    "dag": None,
                    "results": None,
                }
            if not message_text:
                return {
                    "response": f"{resolved['callsign']} is available. Send a message: @{callsign} <message>",
                    "dag": None,
                    "results": None,
                }
            from probos.types import IntentMessage
            # AD-791a: inline-callsign branch — resolve the implicit default
            # 1:1 thread for the addressed agent (parity with the
            # /api/agent/{id}/chat handler). Tier-2 log-and-degrade: a
            # thread-store outage cannot block the DM round-trip. The
            # downstream cognitive-layer DM reply pipeline does NOT
            # currently fire from this branch (no episode write today —
            # preserves existing behavior); IntentMessage.thread_id is the
            # wire that AD-791g's future multi-agent main-chat handler can
            # consume.
            _thread_store_inline = getattr(runtime, "chat_thread_store", None)
            _inline_thread = None
            if _thread_store_inline is not None:
                try:
                    _title_inline = resolved["callsign"] or resolved["agent_id"]
                    _inline_thread = (
                        _thread_store_inline.get_or_create_default_for_agent(
                            resolved["agent_id"], _title_inline,
                        )
                    )
                    # AD-794/AD-809: captain-message append moved below
                    # the /personality guard + maybe_auto_name so the
                    # ordering matches agent_chat (Section 2).
                except Exception:
                    logger.warning(
                        "AD-791a: inline-callsign thread resolve failed for %s",
                        resolved["agent_id"], exc_info=True,
                    )
                    _inline_thread = None

            # AD-809: /personality slash command on the @-stripped body.
            # Pure thread-state op — no intent dispatch, no agent reply.
            if (
                _thread_store_inline is not None
                and _inline_thread is not None
                and is_personality_command(message_text)
            ):
                try:
                    _personality_result = handle_personality_command(
                        message_text,
                        thread_id=_inline_thread.id,
                        store=_thread_store_inline,
                    )
                    _thread_store_inline.append_message(
                        _inline_thread.id,
                        author_id="captain",
                        role="captain",
                        body=message_text,
                        metadata={"slash_command": "personality"},
                    )
                    _thread_store_inline.append_message(
                        _inline_thread.id,
                        author_id="system",
                        role="system",
                        body=_personality_result["system_reply"],
                        metadata={
                            "slash_command": "personality",
                            "applied": _personality_result["applied"],
                        },
                    )
                except Exception:
                    logger.warning(
                        "AD-809: inline /personality handler failed for %s",
                        resolved["agent_id"], exc_info=True,
                    )
                    _personality_result = {
                        "system_reply": "Personality command failed; please try again.",
                        "applied": None,
                    }
                # Plain dict matching the inline-callsign branch wire-
                # format (see L344-348 below). ChatResponse has no
                # ``system`` field; the UI selects on the dict key.
                return {
                    "response": _personality_result["system_reply"],
                    "thread_id": _inline_thread.id,
                    "system": True,
                    "applied": _personality_result.get("applied"),
                    "dag": None,
                    "results": None,
                }

            # AD-794: first-turn auto-name from the @-stripped body.
            # Idempotent; only fires on default-state single-participant
            # threads with unlocked titles.
            if _thread_store_inline is not None and _inline_thread is not None:
                try:
                    _renamed_inline = _thread_store_inline.maybe_auto_name(
                        _inline_thread.id, message_text,
                    )
                    if _renamed_inline is not None:
                        _inline_thread = _renamed_inline
                except Exception:
                    logger.warning(
                        "AD-794: inline maybe_auto_name failed for %s",
                        resolved["agent_id"], exc_info=True,
                    )

            # AD-791a: captain-message append (moved below AD-794/809
            # guards per Section 2 ordering).
            if _thread_store_inline is not None and _inline_thread is not None:
                try:
                    _thread_store_inline.append_message(
                        _inline_thread.id,
                        author_id="captain",
                        role="captain",
                        body=message_text,
                        metadata={"source": "inline_callsign"},
                    )
                except Exception:
                    logger.warning(
                        "AD-791a: inline-callsign captain append failed for %s",
                        resolved["agent_id"], exc_info=True,
                    )
            intent = IntentMessage(
                intent="direct_message",
                params={"text": message_text, "from": "hxi", "session": False},
                target_agent_id=resolved["agent_id"],
                ttl_seconds=60.0,  # AD-636: Extended TTL for Captain DMs
                thread_id=_inline_thread.id if _inline_thread is not None else None,  # AD-791a
            )
            # AD-1436 (#2262): this is the agent's own 1:1 thread, read above, and it may be in a live call.
            mark_live_call(intent.params, _inline_thread)
            # BF-790: same opt-in as the 1:1 route. A denial defaulted to
            # ``None`` and rendered "(no response)", which reads as an agent
            # with nothing to say rather than a refused request. The only
            # ``except Exception`` after this wraps the thread append, so the
            # denial reaches the app-wide 403 handler.
            with captain_conversation(resolved["agent_id"]):
                result = await runtime.intent_bus.send(intent, raise_on_denial=True)
            # AD-1248: composed ONCE for this route. It has TWO sinks -- the
            # HTTP response and the thread append below -- and review round 4
            # found exactly this shape concealing on one while disclosing on
            # the other.
            from probos.dm_reply import DmReply

            from probos.cognitive.trace_analysis import result_trace_ref, trace_ref_metadata

            _inline_body = (
                str(DmReply.from_intent_result(result).render())
                if result is not None else ""
            ) or "(no response)"
            response = f"{resolved['callsign']}: {_inline_body}"
            # AD-791a: log the agent reply on the thread for parity with the
            # 1:1 endpoint. The bare ``response`` string is the user-visible
            # text; if it's the "(no response)" fallback we still log it so
            # the message timeline reflects what the operator saw.
            if _inline_thread is not None:
                try:
                    _thread_store_inline.append_message(
                        _inline_thread.id,
                        author_id=resolved["agent_id"],
                        role="agent",
                        body=_inline_body,
                        metadata={
                            "intent_id": intent.id, "source": "inline_callsign",
                            # AD-1421 S2 (#2066): the trace behind this reply, as the 1:1 route keeps it.
                            **trace_ref_metadata(result_trace_ref(result)),
                        },
                    )
                except Exception:
                    logger.warning(
                        "AD-791a: inline-callsign agent-reply append failed for %s",
                        resolved["agent_id"], exc_info=True,
                    )
            return {
                "response": response,
                "dag": None,
                "results": None,
                "thread_id": _inline_thread.id if _inline_thread is not None else None,  # AD-791a
            }
        # Callsign not found — fall through to NL processing

    # AD-720d (Wave 139): vision pipe-through + non-image inline extraction.
    # Fires only when the user attached files. Zero-attachment turns are
    # bit-for-bit unchanged (the existing decomposer path runs as before).
    if req.attachment_ids:
        cfg_attach = getattr(runtime.config, "attachments", None)
        if cfg_attach is not None and getattr(cfg_attach, "enabled", False):
            from probos.cognitive.text_extractor import extract_text  # noqa: F401
            from probos.cognitive.vision_dispatch import build_multimodal_messages
            from probos.types import LLMRequest

            store = _get_attachment_store(runtime)

            async def _mime_lookup(content_hash: str) -> str | None:
                return await store.mime_for(content_hash)

            messages, image_ids, per_attachment = await build_multimodal_messages(
                prompt=text,
                attachment_ids=list(req.attachment_ids),
                store=store,
                mime_lookup=_mime_lookup,
                text_extraction_max_bytes=cfg_attach.text_extraction_max_bytes,
                pdf_extraction_enabled=cfg_attach.pdf_extraction_enabled,
            )

            if image_ids:
                # AD-720d-1: soft warning when image count exceeds the operator
                # threshold. Log-only; never blocks or truncates. Cap the
                # logged attachment_ids list at the first 10 entries for log
                # hygiene when the operator sends large batches.
                warn_threshold = getattr(cfg_attach, "multi_image_warn_threshold", 0)
                if warn_threshold and len(image_ids) > warn_threshold:
                    capped = list(req.attachment_ids)[:10]
                    logger.warning(
                        "AD-720d-1: /api/chat vision turn includes %d images "
                        "(threshold=%d); this may exceed the LLM's effective "
                        "context budget — proceeding without truncation. "
                        "attachment_ids[:10]=%s",
                        len(image_ids), warn_threshold, capped,
                    )
                tier = cfg_attach.vision_tier
                # AD-730-5: /api/chat vision branch is untargeted (Captain
                # composing with the LLM directly — no specific agent in
                # scope), so agent_type is empty. The helper returns the
                # default tier unchanged. The override map exists for
                # per-agent DMs (routers/agents.py) and for future
                # directed-mention cases.
                from probos.cognitive.vision_dispatch import (
                    resolve_vision_tier_for_agent,
                )
                tier = resolve_vision_tier_for_agent(cfg_attach, "", tier)
                health = runtime.llm_client.get_health_status()
                tier_status = (health.get("tiers", {}).get(tier) or {}).get("status")
                from probos.cognitive.vision_dispatch import (
                    VISION_UNCONFIGURED_MESSAGE,
                    VISION_UNHEALTHY_MESSAGE,
                    is_vision_tier_configured,
                )
                # AD-732: honest-degrade fires if vision is either
                # unconfigured (no endpoint set) or unhealthy (probe-failed).
                # Two distinct messages because the remediations differ.
                configured = is_vision_tier_configured(
                    runtime.config.cognitive, tier
                )
                # BF-271 (2026-05-12): 'recovering' is operational. Tier
                # responded successfully recently but hasn't met the dwell
                # threshold to clear failure counter — refusing to use it
                # would produce honest-degrade for a working endpoint.
                if not configured or tier_status not in ("operational", "recovering"):
                    if not configured:
                        logger.info(
                            "AD-732: /api/chat vision DM requested but vision "
                            "tier unconfigured; returning honest-degrade "
                            "message. attachment_ids=%s",
                            list(req.attachment_ids),
                        )
                        return {
                            "response": VISION_UNCONFIGURED_MESSAGE,
                            "dag": None,
                            "results": None,
                        }
                    logger.warning(
                        "AD-732: /api/chat vision tier=%s configured but "
                        "unhealthy (status=%s); returning honest-degrade "
                        "message. attachment_ids=%s",
                        tier, tier_status, list(req.attachment_ids),
                    )
                    return {
                        "response": VISION_UNHEALTHY_MESSAGE,
                        "dag": None,
                        "results": None,
                    }
                t_start_vision = time.monotonic()
                llm_response = await runtime.llm_client.complete(
                    LLMRequest(
                        prompt="",
                        messages=messages,
                        tier=tier,
                        max_tokens=2048,
                    ),
                )
                t_end_vision = time.monotonic()

                # AD-791g (#792): route the Captain↔Ship's-Computer vision turn
                # into the fixed Computer thread so the Captain's-Log surface is
                # non-empty. Flag-less honest-degrade — gated on store-presence;
                # tier-2 (an append failure logs + drops to the store-absent
                # path, never blocks the reply or the episode store below).
                _computer_store = getattr(runtime, "chat_thread_store", None)
                if _computer_store is not None:
                    from probos.threads import COMPUTER_THREAD_ID
                    try:
                        _computer_store.get_or_create_system_thread(
                            COMPUTER_THREAD_ID, title="Ship's Computer",
                        )
                        _computer_store.append_message(
                            COMPUTER_THREAD_ID,
                            author_id="captain",
                            role="captain",
                            body=text,
                            metadata={
                                "source": "captain_chat_vision",
                                "attachment_ids": list(req.attachment_ids),
                            },
                        )
                        _computer_reply = llm_response.content or ""
                        if _computer_reply:
                            _computer_store.append_message(
                                COMPUTER_THREAD_ID,
                                author_id="ships-computer",
                                role="agent",
                                body=_computer_reply,
                                metadata={
                                    "source": "captain_chat_vision",
                                    "llm_tier": tier,
                                },
                            )
                    except Exception as e:
                        logger.warning(
                            "AD-791g: Computer-thread seed/append failed: %s: "
                            "%s; continuing flag-less — vision episode keeps "
                            'chat_thread_id="", reply unaffected',
                            type(e).__name__, e,
                        )
                        _computer_store = None

                # AD-720d-3: episodic write for vision-routed /api/chat turns.
                # The standard NL path stores an episode after decomposition,
                # but this branch short-circuits via `return` below — so the
                # turn would be invisible to recall/dreaming without this block.
                # Tier-2 log-and-degrade: write failures must not block the reply.
                episodic_memory = getattr(runtime, "episodic_memory", None)
                if episodic_memory is not None:
                    try:
                        from probos.types import AnchorFrame, Episode
                        episode = Episode(
                            timestamp=time.time(),
                            user_input=text,
                            dag_summary={},
                            outcomes=[{
                                "intent": "captain_chat_vision",
                                "success": True,
                                "response": (llm_response.content or "")[:500],
                                "has_image_attachment": True,
                                "image_count": len(image_ids),
                                # AD-720d-1: partial-resolve metric +
                                # per-attachment latency for dreaming/recall.
                                "failed_image_count": sum(1 for r in per_attachment if not r["ok"]),
                                "per_attachment_timing": per_attachment,
                                "attachment_ids": list(req.attachment_ids),
                                "llm_tier": tier,
                                "llm_model": getattr(llm_response, "model", ""),
                            }],
                            agent_ids=["captain"],
                            duration_ms=(t_end_vision - t_start_vision) * 1000,
                            source="captain_chat",
                            anchors=AnchorFrame(
                                channel="captain_chat",
                                trigger_type="vision_attachment",
                                # AD-791a: vision-routed /api/chat is Captain
                                # ↔ LLM with no specific crew member as a
                                # participant, so there is no default 1:1
                                # thread to resolve here. Explicit "" makes
                                # the namespace separation visible and
                                # prevents future contributors from
                                # accidentally aliasing the Ward Room
                                # thread_id (above) into the chat-thread
                                # namespace. AD-791g resolves this to the
                                # fixed Captain↔Ship's-Computer thread when
                                # the chat-thread store is present; stays ""
                                # (byte-identical to pre-AD-791g) when absent.
                                chat_thread_id=(COMPUTER_THREAD_ID if _computer_store is not None else ""),  # AD-791g
                            ),
                        )
                        await episodic_memory.store(episode)
                    except Exception:
                        logger.debug(
                            "AD-720d-3: vision episode store failed; "
                            "continuing — reply unaffected",
                            exc_info=True,
                        )

                return {
                    "response": llm_response.content or "(no response)",
                    "dag": None,
                    "results": None,
                }

            # Non-image only: synthesize an augmented prompt and fall through
            # to the standard NL decomposer path. The augmented prompt gets the
            # same treatment as a normal text turn (decomposition, episodic, etc.).
            text_blocks = [
                item.get("text", "")
                for item in messages[0]["content"]
                if item.get("type") == "text" and item.get("text") != text
            ]
            if text_blocks:
                augmented = text + "\n\n" + "\n\n".join(text_blocks)
                req = req.model_copy(update={"message": augmented})
                text = req.message

    events: list[dict[str, Any]] = []

    async def on_event(
        event_type: str | EventType,
        data: dict[str, Any] | None = None,
    ) -> None:
        wire_event_type = (
            event_type.value if isinstance(event_type, EventType) else event_type
        )
        evt = {
            "type": wire_event_type,
            "data": data or {},
            "timestamp": time.time(),
        }
        events.append(evt)
        # Broadcast to WebSocket clients (fire-and-forget)
        broadcast_ws_event(broadcast, evt)

    try:
        dag_result = await asyncio.wait_for(
            runtime.process_natural_language(
                req.message,
                on_event=on_event,
                auto_selfmod=False,
                conversation_history=[(m.role, m.text) for m in req.history[-10:]],
            ),
            timeout=30.0,
        )
    except asyncio.TimeoutError:
        logger.warning("Chat request timed out after 30s: %s", req.message[:80])
        return {
            "response": "(Request timed out — the mesh took too long to respond. Try a simpler query.)",
            "dag": None,
            "results": None,
        }

    if not dag_result:
        return {"response": "(Processing failed)", "dag": None, "results": None}

    logger.info(
        "dag_result keys: %s", list(dag_result.keys()),
    )
    logger.info(
        "dag_result response: %r", dag_result.get("response"),
    )

    response_text = dag_result.get("response", "") or ""

    dag_obj = dag_result.get("dag")
    dag_dict: dict[str, Any] | None = None
    if dag_obj and hasattr(dag_obj, "source_text"):
        dag_dict = {
            "source_text": getattr(dag_obj, "source_text", ""),
            "reflect": getattr(dag_obj, "reflect", False),
        }

    results_dict: dict[str, Any] | None = dag_result.get("results", None)

    # Use shared response extraction for reflection/correction/results fallback
    if not response_text:
        from probos.utils.response_formatter import extract_response_text
        response_text = extract_response_text(dag_result)

    # Diagnose empty response — check decomposer state for LLM issues
    if not response_text:
        # BF-108: If MockLLMClient is active, tell the user directly
        if getattr(runtime, "llm_is_mock", False):
            response_text = (
                "LLM is offline — running on MockLLMClient "
                "(pattern-matched responses only). "
                "Start the Copilot Proxy or Ollama and restart ProbOS."
            )
        else:
            diag_parts: list[str] = []
            decomposer = getattr(runtime, "decomposer", None)
            if decomposer:
                raw = getattr(decomposer, "last_raw_response", "")
                tier = getattr(decomposer, "last_tier", "")
                model = getattr(decomposer, "last_model", "")
                logger.warning(
                    "Empty response. Decomposer: tier=%s model=%s "
                    "raw_len=%d node_count=%d",
                    tier, model, len(raw),
                    dag_result.get("node_count", -1),
                )
                if not raw and not tier:
                    diag_parts.append(
                        "LLM not connected — check that Ollama is running "
                        "and the model is loaded (run: ollama list)"
                    )
                elif raw and not response_text:
                    diag_parts.append(
                        f"LLM responded but produced no output. "
                        f"Tier: {tier}, Model: {model}"
                    )

            # Live connectivity check
            llm_client = getattr(runtime, "llm_client", None)
            if llm_client and hasattr(llm_client, "check_connectivity"):
                try:
                    connectivity = await llm_client.check_connectivity()
                    unreachable = [t for t, v in connectivity.items() if not v]
                    if unreachable:
                        diag_parts.append(
                            f"Unreachable LLM tiers: {', '.join(unreachable)}"
                        )
                    logger.warning("LLM connectivity: %s", connectivity)
                except Exception:
                    logger.debug("Chat context failed", exc_info=True)

            if diag_parts:
                response_text = " | ".join(diag_parts)
            else:
                response_text = (
                    "(Empty response — check probos serve terminal)"
                )

    # Check for self-mod proposal (capability gap detected, API mode)
    # BF-108: Skip self-mod when MockLLMClient is active — no point offering
    # to build agents when LLM can't run them.
    self_mod = dag_result.get("self_mod")
    self_mod_proposal: dict[str, Any] | None = None
    is_mock = getattr(runtime, "llm_is_mock", False)
    if self_mod and self_mod.get("status") == "proposed" and not is_mock:
        self_mod_proposal = {
            "intent_name": self_mod.get("intent", ""),
            "intent_description": self_mod.get("description", ""),
            "parameters": self_mod.get("parameters", {}),
            "original_message": req.message,
            "status": "proposed",
        }
        from probos.cognitive import nl_gap_triage
        from probos.cognitive.capability_triage import unified_ladder_enabled

        if unified_ladder_enabled(getattr(runtime, "config", None)):
            # AD-1194: the proposal is also a pending build request, filed now so
            # the gap -- and its consensus requirement -- is recorded server-side
            # whether or not anyone clicks Build Agent.
            filed = await nl_gap_triage.file_nl_gap(
                runtime,
                {
                    "name": self_mod.get("intent", ""),
                    "description": self_mod.get("description", ""),
                    "parameters": self_mod.get("parameters", {}),
                    "requires_consensus": self_mod.get("requires_consensus", False),
                },
                execution_context=nl_gap_triage.successful_execution_context(runtime),
            )
            if filed is not None:
                # A-2: the card shows the design its request records -- a sighting
                # that joined an earlier card shows that card's -- and names the
                # request, so the click approves exactly it and designs what it showed.
                design = nl_gap_triage.recorded_design(filed)
                self_mod_proposal["intent_description"] = design["intent_description"]
                self_mod_proposal["parameters"] = design["parameters"]
                self_mod_proposal["capability_request_id"] = filed.id
        if not response_text or response_text.startswith("("):
            response_text = (
                f"I don't have a capability for "
                f"'{self_mod.get('intent', 'this')}' yet, "
                f"but I can build one."
            )

    result_payload: dict[str, Any] = {
        "response": response_text,
        "dag": dag_dict,
        "results": results_dict,
    }
    if self_mod_proposal:
        result_payload["self_mod_proposal"] = self_mod_proposal
    return result_payload


# ------------------------------------------------------------------
# Chat attachments (AD-720) — image paste v1
# ------------------------------------------------------------------


_ATTACHMENT_STORE_CACHE: dict[int, Any] = {}
#: BF-918 M4 (review round 1): cached in place of a store when shutdown closes the store
#: before any was built, so the store a later caller builds is closed before it is returned.
_CLOSED_BEFORE_BUILD: Any = object()


def _get_attachment_store(runtime: Any) -> Any:
    """Lazy per-runtime FilesystemAttachmentStore."""
    key = id(runtime)
    cached = _ATTACHMENT_STORE_CACHE.get(key)
    if cached is not None and cached is not _CLOSED_BEFORE_BUILD:
        return cached
    from probos.attachments.filesystem_store import FilesystemAttachmentStore
    from probos.attachments.store import _resolve_attachments_dir
    cfg = runtime.config.attachments
    root = _resolve_attachments_dir(cfg.attachments_dir)
    store = FilesystemAttachmentStore(root)
    _ATTACHMENT_STORE_CACHE[key] = store
    if cached is _CLOSED_BEFORE_BUILD:
        close_attachment_store(runtime)  # BF-918 M4 (review round 1): built after shutdown's close point
    return store


def close_attachment_store(runtime: Any) -> None:
    """BF-918 M4 (#1626): close the I/O threads of ``runtime``'s cached store.

    Builds no store, and keeps the cached one: a later caller gets the same
    instance (one store per attachment root, BF-918 R16), whose I/O then runs on
    asyncio's default pool. Anything else cached here (a test double) is left alone.
    With nothing cached, it records that the close point has passed (review round 1),
    so a store first built afterwards, by a request accepted before shutdown, is closed too.
    """
    from probos.attachments.filesystem_store import FilesystemAttachmentStore
    key = id(runtime)
    store = _ATTACHMENT_STORE_CACHE.get(key)
    if store is None:
        _ATTACHMENT_STORE_CACHE[key] = _CLOSED_BEFORE_BUILD
    elif isinstance(store, FilesystemAttachmentStore):
        store.close()


async def _validate_and_store_attachment(
    runtime: Any,
    blob: bytes,
    declared_mime: str,
    declared_filename: str | None,
    declared_hash_or_None: str | None,
    *,
    origin: str = "chat_attachment",
) -> tuple[bool, dict[str, Any]]:
    """AD-720a: shared defense-in-depth chain for both POST endpoints.

    Returns ``(True, response_payload)`` on success, or
    ``(False, {"status_code": int, "body": {...}})`` on rejection.

    Both the JSON+base64 path (``upload_chat_attachment``) and the multipart
    path (``upload_chat_attachment_multipart``) call this helper. The chain
    is the single source of truth for the attachment defense-in-depth gate.

    AD-733-1: ``origin`` tags the attachment for the reaper's retention
    policy. ``perception_frame`` is sweep-eligible by TTL; everything
    else defaults to ``chat_attachment`` (operator intent, retain).
    """
    import hashlib

    from probos.attachments.mime import validate_attachment_bytes
    from probos.attachments.store import AttachmentStoreFullError

    cfg = runtime.config.attachments

    # 1. Feature gate.
    if not cfg.enabled:
        return (False, {"status_code": 503, "body": {"error": "attachments_disabled"}})

    # 2. MIME allowlist.
    if declared_mime not in cfg.allowed_mime_types:
        return (
            False,
            {
                "status_code": 415,
                "body": {"error": "mime_not_allowed", "mime": declared_mime},
            },
        )

    # 3. Size cap.
    if len(blob) > cfg.max_attachment_bytes:
        return (
            False,
            {
                "status_code": 413,
                "body": {
                    "error": "too_large",
                    "size": len(blob),
                    "max": cfg.max_attachment_bytes,
                },
            },
        )

    # 4. sha256 — compute once, optionally cross-check the client-supplied hash.
    actual_hash = hashlib.sha256(blob).hexdigest()
    if declared_hash_or_None is not None:
        if actual_hash != declared_hash_or_None.lower():
            return (False, {"status_code": 400, "body": {"error": "hash_mismatch"}})

    # 5. Magic-byte + parse-attempt + extension check.
    ok, sniffed_or_reason = validate_attachment_bytes(blob, declared_mime, declared_filename)
    if not ok:
        logger.warning(
            "AD-720a attachment rejected at validator: declared=%s filename=%s reason=%s size=%d",
            declared_mime, declared_filename, sniffed_or_reason, len(blob),
        )
        return (
            False,
            {
                "status_code": 415,
                "body": {
                    "error": "magic_mismatch",
                    "declared": declared_mime,
                    "sniffed": sniffed_or_reason,
                },
            },
        )

    # 6. Idempotent write — propagate path-traversal / malformed-hash as 400.
    store = _get_attachment_store(runtime)
    try:
        await store.write(actual_hash, blob, declared_mime, origin=origin)
    except ValueError as e:
        logger.error(
            "AD-720a attachment write rejected (security tier): %s: %s",
            type(e).__name__, e,
        )
        return (False, {"status_code": 400, "body": {"error": "invalid_attachment"}})
    except AttachmentStoreFullError as e:
        # AD-733-1: ENOSPC -- honest-degrade with 503 + Retry-After.
        # The frame is dropped, not retried; client should back off.
        logger.warning(
            "AD-733-1: AttachmentStore full on write (%s); returning 503",
            e,
        )
        emit = getattr(runtime, "emit_event", None)
        if callable(emit):
            try:
                from probos.events import EventType as _ET
                emit(
                    _ET.ATTACHMENT_STORE_DISK_FULL,
                    {"origin": origin, "size_bytes": len(blob)},
                )
            except Exception:  # pragma: no cover -- emit is best-effort
                logger.debug(
                    "AD-733-1: ATTACHMENT_STORE_DISK_FULL emit failed",
                    exc_info=True,
                )
        return (
            False,
            {
                "status_code": 503,
                "body": {"error": "attachment_store_full"},
                "headers": {"Retry-After": "30"},
            },
        )

    return (
        True,
        {
            "attachment_id": actual_hash,
            "url": f"/api/chat/attachments/{actual_hash}",
            "mime": declared_mime,
            "size_bytes": len(blob),
            "sha256": actual_hash,
        },
    )


@router.post("/chat/attachments")
async def upload_chat_attachment(
    req: Request,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-720: image-paste upload endpoint. JSON body, base64-encoded blob.

    Defense-in-depth chain delegated to ``_validate_and_store_attachment``
    (AD-720a, Wave 139). Behaviour is bit-for-bit equivalent to the pre-AD-720a
    inline implementation; the existing AD-720 paste tests are the regression
    guard.
    """
    import base64
    import binascii

    from probos.api_models import AttachmentUploadRequest

    payload = await req.json()
    try:
        body = AttachmentUploadRequest.model_validate(payload)
    except Exception as e:
        logger.warning(
            "AD-720 attachment upload rejected (malformed body): %s: %s",
            type(e).__name__, e,
        )
        return JSONResponse(status_code=400, content={"error": "invalid_body"})

    try:
        decoded = base64.b64decode(body.blob_b64, validate=True)
    except (binascii.Error, ValueError):
        return JSONResponse(status_code=400, content={"error": "invalid_base64"})

    ok, result = await _validate_and_store_attachment(
        runtime,
        decoded,
        body.mime,
        declared_filename=None,
        declared_hash_or_None=body.content_hash,
    )
    if not ok:
        return JSONResponse(
            status_code=result["status_code"],
            content=result["body"],
            headers=result.get("headers"),
        )
    return result


@router.post("/chat/attachments/multipart")
async def upload_chat_attachment_multipart(
    file: UploadFile = File(...),
    runtime: Any = Depends(get_runtime),
) -> Any:
    """AD-720a (Wave 139): multipart upload endpoint.

    Reads bytes once via ``await file.read()``. Server computes sha256 — there
    is no client-supplied content_hash on this endpoint. Filename and MIME come
    from the FastAPI ``UploadFile`` (set by the multipart parser). Calls the
    same shared ``_validate_and_store_attachment`` helper as the JSON path.
    """
    declared_mime = file.content_type or "application/octet-stream"
    declared_filename = file.filename
    blob = await file.read()

    ok, result = await _validate_and_store_attachment(
        runtime,
        blob,
        declared_mime,
        declared_filename=declared_filename,
        declared_hash_or_None=None,
    )
    if not ok:
        return JSONResponse(
            status_code=result["status_code"],
            content=result["body"],
            headers=result.get("headers"),
        )
    return result


@router.get("/chat/attachments/{content_hash}")
async def fetch_chat_attachment(
    content_hash: str,
    runtime: Any = Depends(get_runtime),
) -> FileResponse:
    """AD-720: serve a previously-stored attachment by sha256.

    The store's content-addressed filenames make this safe — the hash
    pattern is constrained to [0-9a-f]{64}, no path traversal possible.
    Path resolution still goes through the same _resolve_attachments_dir
    guard that the POST uses.
    """
    if not (len(content_hash) == 64 and all(c in "0123456789abcdef" for c in content_hash)):
        raise HTTPException(status_code=400, detail="invalid_content_hash")
    cfg = getattr(runtime.config, "attachments", None)
    if cfg is None or not getattr(cfg, "enabled", True):
        raise HTTPException(status_code=404, detail="attachments_disabled")
    store = _get_attachment_store(runtime)
    if not await store.exists(content_hash):
        raise HTTPException(status_code=404, detail="attachment_not_found")
    path = await store.get_path(content_hash)
    # AD-720a: MIME inferred via the ext_to_mime helper (single source of truth
    # backed by ``_MIME_TO_EXT``). The upload validator ensured the extension
    # matches the magic bytes.
    from probos.attachments.filesystem_store import ext_to_mime
    mime = ext_to_mime(path.suffix)
    return FileResponse(path, media_type=mime)


# ------------------------------------------------------------------
# Self-mod approval endpoint (async pipeline)
# ------------------------------------------------------------------


@router.post("/chat/tool-grant")
async def chat_tool_grant(
    req: ChatToolGrantRequest,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-720b: Captain issues a scoped tool capability grant from inside a DM.

    Persistence flows through the existing ``ToolPermissionStore.issue_grant``
    (AD-423a/b/c) so a grant issued here is indistinguishable on disk from
    one issued via ``/tool-access grant`` in the shell. ``issued_by`` is
    always ``"captain"`` (matches the slash-command pattern; the HXI runs
    in the Captain's process context).
    """
    from probos.tools.protocol import ToolPermission

    if runtime.registry.get(req.agent_id) is None:
        raise HTTPException(status_code=404, detail=f"Agent {req.agent_id} not found")

    try:
        perm = ToolPermission(req.permission)
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail={
                "reason": "invalid_permission",
                "valid": [p.value for p in ToolPermission],
            },
        )

    tool_registry = getattr(runtime, "tool_registry", None)
    if tool_registry is not None and tool_registry.get(req.tool_id) is None:
        raise HTTPException(
            status_code=404,
            detail={"reason": "tool_not_found", "tool_id": req.tool_id},
        )

    store = getattr(runtime, "tool_permission_store", None)
    if store is None:
        raise HTTPException(
            status_code=503,
            detail="tool_permission_store_unavailable",
        )

    expires_at: float | None = None
    if req.duration_hours is not None and req.duration_hours > 0:
        import time as _time
        expires_at = _time.time() + req.duration_hours * 3600.0

    grant = await store.issue_grant(
        agent_id=req.agent_id,
        tool_id=req.tool_id,
        permission=perm,
        reason=req.reason,
        issued_by="captain",
        expires_at=expires_at,
    )

    try:
        runtime.emit_event(
            "tool_grant_issued",
            {
                "grant_id": grant.id,
                "agent_id": grant.agent_id,
                "tool_id": grant.tool_id,
                "permission": grant.permission.value,
                "expires_at": grant.expires_at,
                "issued_by": grant.issued_by,
                "source": "chat",
            },
        )
    except Exception:
        logger.warning(
            "AD-720b: emit_event('tool_grant_issued') failed for grant %s; "
            "grant persisted but audit lost",
            grant.id, exc_info=True,
        )

    return {
        "grant_id": grant.id,
        "agent_id": grant.agent_id,
        "tool_id": grant.tool_id,
        "permission": grant.permission.value,
        "expires_at": grant.expires_at,
        "issued_at": grant.issued_at,
    }


@router.post("/selfmod/approve")
async def approve_selfmod(
    req: SelfModRequest,
    runtime: Any = Depends(get_runtime),
    track_task: Callable = Depends(get_task_tracker),
) -> dict[str, Any]:
    """Start async self-mod pipeline. Progress via WebSocket events."""
    if not getattr(runtime, 'self_mod_pipeline', None):
        return {"response": "Self-modification is not enabled.", "status": "error"}

    track_task(_run_selfmod(req, runtime), name="selfmod")

    return {
        "response": "Starting agent design...",
        "status": "started",
    }


@router.post("/selfmod/enrich")
async def enrich_selfmod(
    req: EnrichRequest,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """Enrich a rough agent description into a detailed implementation spec."""
    if not getattr(runtime, 'llm_client', None):
        return {"enriched": req.user_guidance, "status": "no_llm"}

    from probos.types import LLMRequest

    enrich_prompt = (
        f"A user wants to create a new ProbOS agent. They provided this guidance:\n\n"
        f"Intent name: {req.intent_name}\n"
        f"Basic description: {req.intent_description}\n"
        f"Parameters: {req.parameters}\n"
        f"User's guidance: {req.user_guidance}\n\n"
        f"Expand this into a detailed, specific implementation plan for the agent. Include:\n"
        f"1. Exactly which URLs/APIs to use (prefer free, no-auth sources like DuckDuckGo)\n"
        f"2. How to parse the response data\n"
        f"3. What output format to return\n"
        f"4. Error handling approach\n"
        f"5. Any important constraints or limitations\n\n"
        f"Write this as a clear, concise specification (3-5 bullet points). "
        f"This will be given to an AI code generator to build the agent."
    )

    try:
        response = await runtime.llm_client.complete(LLMRequest(
            prompt=enrich_prompt,
            system_prompt=(
                "You are a technical architect helping design an AI agent. "
                "Produce a clear, actionable implementation spec from the user's rough description. "
                "Be specific about data sources, parsing strategies, and output format. "
                "Keep it concise — 3-5 bullet points. No code, just the spec."
            ),
            tier="fast",
            max_tokens=400,
        ))
        enriched = response.content.strip() if response and response.content else req.user_guidance
    except Exception:
        logger.debug("Chat fallback", exc_info=True)
        enriched = req.user_guidance

    return {
        "enriched": enriched,
        "intent_name": req.intent_name,
        "intent_description": req.intent_description,
        "parameters": req.parameters,
        "status": "ok",
    }


async def _run_selfmod(
    req: SelfModRequest,
    rt: Any,
) -> None:
    """Background self-mod pipeline with WebSocket progress events."""
    original_import_approval_fn = None
    try:
        rt.emit_event(EventType.SELF_MOD_STARTED, {
            "intent": req.intent_name,
            "description": req.intent_description,
            "message": f"Designing agent for '{req.intent_name}'...",
        })

        # Auto-approve imports in API mode — user already clicked Build Agent
        async def _auto_approve_imports(names: list[str]) -> bool:
            rt.emit_event(EventType.SELF_MOD_IMPORT_APPROVED, {
                "intent": req.intent_name,
                "imports": names,
                "message": f"Added to allowed imports: {', '.join(names)}",
            })
            return True

        if rt.self_mod_pipeline:
            original_import_approval_fn = rt.self_mod_pipeline._import_approval_fn
            rt.self_mod_pipeline._import_approval_fn = _auto_approve_imports

        # Build execution context from prior execution
        exec_context = ""
        if rt._last_execution and (rt.self_mod_manager.was_last_execution_successful() if rt.self_mod_manager else False):
            exec_context = rt.self_mod_manager.format_execution_context() if rt.self_mod_manager else ""

        async def _on_progress(step: str, current: int, total: int) -> None:
            step_labels = {
                "designing": "\u2b21 Designing agent code...",
                "validating": "\u25ce Validating & security scan...",
                "testing": "\u25b3 Sandbox testing...",
                "deploying": "\u25c8 Deploying to mesh...",
            }
            rt.emit_event(EventType.SELF_MOD_PROGRESS, {
                "intent": req.intent_name,
                "step": step,
                "step_label": step_labels.get(step, step),
                "current": current,
                "total": total,
                "message": step_labels.get(step, f"Step {current}/{total}: {step}"),
            })

        # AD-1194: under the unified ladder, clicking Build Agent is the Captain's
        # decision on the build request the proposal filed. A-2: the click names that
        # request by id and carries the design it showed, and the agent is designed
        # from the row the approval committed -- its consensus requirement included,
        # which the client never sends (BF-744) -- not from the click's body.
        from probos.cognitive import nl_gap_triage
        from probos.cognitive.capability_triage import unified_ladder_enabled

        ladder_request = None
        design: dict[str, Any] = {
            "intent_name": req.intent_name,
            "intent_description": req.intent_description,
            "parameters": req.parameters,
            "execution_context": exec_context,
        }
        if unified_ladder_enabled(getattr(rt, "config", None)):
            approval = await nl_gap_triage.approve_nl_gap(
                rt, req.capability_request_id, intent_name=req.intent_name,
                description=req.intent_description, parameters=req.parameters,
                reason="Captain approved the build from HXI chat",
            )
            if approval.request is None:
                logger.warning(
                    "AD-1194: the Build Agent click for %r approved nothing, so nothing "
                    "was designed: %s", req.intent_name, approval.refusal,
                )
                rt.emit_event(EventType.SELF_MOD_FAILURE, {
                    "intent": req.intent_name,
                    "message": f"Agent design not started: {approval.refusal}.",
                    "error": "capability request not recorded",
                })
                return
            ladder_request = approval.request
            design = nl_gap_triage.recorded_design(ladder_request)

        # BF-877: clicking Build Agent in the HXI is the Captain's approval of this design.
        record = await rt.self_mod_pipeline.handle_unhandled_intent(
            **design, on_progress=_on_progress, pre_approved=True,
        )

        if record and record.status == "active":
            if ladder_request is not None:
                await nl_gap_triage.fulfil_nl_gap(rt, ladder_request)
            # Post-creation work
            knowledge_stored = False
            if rt._knowledge_store:
                try:
                    await rt._knowledge_store.store_agent(record, record.source_code)
                    knowledge_stored = True
                except Exception:
                    logger.warning(
                        "Failed to store agent '%s' in knowledge store",
                        record.agent_type, exc_info=True,
                    )
            # AD-686b: route through Oracle write-path
            oracle = getattr(rt, "oracle", None) or getattr(rt, "_oracle_service", None)
            semantic_indexed = False
            if oracle is not None:
                semantic_indexed = await oracle.write_semantic(
                    "agent",
                    agent_type=record.agent_type,
                    intent_name=record.intent_name,
                    description=record.intent_name,
                    strategy=record.strategy,
                    source_snippet=record.source_code[:200] if record.source_code else "",
                )

            # Generate capability report from designed agent source
            capability_report = ""
            try:
                import ast as _ast
                tree = _ast.parse(record.source_code)
                instructions_value = ""
                for node in _ast.walk(tree):
                    if isinstance(node, _ast.Assign):
                        for target in node.targets:
                            if isinstance(target, _ast.Name) and target.id == "instructions":
                                if isinstance(node.value, (_ast.Constant, _ast.Str)):
                                    instructions_value = getattr(node.value, 'value', '') or getattr(node.value, 's', '')
                                elif isinstance(node.value, _ast.JoinedStr):
                                    instructions_value = "(f-string instructions)"

                if instructions_value and hasattr(rt, 'llm_client'):
                    from probos.types import LLMRequest
                    report_prompt = (
                        f"A new ProbOS agent was just created. Summarize what it does in 2-3 sentences "
                        f"for a non-technical audience. Be specific about its capabilities.\n\n"
                        f"Agent name: {record.class_name}\n"
                        f"Intent: {record.intent_name}\n"
                        f"Description: {req.intent_description}\n"
                        f"Agent instructions: {instructions_value[:500]}\n"
                    )
                    report_response = await rt.llm_client.complete(LLMRequest(
                        prompt=report_prompt,
                        system_prompt="You are a technical writer. Write a brief, impressive summary of a new AI agent's capabilities. Use bullet points. Keep it under 100 words.",
                        tier="fast",
                        max_tokens=256,
                    ))
                    if report_response and report_response.content:
                        capability_report = report_response.content.strip()
            except Exception:
                logger.debug("Capability report generation failed", exc_info=True)

            deploy_msg = f"\u2b22 {record.class_name} deployed!"
            if capability_report:
                deploy_msg += f"\n\n{capability_report}\n\nHandling your request..."
            else:
                deploy_msg += " Handling your request..."

            # Build warnings for partial failures
            warnings = []
            if not knowledge_stored:
                warnings.append("knowledge store indexing failed")
            if not semantic_indexed:
                warnings.append("semantic layer indexing failed")

            success_msg = deploy_msg
            if warnings:
                success_msg += f" (warnings: {', '.join(warnings)})"

            rt.emit_event(EventType.SELF_MOD_SUCCESS, {
                "intent": req.intent_name,
                "agent_type": record.agent_type,
                "agent_id": record.agent_id if hasattr(record, 'agent_id') else record.agent_type,
                "message": success_msg,
                "warnings": warnings,
            })

            # Auto-retry the original request
            if req.original_message:
                rt.emit_event(EventType.SELF_MOD_PROGRESS, {
                    "intent": req.intent_name,
                    "step": "executing",
                    "step_label": "\u26ac Executing your request...",
                    "current": 5,
                    "total": 5,
                    "message": "\u26ac Executing your request...",
                })
                try:
                    # Use the intent description for retry, not the original meta-request.
                    # "I want you to design an agent that can X" should retry as just "X"
                    retry_message = req.intent_description or req.original_message
                    result = await rt.process_natural_language(retry_message)
                    response = (
                        result.get("response", "")
                        or result.get("reflection", "")
                        or "Done."
                    )
                    rt.emit_event(EventType.SELF_MOD_RETRY_COMPLETE, {
                        "intent": req.intent_name,
                        "response": response,
                        "message": response,
                    })
                except Exception as retry_err:
                    logger.warning("Self-mod retry failed: %s", retry_err)
                    rt.emit_event(EventType.SELF_MOD_RETRY_COMPLETE, {
                        "intent": req.intent_name,
                        "message": f"Agent deployed but retry failed: {retry_err}",
                    })

            # QA after user gets their result — don't compete for rate limiter
            if rt._system_qa is not None:
                asyncio.create_task(rt._run_qa_for_designed_agent(record))
        else:
            error_detail = getattr(record, 'error', '') if record else "design returned no result"
            status = getattr(record, 'status', 'unknown') if record else "failed"
            logger.warning("Self-mod failed for %s: status=%s error=%s", req.intent_name, status, error_detail)
            rt.emit_event(EventType.SELF_MOD_FAILURE, {
                "intent": req.intent_name,
                "message": f"Agent design failed: {error_detail or status}",
                "error": error_detail or status,
            })
    except Exception as e:
        logger.warning("Self-mod pipeline failed: %s", e, exc_info=True)
        rt.emit_event(EventType.SELF_MOD_FAILURE, {
            "intent": req.intent_name,
            "message": f"Agent design failed: {e}",
        })
    finally:
        # Restore callbacks for interactive shell use
        if rt.self_mod_pipeline:
            if original_import_approval_fn is not None:
                rt.self_mod_pipeline._import_approval_fn = original_import_approval_fn
