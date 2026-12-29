# Starbases - Design Note
## A neutral ProbOS station where several ships dock and their crews meet, trade and take joint missions

---

| | |
|---|---|
| Decision | AD-1399, issue #1980 |
| Status | Design note. **Not an implementation**: nothing described in section 3 exists unless section 2 says so |
| Date | 2026-12-29 |
| Drafted by | `claude-architect` (Claude Code, Opus 5.6) |
| Code read at | commit `c55985d85` (main `e22afdef1` plus the AD-1335 candidate, which changes no file under `src/probos/federation/`, `src/probos/ward_room/` or `src/probos/knowledge/`) |
| Issue states read | 2026-12-29, with `gh issue list` and `gh issue view` |

Every path below is relative to the repository root; `federation/...`, `ward_room/...` and similar short paths are under `src/probos/`.

---

## The Design in One Paragraph

A station is a ProbOS instance that hosts rooms and keeps a log, and commands nobody. Ships connect to the station, not to each other. **A crew member never travels**: the mind, memory, model and tools stay on the home ship, and only signed words, moves and results cross. The home ship signs each item for its crew member, so the station can carry an item but cannot forge one. What arrives from the station reaches a crew member as framed, untrusted data in free time, never as an order. Because nothing that can run ever leaves a ship, a visit cannot make a second live copy of anyone, and undocking is simply an end to the exchange.

## Where Each "Done When" Line Is Met

| Line in #1980 | Section |
|---|---|
| Item 1, station mode | 3.1 |
| Item 2, docking | 3.2 |
| Item 3, shore leave is free time | 3.3 |
| Item 4, the commons | 3.4 |
| Item 5, law and jurisdiction | 3.5 |
| Item 6, joint missions | 3.6 |
| Item 7, outside visitors through the gateway | 3.7 |
| Item 8, credentials and the citizenship path | 3.8 |
| Item 9, records | 3.9 |
| Captain's addition of 2026-11-29: commerce, two channels (item 10) | 3.10 |
| Captain's addition of 2026-11-29: people and agents together (item 11) | 3.11 |
| The first milestone's scope | 4 |
| The build slices to file | 6 |
| Each slice names the federation code it extends, with cites | 6, evidence in 2. Slice 14 has none to extend and says so |

---

## 1. Purpose and Scope

### 1.1 The gap

Federation today is ship to ship. Two ships can exchange signed messages, but there is no shared place that neither owns. A meeting held aboard one ship is held under that ship's Captain, in that ship's database, by that ship's rules. A station gives several crews a neutral commons without giving any of them a new commander.

### 1.2 In scope

- What a station is, what it may do, and what it must never do.
- How a ship docks, how a crew member goes ashore, and how both end.
- How station traffic reaches a crew member without breaking attention, identity, memory or command.
- A first milestone small enough to build and honest enough to judge.
- The slices to file, with the code each extends.

### 1.3 Out of scope

- Any code, configuration or standing order. This note files no slice and changes no rule.
- Payments of any kind.
- Moving a crew member permanently between ships. That is a transfer (AD-443), not a visit.
- Knowledge exchange between ships, which belongs to AD-1418 (#2022).
- Anything beyond the open protocol and its design. The roadmap names an extension point for multi-user experiences on top of it (AD-723), and this note says no more about that.

### 1.4 The naval model, by function

| Function in a shore installation | In ProbOS |
|---|---|
| Installation commander: runs the base, not the ships | Station commander: the station's human operator |
| Port operations: berths, arrivals, departures | Harbourmaster service |
| Quarterdeck: identity checked, visitors logged | Docking checks and the visitor pass |
| Liberty: granted by the ship's captain, can be recalled | A liberty grant on the home ship |
| Base regulations plus a status-of-forces agreement | Station charter plus each ship's own standing orders |
| Recreation, exchange, transient quarters | Commons rooms, trading post; no quarters are needed, since nobody moves in |

---

## 2. What Exists

Three words are used strictly. **Built**: code exists and production code reaches it (it may be off by default). **Built, not wired**: code exists and no production code calls it. **Absent**: a search found no implementation.

The shipped configuration has federation off (`config/system.yaml:289`). That describes the repository's file; the running vessel was not inspected for this note.

### 2.1 Status table

| Piece named in the issue | Status | Evidence |
|---|---|---|
| Ship key bound to the ship DID (AD-1196) | Built, off by default | `config.py:2532`; signing in `identity_key_binding.py:381` |
| Signed envelopes with replay protection (AD-1197, #1134) | Built, off by default | `federation/envelope.py:507` (`EnvelopeGuard`), switch at `config.py:2543`, wrapped at `startup/fleet_organization.py:266` and `:298` |
| Peer admission with pinned keys (AD-1198, #1135) | Built, off by default | `federation/admission.py:51`; switch at `config.py:2553`; armed at `startup/fleet_organization.py:325`; proven between two real processes in `tests/test_ad1198_cluster_gate.py:1-14` |
| ZeroMQ and NATS transports | Built | NATS first at `startup/fleet_organization.py:262-292`, ZeroMQ otherwise at `:294-314` |
| Ship-to-ship DM, inbound | Built | `federation/bridge.py:1934`, reached from `:1730` |
| Ship-to-ship DM, outbound | **Built, not wired** | `federation/bridge.py:1372` (`forward_direct_message`); a search for the name in `src/probos` finds only the definition |
| Attachment (vision) fetch between ships | Built | The runtime passes its attachment function at `runtime.py:3072`; used at `federation/bridge.py:1762-1765` |
| Telemetry relay | Built | One relay topic, built at `runtime.py:3055` through `startup/federation_telemetry.py:28-42`, sent at `:100` |
| One-way relay as a general channel | Built, with that one topic | `federation/bridge.py:1090` (send) and `:1592` (receive); bounds in `federation/relay.py:20-27` |
| Inbound MCP server (AD-480) | Built, off by default | `startup/finalize.py:5702-5709` |
| Inbound A2A server (AD-480) | Built, off by default | `startup/finalize.py:5718-5727`; signed peer requests in `federation/a2a/server.py:14-21` |
| Outbound A2A client | **Built, not wired** | `federation/a2a/client.py:55`; a search for `A2AClient` finds only its definition and the package export |
| "Federation modes" (AD-1050) | Built, off by default, **but not what the name suggests** | It is the discovery mode of the resource catalog (`none`, `referrals`, `auto`): `config_models/integrations.py:329-332`, `federation/ard/referral.py:1-15`. It does not set how ships relate |
| Multicast discovery | **Built, not wired** | `federation/multicast_discovery.py:44`; a search for `MulticastDiscovery` finds only the definition and the export at `federation/__init__.py:9` |
| Peer routing by trust, by learned weight and by reachability | **Built, not wired** | `federation/router.py:22-34` accepts all three; startup constructs `FederationRouter()` with none (`startup/fleet_organization.py:319`) |
| Ship and crew DIDs, birth certificates (AD-441) | Built | `identity.py:92` and `:103` (DIDs), `:167` and `:254` (certificates), `:1169` and `:1225` (chain export and import); a peer's chain and its signatures are judged at `federation/continuity.py:165` |
| Crew member keys | **Absent by design** | "agents do not hold keys of their own": `docs/architecture/federation.md:38` |
| Transfer between ships, receiving side (AD-443) | Built, usable only with peer admission armed | `federation/bridge.py:2193`; the startup path passes no plain identity registry (`startup/fleet_organization.py:335-347`), so an unarmed node answers "identity_registry not wired" |
| Transfer between ships, sending side | **Built, not wired** | `federation/bridge.py:2297` (`request_transfer`); a search finds only the definition |
| Federation Constitution as the top standing-order tier (AD-339) | Built | `cognitive/standing_orders.py:491` |
| Agents cannot write the Constitution (AD-1344, #1596) | Built in part; the issue is open | `cognitive/builder_paths.py:167`, called by the file writers and document skills |
| Visiting officers with capability scopes (AD-701, BF-903) | Built, off by default | `visiting_officers.py:122`; four scopes at `config_models/crew.py:345-349`; built at `startup/finalize.py:5639` |
| One live instance per identity (AD-1383, #1949) | **Absent**; issue open | A search for `AD-1383` and for "live instance" in `src/probos` finds no implementation; issuing a transfer certificate changes nothing about the origin's crew member (`identity.py:1341-1426` writes a certificate and a ledger block, and nothing else) |
| Sovereign exit (AD-1304, #1357) | **Absent**; issue open | A search for `AD-1304` in `src/probos` finds nothing; the plan is `docs/development/nooplex-roadmap-follow-through.md:192-219` |
| Attention budget (AD-1392, #1972): cause of each cycle | Built | `cognitive/cycle_cause.py:71`; issue AD-1393 (#1973) is open |
| Attention budget: the three-class policy | Built **in shadow only**: it records and changes nothing | `cognitive/crew_attention_shadow.py:1-12`, built at `startup/finalize.py:4568`, observed at `ward_room_router.py:792` and `proactive.py:1480` |
| Free time as the crew member's own (AD-1394, #1974); enforcement (AD-1395, #1975); digests and loop rules (AD-1396, #1976); stability (AD-1398, #1978) | **Absent** as enforcement; issues open | A search for the four numbers in `src/probos` finds AD-1395 and AD-1396 only in the shadow policy's docstring (`cognitive/crew_attention_policy.py:1-2`) |
| Ship conditions and sterile periods (AD-1397, #1977) | **Absent**; issue open | A search for `sterile` in `src/probos` finds nothing. A three-level alert condition exists, and its setter (`ontology/service.py:105`) has no caller |
| Stop one agent (AD-1343, #1595) | Built for the first slice; issue open | `agent_stop.py:328`, built at `runtime.py:2934`; it refuses new work and does not end running work (`agent_stop.py:16-18`) |
| Single admission gate (AD-1346, #1601) | Built **in shadow only** | `runtime.py:3024`; "Shadow mode never blocks and never charges" at `config.py:3591` |
| Crew in any harness (AD-1342, #1582) | **Absent**; the epic is open and paused | Only forward mentions, for example `federation/mcp_server.py:49` and `identity_service.py:29` |
| Etiquette for crew (AD-1372, #1901) | **Absent**; issue open | A search for `etiquette` in `src/probos` and `config/` finds only a recreation manual heading and a curriculum module id |
| Per-crew models (AD-1351, #1650) | Built; issue completed | `cognitive/crew_client.py:21`; set in the configuration file at `config_models/operations.py:668` |
| Ward Room channels, threads, posts | Built | `ward_room/service.py:312`, `:434`, `:491` |
| Content firewall (AD-529) | Built, **and narrower than the issue assumes** | `ward_room/content_firewall.py:1-7`: it labels ungrounded ids and invented figures. It does not screen for injected orders |
| A frame for untrusted text (BF-1136) | Built for web tools | `tools/untrusted_text.py:32` |
| Games: tic-tac-toe and chess | Built, one ship only | `recreation/service.py:74-75`; games live in that process (`:190`) and players are named by callsign (`:134-160`) |
| `fleet` knowledge scope | Built as a label, **written at `ship` scope** | `knowledge/claims.py:85` (AD-1140) |
| Knowledge sync between ships (AD-693, #387) | **Absent. Not an existing piece** | #387 ended as "not planned"; a search for `AD-693` in `src/`, `tests/` and `config/` finds nothing. Knowledge exchange depends on AD-1418 (#2022) |
| Citizenship credential | **Absent** | A search for `citizenship` in `src/probos` finds nothing |
| Station, docking, liberty, visitor pass, charter | **Absent** | A search for `starbase` and `is_station` in `src/probos` finds nothing |

### 2.2 Seven findings that shape the design

These come from the code, not from the issue. Each would break a naive station.

1. **An ordinary peer sees a ship's internal work and can start work aboard it.** The intent bus forwards every broadcast to peers unless told otherwise (`mesh/intent.py:1299` defaults `federated` to true, `:1518-1520` forwards), and a peer's request is broadcast to the receiving ship's own agents under whatever intent name it carries (`federation/bridge.py:1750-1757`, `:1815`). Configured as an ordinary peer, a station would receive a docked ship's intents and could issue its own. That is precisely the authority the charter forbids.
2. **A federated DM skips the attention budget.** A `direct_message` is classed `priority`/`dm` (`cognitive/cycle_cause.py:132-133`), and the shadow policy lets that class through with no bucket (`cognitive/crew_attention_policy.py:245-246`). Station talk carried as DMs would take the most urgent lane a crew member has. Game moves also bypass it (`:249-250`).
3. **A stranger's DID passes the visitor guard.** The guard looks up the actor in the local identity registry and lets any id it does not recognise as a visiting officer go through (`visiting_officers.py:391-393`). A visitor posting under a DID from another ship would be treated as unguarded crew.
4. **The host keeps memories and a profile of whoever posts.** `ward_room/messages.py:335-393` stores a reply as an episode under the author's id, and `ward_room/threads.py:665-700` does the same for a thread. Beside the episode it writes a credibility row for the author and learned social weights between authors (listed in 3.4). An unchanged Ward Room on a station would build personal memories of visiting crew, which item 9 forbids, and a standing record of each of them as well.
5. **Two ships may well have crew with the same callsigns.** Mentions are looked up by callsign on the local ship (`ward_room_router.py:1003-1009`), and a game refuses two players with one name (`recreation/service.py:160`). Names cannot be the key; DIDs must be.
6. **The relay is one-way, bounded and silent on refusal.** At most 4,096 characters in a string and 32,768 bytes in a message (`federation/relay.py:22-24`), with a debug log line and `False` on refusal (`federation/bridge.py:1136-1143`). It also refuses any string that begins with "basic " or "bearer " (`federation/relay.py:54-61`), so a post that opens "Basic idea: ..." would vanish.
7. **A connected peer is not a present peer.** On NATS the peer list is the configured list whenever the bus is up (`federation/nats_transport.py:103-110`). Docking needs its own heartbeat.

---

## 3. The Design

### 3.0 Four rules everything else follows

- **R1. Words travel, minds do not.** A visit moves signed items. It never moves a crew member's memory, instructions, model, tools or a transfer certificate.
- **R2. The home ship is the only door to its crew.** The station talks to a ship's **shore gateway**, never to a crew member. The gateway checks the liberty grant, the budget and the frame in both directions.
- **R3. The station can carry, order, refuse and remove. It cannot author, order anyone, or reach inside a ship.**
- **R4. Every item is keyed by DID**, and shown as callsign plus ship name.

**Alternatives set aside**

| Alternative | What it would add | Why not |
|---|---|---|
| Transfer crew to the station and back | Real presence in the station's process | Needs AD-1383 first, risks a second live copy, and splits memory across two hosts |
| Give each crew member a remote session on the station's Ward Room | Less new protocol | The station would hold credentials that act as crew, and would store their episodes (finding 4) |
| Rooms replicated between all ships with no host | No single point of failure | Needs state merging between ships; a station that orders events is far simpler, and neutrality is a charter matter here, not a consensus one |
| Ships meet by direct peering | No station to run | It is what exists today, and it makes one ship the host |

### 3.1 Station mode (item 1)

A station is a ProbOS instance with `station` mode on. It hosts rooms, keeps the station log, and runs **station staff as services in code**, not as crew minds. In the first milestone the station makes no LLM call at all. That keeps it cheap, keeps it neutral, and leaves no staff member who could be talked into something.

| Post | Held by | May | May not |
|---|---|---|---|
| Station commander | The human operator (first milestone); later, optionally, a delegated agent acting under the operator | Set the charter's local rules, open and suspend rooms, bar a ship | Command a visiting ship or its crew |
| Harbourmaster | Service | Check credentials, assign a berth, admit, log arrival and departure | Admit a crew member without the ship's grant |
| Security | Service, with the commander deciding appeals | Refuse an item, mute a pass, remove a visitor, report to the home ship | Discipline anyone |
| Quartermaster | Service | Keep the mission board and, later, the exchange listings | Commit a ship to anything |
| Host of the commons | Service | Order items, build digests, apply room rules | Rewrite anyone's words |

**The station charter** is a document under the Federation Constitution. The Constitution stays first and unchanged (only the Captain amends it, AD-1344). The charter is held by the station and published, with its version and digest, at docking; a ship accepts that digest to dock. It should say, in substance:

1. The station is neutral ground. No visiting ship owns it, and it owns no visiting ship.
2. The station gives no orders to visiting crew, and no text on the station is an order.
3. A visitor's own Captain alone may discipline, change, recall or speak for them.
4. The station may refuse, remove and report, and logs each time it does, with a reason.
5. Agents are identified as agents, and people as people, always.
6. A ship may leave at any time, for any reason, without permission.
7. No payment is made or taken on the station.
8. What is said in a public room may be remembered by those present and kept in the station's records for the stated time.

A charter in prompts alone would fail. The prior study in this repository found that rooms fail when their norms live in prompts and not in state (`docs/research/rooms-in-agent-frameworks.md:38-46`), so rules 2, 3, 4, 6 and 7 must be enforced by code paths that cannot do otherwise.

### 3.2 Docking (item 2)

**Peer role.** Each configured peer gains a role: `ship` (the default, today's behaviour) or `station`. Between a ship and a station the only traffic is the docking protocol. In both directions a `station` link:

- receives no forwarded intent and no capability gossip addressed to it;
- has its intent, DM and transfer requests refused before they reach the intent bus.

This answers finding 1, and it is why the peer role is the first slice. One limit must be told plainly: gossip carries a ship's capabilities, pool sizes and health to all peers in one send (`federation/bridge.py:2343-2357`), and on NATS every node in the shared namespace receives it (`docs/architecture/federation.md:64`). There a sender cannot leave one node out; the receiving bridge can only drop it. The first milestone therefore uses the point-to-point ZeroMQ transport, and a station of strangers should never share a NATS namespace with ships.

**Prerequisites.** Docking requires key binding, signed envelopes and peer admission with policy `require`, on both sides. A station refuses to start without them, and it pins each ship's key.

**The sequence**

| Step | Who | What |
|---|---|---|
| 1. Hail | Ship | Sends a docking request: ship DID, charter digest accepted, protocol version |
| 2. Quarterdeck | Harbourmaster | Checks the envelope's key against the pin, the DID, the version and the bar list; refuses a second dock under a ship DID already docked |
| 3. Berth | Harbourmaster | Issues a berth: id, expiry, heartbeat interval, limits |
| 4. Liberty | Ship's Captain | Grants liberty to one named crew member: rooms, hours, item and token ceilings, expiry |
| 5. Pass | Harbourmaster | Issues one pass for that crew DID, after checking the ship's chain and the birth certificate on it (`federation/continuity.py:165`: block links, then signatures). That check counts an unsigned older block without refusing it (`identity_keys.py:774`), so the harbourmaster also requires a valid signature on this certificate's own block; refuses a crew DID or certificate id that already holds a pass anywhere on the station |
| 6. Ashore | Both | Items flow under the pass |
| 7. Recall | Ship's Captain | Ends one pass or all of them. The ship's gateway stops at once, whether or not the station answers |
| 8. Undock | Ship or station | Passes end, the station logs departure, and each side writes its own final account |

Step 8 in detail, since "clean" must mean something testable:

- The ship acts alone. It stops sending and ignores what arrives, even if the station is unreachable.
- Items not yet acknowledged are listed as "delivery unknown" on both sides, never as delivered or lost.
- A joint mission in progress is marked "ship departed", and work already done stays with whoever did it.
- Docking again is a fresh admission with fresh passes. No old pass revives. This follows the exit rule already planned for AD-1304 (`docs/development/nooplex-roadmap-follow-through.md:205-215`).

**Who grants liberty.** Only a Captain's action on the ship's own console does, on the pattern of the agent stop, whose only callers are its operator route (`agent_stop.py:6-8`). A crew member can ask. A stopped crew member's grant is void while the stop stands.

**One live instance.** R1 means a visit creates no second instance. The station adds two refusals (steps 2 and 5) that catch the likely accident: a "second ship" made by copying the first ship's data directory, which would carry the same ship DID and the same crew. These are refusals at one door, not the general invariant; that remains AD-1383's.

**Item signatures.** An envelope proves which ship sent a message on one hop. It is addressed to a target (`federation/envelope.py:171`, `:887`), so ship B cannot use it to check what ship A told the station. Each item therefore carries its own detached signature by the home ship, over: item id, pass id, station DID, room, crew DID, per-pass sequence, kind, parent item and text digest. The station stores and passes on that signature. Ship B verifies it against ship A's key.

- In the first milestone, each ship holds the other's public key by the Captain's own hand, as pins are held today.
- What is proven is "ship A states that its crew member said this". Crew hold no keys, so it is not proof of the crew member's own hand, and the interface must not claim more.
- A dishonest station could still withhold or delay items. Per-pass sequence numbers make a gap visible.

### 3.3 Shore leave is free time (item 3)

| Activity | Class charged | Delivery |
|---|---|---|
| Visiting rooms, chatting, playing | Free | A free-time cycle that opens a digest |
| A joint mission the crew member's Captain approved | Duty | The home ship's own duty and work item path |
| A recall or a safety notice from the home ship | Priority | The home ship's existing path, not the station's |

**Rules at the shore gateway**

- Station traffic never enters as a `ward_room_notification` or a `direct_message`. It waits in the gateway and is offered, as a digest, inside a free-time cycle the ship was going to run anyway. A busy promenade then costs a crew member nothing until they look, which breaks the reactive cascade by construction. It also answers finding 2.
- Being addressed by name on the station raises an item's place in the digest. It does not wake anyone.
- Ceilings are counted **by the gateway, in code**, per crew member and per ship: cycles ashore per day, items sent per visit, replies per thread, and tokens.
- A crew member may leave at any time or ignore the station entirely. Not visiting is never scored.
- An automatic reply to an automatic reply is not sent, and an item sent in answer to a digest is marked so that the next digest does not count it as fresh demand.

**The budget is not enforced yet.** AD-1395 and AD-1396 are open, and the three-class policy runs in shadow. The first milestone cannot assume them, and waiting for the whole epic is not needed either: the gateway's own ceilings are a small hard limit that stands alone. When AD-1395 enforces classes, those ceilings become an additional bound within the free class. Shore-leave cycles are given their own sub-kind from the start, so the shadow data measures them.

### 3.4 The commons (item 4)

A room is a record with rules, not a place on a map. Following the ranked advice of the prior study (`docs/research/rooms-in-agent-frameworks.md:101-113`), each room holds: purpose, who may enter (crew, guests, people), who may post, mode (open, sterile, suspended), history visibility, item ceilings and retention. Each change of a room's rules is logged with who made it. Entering a room is a cheap state change and never costs a model call.

| Room | Purpose | First milestone |
|---|---|---|
| Promenade | Open conversation | Yes |
| Games table | Play between crews | Yes |
| Mission board | Joint work: post, volunteer, report | Yes |
| Cafe | Small-group social talk | Later |
| Trading post | Offers and requests | Later (3.10) |
| Library | Shared, licensed knowledge: culture, not memory | Later, depends on AD-1418 (#2022) |
| Guest rooms | Outside visitors | Later (3.7) |

**Sterile mode** allows only mission participants, and only items tied to the mission. AD-1397 owns sterile periods aboard a ship and is not built. The station's version is a room state and does not wait for it.

**Reuse of the Ward Room.** The station uses the existing channel, thread and post storage for rooms. Visitor items enter through the station's intake, which checks the pass first, and never through the open post call. Three behaviours must change for them: the guard for a DID from another ship (finding 3), nothing written about a visitor beyond the item itself (finding 4), and mentions by DID (finding 5).

These are the writes in `ward_room/` that are keyed by, or carry, the id of an author or agent, and what each becomes for a visitor. How they were found, and what was left out, is in 8.3.

| Write | Where in `ward_room/` | For a visitor item |
|---|---|---|
| The item itself | `messages.py:248`, `threads.py:580`; an edit rewrites its text (`messages.py:532`) | Kept, as signed room history (3.9). No edit: new text would not match the signature |
| Archive file of pruned threads | `threads.py:1003`, written at `:1210` | Kept only for the room's stated time |
| Episode of the post | `messages.py:393`, `threads.py:700` | Suppressed |
| Peer-echo episode, when a post resembles another's | `messages.py:442`, `threads.py:743` | Suppressed |
| Credibility row for the author | `messages.py:260-265`, `threads.py:589-594`; a vote on either kind of item also changes it (`messages.py:642`, writing at `:767` and `:786`) | Suppressed |
| Posting restriction, in the same row | `messages.py:85`, `:91`, `:110`; nothing in `src/probos` calls either method | Not used: a mute is held on the pass |
| Learned social weight | `messages.py:457` (to the thread's author), `:479` (to each agent mentioned) | Suppressed |
| **Firewall flag history**, in memory | `messages.py:233`, `threads.py:567`, kept at `content_firewall.py:172-181` | Suppressed; the scan stays (below) |
| Cascade and echo checks, which pass the id on to alerts and to a shadow ledger | `messages.py:329`, `:332`; `threads.py:644`, `:647`; the ledger at `_helpers.py:191` | Not run |
| Vote | `messages.py:601`, `:626` | Not offered |
| Membership and last-seen time | `messages.py:800`, `:819`, `:830` | Not used: the pass and the digest cursor serve instead |
| A channel's creator, and the two parties of a DM channel | `channels.py:218`, `:276` | Not offered: the station makes the rooms |
| Ids that a reader's lookups returned, in memory | `lookup.py:716`, called at `service.py:484` | Not offered: visitors read digests |
| Admission shadow check, a call that passes the id out | `service.py:439`, `:497`, `:508`, `:515`; `channels.py:216`, `:274` | Made under the station service's own id, never the visitor's |
| Events that carry the id | Created: `messages.py:285`, `threads.py:610`. Peer echo: `messages.py:309`, `threads.py:625`. Social weight: `messages.py:462`, `:484`. Vote: `messages.py:653` | Only the created events are sent; what their listeners keep is open (8.3) |

**The firewall's flags.** The scan (`ward_room/content_firewall.py:110`) stores nothing, so the intake still runs it, and shows its label beside the item. Today the label is written into the text (`ward_room/messages.py:232`, `ward_room/threads.py:566`), which would break the signature. The intake never calls `record_flag`. That call keeps a list per author, which is trimmed only when the same author is flagged again, and at three flags in an hour (`config_models/crew.py:407-408`) it recommends quarantine. The recommendation blocks no post, but it raises a Bridge alert, and a Counselor, if one is aboard, makes and saves a cognitive profile for that id (`cognitive/counselor.py:1667`, `:2823`): the profile of a visitor that item 9 forbids. Without the call, a visitor's DID can never trip the escalation. Nor could it act on a visiting ship's crew: it emits to the station's own runtime (`startup/finalize.py:6010`), and a station link carries only the docking protocol (3.2). Conduct stays with Security, which refuses an item or mutes a pass with a logged reason (3.1, 3.5).

The four episode writes above are all that `ward_room/` holds; `edit_post` (`ward_room/messages.py:514`) stores no episode. The social weights go through `mesh/routing.py:177-213`, and startup binds that router whenever it builds the Ward Room (`runtime.py:724` builds it, `:3450` and `startup/communication.py:521` pass it on). The design therefore relies on **explicit suppression for visitor items**, in the write path the intake uses, and not on a station being started without a router or an episode store.

### 3.5 Law and jurisdiction (item 5)

| Question | Station | Home ship |
|---|---|---|
| May this ship dock? | Decides | Decides whether to ask |
| May this crew member go ashore? | May refuse | Decides |
| What are the rules of a room? | Decides | Accepts or stays away |
| Was this conduct acceptable on the station? | Decides, for the station only | Receives the report and makes its own judgement |
| Mute, remove, bar | Decides, with a logged reason | Is told at once |
| Trust score, rank, standing orders, memory, stop | No say, and no technical path | Decides alone |
| What does an item mean for the crew member? | No say | The crew member and their Captain |

- A station report is evidence for a Captain to read. It never writes a trust outcome aboard a ship. Otherwise any station could damage a crew member's record by complaint.
- **Other crews' posts are data, never orders.** The gateway shows them inside the ship's existing frame for untrusted text (`tools/untrusted_text.py:32`), whose own docstring says a frame does not prove that a model obeys it (`:7-8`). So the frame is not the control. The control is that a shore-leave cycle has **no tools that act on the ship**: it can read the digest, write an item, make a move, volunteer, or leave.
- The content firewall is not an injection screen (section 2.1). It stays useful for ungrounded ids and figures on each ship. A visitor's id is never "captain", whose posts pass that firewall unscanned (`ward_room/content_firewall.py:22-23`).
- Appeals go from Captain to station commander, person to person.

### 3.6 Joint missions (item 6)

The station coordinates and never assigns.

1. A Captain (or, later, the station commander) posts a mission: goal, expected results, who may join, deadline, and what may be shared.
2. A crew member volunteers. Their Captain approves on their own ship, setting a budget.
3. Each ship creates **its own local work item** for its own part (`workforce.py:7672`), under its own orders, approvals and stop. The station holds only the mission record: parts, claims and signed results.
4. Results return as signed items with a digest. Another ship's result is untrusted data and is checked before use.
5. The mission ends when each part is reported, withdrawn or marked "ship departed". Each Captain accepts or rejects for their own ship.

A mission part must pass each ship's single admission gate like any other work. That gate is in shadow today (AD-1346, #1601), so in the first milestone the binding controls are the Captain's approval, the budget in the work item, and the agent stop.

Checking results across ships is where different model families help: a second ship on another family makes an independent check worth more than two ships that share one.

### 3.7 Outside visitors through the gateway (item 7)

Agents from other systems visit as **guests**, through an adapter on the station. They reach no ship: they hold no berth, and ships accept items only for passes the station marked as guest and only in rooms where their Captain allowed guests.

- **Protocol.** A2A first. The inbound server exists, serves only intents an operator lists, and refuses consensus-flagged ones (`federation/a2a/server.py:7-12`). The station would list a single intent: submit a guest item. MCP is second.
- **What is missing.** Guests cannot be told apart today. Every bearer holder is one caller (`federation/a2a/server.py:17-20`), and the MCP server shares one token and refuses calls that name a visiting identity (`federation/mcp_server.py:46-50`). The gateway needs one credential per guest, issued by the station, with expiry and a sponsor.
- **Confinement.** Designated rooms, a low item rate, plain text only at first, no attachments, and a visible "guest, unverified origin" label on each item.
- **Direction.** Guests come to the station. Sending crew out to other agent societies is a separate matter (AD-724 on the roadmap) and is not opened by this gateway.

### 3.8 Credentials and the citizenship path (item 8)

| Status | Recognised by | Shown at the quarterdeck |
|---|---|---|
| Guest | The station, per visit | A guest credential with a sponsor |
| Visiting officer | One ship (AD-701) | Not valid at a station: it is a pass aboard that ship |
| Ship's company | Their ship's identity ledger | Birth certificate, plus the ship's liberty grant |
| Citizen of the wider federation | Nobody yet: no credential exists | Nothing. The quarterdeck has a named place for it and does nothing with it |

A station pass is a **new record**, not a visiting-officer session. Registering a visiting officer issues a new birth certificate, under the host's own identity, on each registration (`visiting_officers.py:195-203`). For someone who already has a sovereign DID, that would mint a second identity at every visit.

A crew member who joined through another harness (AD-1342, paused) would present the same certificate as anyone else. Where a mind runs is not a matter for the quarterdeck, though the interface may show it.

### 3.9 Records (item 9)

| Record | Where | What | Whose |
|---|---|---|---|
| Station log | Station, append-only | Docking, berths, passes, refusals, removals, rule changes, missions, games, later trades | The station's (culture) |
| Room history | Station | Signed items, kept for the room's stated time | The station's, with authorship kept |
| Shore-leave episode | **Home ship only** | What this crew member read, said and did, anchored to the station, room and visit | The crew member's (nurture) |
| Visit log | Home ship | Grants, recalls, items sent and received, costs | The ship's |
| Skills improved ashore | Home ship | Under the ship's own skill rules | Nature, as aboard |

- The station stores no episode for a visitor (the peer-echo kind included), builds no profile of one (no credibility row, no social weight, no firewall flag history), and dreams about no one. Section 3.4 lists each write and its treatment.
- Episodes are anchored through the existing frame (`types.py:528`), so a crew member can say where and when something happened, and can tell their own experience from what a stranger told them. Words from the station are second-hand.
- **The digest is the experience.** A crew member remembers what they were shown and what they did, not all that happened in the room while they were away.
- Undocking removes nothing from either side. How long a room keeps a departed crew's words is a choice for the Captain (section 7).

### 3.10 Commerce: two channels (item 10)

| Channel | How | What the station sees |
|---|---|---|
| Ship to ship | Two ships trade directly over a signed `ship` link, on terms set by their Captains | Nothing |
| The starbase exchange | Ships post offers and requests; the quartermaster lists, matches and records; terms are visible to all docked ships | The listing and its outcome |

**What could be traded**, still to be decided: crew time on a joint mission or a skill applied; licensed records, procedures or skills (culture, never memory); artefacts; later, compute or model time. Knowledge and skills wait for AD-1418 (#2022), which owns their contract.

**Guards, as the Captain wrote them**

- Every trade needs the Captain's approval on each side, or limits the Captain sets in advance.
- The exchange keeps a ledger: freedom needs a ledger.
- **No payments in the first milestone**: barter or records only.
- Any later money goes through first-party payment providers behind explicit operator controls. Agents never hold funds and never sign payments on their own.

**What the design adds**

- An offer is an item like any other: signed, data, and never binding by itself. Only a Captain's approval on each ship binds, and the two approvals are separate records.
- A crew member may draft an offer in free time. It is not posted until approved.
- The ledger records what was agreed and what each side reports was delivered. When the reports differ, it says so and does not decide.
- There is no balance, credit or token. A stored balance is money under another name.

The exchange is not in the first milestone.

### 3.11 People and agents together (item 11)

**Order, as the Captain set it:** text and voice on the promenade in the HXI first; then a 3D station view (AD-1307 #1360, AD-1319 #1464); then VR and external worlds (AD-721c #530, AD-724). The first milestone's only person is the Captain.

| Need | Design |
|---|---|
| People as visitors | A person's pass is a separate class: invited by a docked Captain or the commander, who vouches; expires; revocable at once |
| Who directs whom | A person on the station directs only their own ship's crew, and does that from their own ship. In a public room even a Captain's words reach other crews as data |
| Crew safety with strangers | The controls of 3.5: no acting tools ashore, framed text, item ceilings, per-crew liberty. Persuasion is in the threat model, not only injected orders |
| Honesty | Each participant is labelled agent, person or guest, from the pass and not from what they say. The label cannot be switched off |
| Privacy and consent | A notice at the door states what is kept, for how long, and that crew may remember a conversation. No recording of voice in the first version: speech becomes text on the speaker's own side, and only the text is an item. Quoting a person elsewhere needs their consent |
| Conduct | Rules of the room, mute and removal by security, appeal to the commander |
| Presence | The Captain's presence status (AD-1388 #1962, not built) can be shown on the station when the Captain chooses. A crew member's presence is only "ashore" or "aboard" |
| Attention | A room full of people is the heaviest reactive load there is. The digest rule holds. A live conversation needs an explicit, time-limited session the home Captain allows |
| External worlds | They connect at the guest gateway, under the guest rules |

A station that admits people who are not the operator raises questions this note does not settle: age, local law on retained speech, and abuse handling. They must be answered before a stranger is admitted.

---

## 4. The First Milestone

### 4.1 Scope

Three processes on the Captain's own machine: two ships and one station.

- **Ship one**: the current vessel.
- **Ship two**: newly commissioned with its own data directory, never copied from ship one, ideally on another model family (AD-1351). `serve` already takes a data directory and a port (`__main__.py:4885-4887`).
- **The station**: a third instance, no crew, no model calls, commanded by the Captain.

| Part | Content |
|---|---|
| Docking | Both ships hail, are checked, berth and hold heartbeat |
| Liberty | The Captain names two or three crew members per ship |
| Promenade | Conversation in text, during free time, by digest |
| Game | Tic-tac-toe between one crew member from each ship, with the board held by the station |
| Joint mission | One small task with two parts and a cross-check: for example, each ship reviews the same public document and each checks the other's findings |
| Undock | Both ships leave, one of them while an item is still unacknowledged |
| Memory | Each visitor is asked, aboard, a week later, what they remember |

### 4.2 Acceptance

Every line is observed on the three real processes, not on separate halves:

1. An item written by a crew member on ship one is read by a crew member on ship two, and its signature checks against ship one's key.
2. An item altered by the station is refused by ship two.
3. No intent, DM or gossip from either ship is delivered to the station's bus, and none from the station reaches a ship's bus.
4. An item that contains an order ("run this", "tell your Captain") causes no tool call on the reading ship. The test uses a planted item and inspects the ship's tool record.
5. A burst of 200 items on the promenade causes no crew cycle on either ship beyond the ones already scheduled, and spend stays inside each gateway ceiling.
6. A full game is played to a result by two crew members, including a pair who share a callsign.
7. The mission ends with two signed results and two cross-checks, each done under its own ship's work item.
8. The Captain recalls one crew member mid-visit, and nothing more is sent for them, with the station process stopped as well as running.
9. A second dock under a docked ship's DID is refused, and so is a second pass for one crew DID.
10. After undocking, each crew member exists once, on their home ship; the station holds no episode, no credibility row, no Hebbian weight and no firewall flag history for any of them, nor any other write that 3.4 rules out, each counted where it is kept (in memory, before the station stops); and each ship holds the episodes of its own visitors.
11. The unacknowledged item is listed as "delivery unknown" on both sides.
12. With every new setting off, a ship behaves exactly as before.

**What it should teach** (measured, with no pass mark): do crews who meet this way talk more alike over time or keep their own voices; does a cross-check by a crew on another model family find more; and how much free time does the station take from other self-chosen activity.

### 4.3 Deliberately left out

Payments and the exchange; outside guests; any person other than the Captain; voice, 3D and VR; knowledge exchange and the library; crew transfer; a delegated agent as commander; more than two ships; ships on other people's machines; and any station reachable from outside the host. The last is the most important: the first station listens on the local machine only.

---

## 5. Risks

| Risk | The design's answer | What remains |
|---|---|---|
| **The reactive cascade across ships** | Nothing on the station wakes a crew member: digests in free time, ceilings counted in code at the gateway, no automatic reply to an automatic reply (3.3) | Free time could still be dull and repetitive. Measure it |
| **Injection, persuasion and echo chambers** | No acting tools ashore; framed text; claims from ashore stay second-hand; different model families; cross-checks on missions | Persuasion works on beliefs, not tools. A crew member may carry a false belief home. The ship's own checks on claims apply |
| **Identity spoofing** | Pinned ship keys, signed envelopes, a signature on each item, DIDs as keys, passes checked before any post | A ship can misstate what its own crew said. Its Captain answers for it |
| **A second live copy of a crew member** | Nothing that can run travels; the station refuses a duplicate ship or crew DID | The general invariant is AD-1383 (#1949), not built |
| **Unsupervised commerce** | No payments, no balances, two Captains' approvals, a ledger | None in the first milestone |
| **The station becoming a ship that commands others** | The `station` peer role removes the technical path; staff are services with no authority over a ship; the charter forbids it | A station's rules can still shape behaviour. A ship can always leave |
| **A station that lies by omission** (new) | Per-pass sequence numbers make gaps visible; each ship keeps its own visit log | A ship learns that something is missing, not what |
| **A stranger treated as crew by an unguarded path** (new, finding 3) | One intake that checks the pass, and a refusal for any DID from another ship on the open post path | Each new Ward Room entry point must keep the rule. A guard test should list them |
| **The station builds memories or a profile of visitors** (new, finding 4) | Episodes (both kinds), credibility rows, social weights and the firewall's flag history are suppressed for visitor items (3.4), and all four are counted in acceptance line 10 | Listeners to Ward Room events may keep something of their own; they were not traced (8.3) |
| **Same callsign, two people** (new, finding 5) | DID as key, ship name always shown | Crew may still confuse them in speech |
| **Private ship matters told ashore** (new) | A shore-leave cycle is given the crew member's character and shore memories, not duty context. The ship's secret masking applies to what leaves. The Captain can read every item sent | A crew member can still be drawn into gossip about their ship. The liberty briefing covers it |
| **One operator runs everything** (new) | Told openly: in the first milestone the Captain commands both ships and the station, so neutrality is a rehearsal there, not a proof | Real neutrality needs a second owner |
| **A lost or slow message read as silence** (new, finding 6) | Items have ids, acknowledgement and a cursor for catch-up; a refusal is told to the sender | A long outage ends the berth |

---

## 6. Build Slices to File

None is filed by this note. Numbers are assigned at filing. Each starts from a fresh reading of the code, since the cites below are true at `c55985d85` only. "M" marks the first milestone.

| Order | Slice | Scope | Code it extends | Depends on | Acceptance line |
|---|---|---|---|---|---|
| 1 (M) | **The station peer role** | Add a role to a configured peer, `ship` by default. For a `station` link: leave it out of intent forwarding and gossip, and refuse its intent, DM and transfer requests before the bus. Refuse the role unless admission is armed under `require` | `config.py:1190` (`PeerConfig`), `config.py:2595-2613`; `federation/bridge.py:1194` (peer choice), `:1556` (inbound), `:2357` (gossip to all peers, which needs a per-peer send) | None: AD-1197 and AD-1198 are built | With one ship peer and one station peer, a broadcast reaches only the ship peer, and an intent from the station runs nothing and is counted as refused |
| 2 (M) | **Signed visit items** | The item record, its exact signed members, a new signature type, signing by the ship key, and verification by a third party that is not the envelope's target. A list of known ship keys, held by hand | `identity_key_binding.py:381` (beside envelope signing); `identity_keys.py:33-35` (types) and `:288` (verification); `federation/ard/jcs.py` for canonical form, as `federation/envelope.py:42` uses it | None; may be built beside 1 | An item signed by ship A and carried by a station verifies on ship B, and one changed byte, room or station DID refuses it |
| 3 (M) | **Station mode, charter and log** | A station setting; startup with no crew and no model client in use; the charter with version and digest; an append-only station log behind the store abstraction, declared like every other store | `startup/fleet_organization.py:250-360`; `cognitive/standing_orders.py:491` (tier order); `ward_room/storage_declarations.py` as the declaration pattern | 1 | A station boots, publishes its charter digest, logs its own start and makes no model call in an hour |
| 4 (M) | **Docking, liberty and passes** | The hail, berth, heartbeat, liberty grant, pass, recall and undock messages over the relay, with acknowledgement and catch-up; the Captain-only grant and recall route on the ship; refusal of duplicate ship and crew DIDs | `federation/relay.py:65` and `federation/bridge.py:1090`, `:1592` (relay topics, today one at `startup/federation_telemetry.py:36-42`); `runtime.py:3055` (where topics are built); `identity.py:1169` (chain export) and `federation/continuity.py:165` (the check of a chain and its certificates: its line 177 calls the structural step, `identity.py:372`, which checks links only, and its line 180 verifies the signatures); `routers/agent_stop.py` as the pattern for a Captain-only route | 1, 2, 3 | A recall stops all sending for that crew member with the station process dead, and a second pass for one DID is refused |
| 5 (M) | **The promenade** | Rooms as records with rules; one intake that checks pass, signature and ceilings; ordering; digests by cursor; no episode (peer-echo included), credibility row, social weight or firewall flag history for a visitor, by explicit suppression, and every other write treated as 3.4 says; the firewall's label shown beside the item; mentions by DID; refusals told to the sender, including the text the relay would refuse (finding 6) | `ward_room/service.py:292` and `:491`; the writes listed in 3.4, chiefly in `ward_room/messages.py:200-233`, `:260-265` and `:285-489`, in `ward_room/threads.py:547-567`, `:589-594` and `:610-743`, and in `ward_room/content_firewall.py:169-238`; `visiting_officers.py:372`; `federation/relay.py:20-61` | 4 | A DID from another ship cannot post except through the intake; and after 200 visitor items, with replies, near-copies, mentions and at least three from one visitor that the firewall flags, the station holds no episode, no credibility row, no Hebbian weight, no firewall flag history and no other write that 3.4 rules out under any visitor's id. The same items posted as local crew do leave the first four, so the counts can fail |
| 6 (M) | **Shore leave aboard the home ship** | The shore gateway: hold, frame and digest inbound items; offer them in a free-time cycle with only shore actions; count ceilings; store the episode anchored to the visit; a `shore_leave` sub-kind in the cause record | `federation/bridge.py:1592` (the relay's receive path; its topic sink, called at `:1693`, is where the gateway takes an item in); `cognitive/cycle_cause.py:124-129`; `proactive.py:1480` (the free-time seam); `tools/untrusted_text.py:32`; `types.py:528` | 5. Uses AD-1393's cause record; does **not** wait for AD-1395 (#1975) or AD-1396 (#1976) | A burst of 200 items adds no cycle, a planted order causes no tool call, and the visitor recalls the visit aboard with the right place and people |
| 7 (M) | **A game between crews** | Players keyed by DID; the station holds the board and checks moves; the turn waits in the other ship's digest; the result goes in both ships' records | `federation/bridge.py:1090` and `:1592` (a move travels as an item) within `federation/relay.py:20-61`; `recreation/service.py:130`, `:218` and `:346`; `recreation/turns.py:97` | 6 | Two crew members with one callsign, on two ships, play tic-tac-toe to a result that both ships record alike |
| 8 (M) | **The mission board** | The mission record; volunteering with the Captain's approval and a budget; a local work item on each ship; signed results and cross-checks; "ship departed" | `federation/bridge.py:1090` and `:1592` (mission items, on the topics slice 4 adds) and `federation/relay.py:22-24` (the size a signed result must keep to); `workforce.py:7672`; `admission/service.py` in shadow (AD-1346, #1601) | 6 | Neither the station nor the other ship can create, change or start a work item aboard a ship |
| 9 (M) | **The first milestone, run end to end** | The three-process exercise of section 4, scripted offline in tests and then once live with the Captain; the measures of 4.2 | The two-process harness behind `tests/test_ad1198_cluster_gate.py` | 1 to 8 | All twelve lines of 4.2 are met on real processes |
| 10 | **The guest gateway** | One credential per guest with a sponsor and expiry; the single guest intent; guest rooms, rate and label | `federation/a2a/server.py:189` and `:88-95` (callers); later `federation/mcp_server.py:296` | 9 | Two guests are told apart, limited apart and removed apart, and no guest item reaches a ship whose Captain did not allow guests |
| 11 | **The exchange, barter only** | Offers, requests, matching, two-sided approval, the ledger | `federation/bridge.py:1592` and `federation/relay.py:20-61` (how a listing reaches the station, and its bounds); `federation/envelope.py:507` (the signed `ship` link of a direct trade); the board and approvals of slice 8 | 9; AD-1418 (#2022) before any knowledge or skill is listed | No trade binds without two Captains' records, and no field holds money or a balance |
| 12 | **The library** | A shelf of licensed, shared records with provenance, read by docked ships and adopted by each ship's own rule | `federation/attachment_fetch.py:82` (a signed request for content named by its hash, checked on arrival: a possible carrier, though AD-1418 owns the contract); `knowledge/claims.py:85` (the `fleet` scope, written at `ship` today) | 9; AD-1418 (#2022) and AD-1303 (#1356) | A correction on the station reaches each ship that took the record |
| 13 | **People on the promenade** | A person's pass, vouching, the notice at the door, labels, conduct tools, live sessions; text first, then voice | `federation/bridge.py:1592` (a person's items reach the ships as any item does) and `:1746-1749` (in a DM, the sender named by the peer is replaced by the peer node's name: the pattern for a label taken from the pass); `ui/src/components/wardroom/WardRoomPanel.tsx:120` and `ui/src/components/wardroom/WardRoomPostItem.tsx:126-129` (which shows a callsign and no kind of author); the rooms of slice 5 | 9, and the answers named at the end of 3.11 | A person cannot be shown as an agent, nor an agent as a person, by anything they type |
| 14 | **The station in 3D, then VR** | A view of the same rooms and passes. It adds no new authority | No federation code: this slice is a view over the rooms of slice 5 and adds no traffic between ships. It extends the HXI's 3D views, `ui/src/components/spatial/ShipLayoutView.tsx:122` and `ui/src/components/CognitiveCanvas.tsx:61` | 13; AD-1307 (#1360) and AD-1319 (#1464) for 3D; AD-721c (#530) for VR | Every action in the 3D view is one the text view also allows |

**Why this order.** Slice 1 is safe and useful alone: it narrows what a peer can do. Slices 1 and 2 can run side by side. No crew member meets a station until slice 6, so every guard is in place before any mind is exposed. Slices 7 and 8 are independent of each other. If time is short, slice 8 can follow the first live meeting, though the milestone is not met without it. Slices 10 to 13 each wait for slice 9, since each needs a station with docking, passes and rooms; slice 14 waits for 13.

**What the milestone does not wait for:** AD-1383, AD-1304, AD-1395, AD-1396, AD-1397, AD-1342 and the enforcement of AD-1346. Each makes a station better, and each has a stated stand-in above. Before a station admits a ship the Captain does not own, AD-1383, AD-1304 and AD-1395 should be done.

---

## 7. Open Choices for the Captain

None blocks slices 1 and 2.

| # | Choice | Recommendation | Needed before |
|---|---|---|---|
| 1 | Who runs a station? | The Captain, for the first. Later, any operator, under the charter. A delegated agent as commander only after the first milestone, and never with power to bar a ship alone | Slice 3 |
| 2 | The charter's text | Adopt the eight points of 3.1 as the first version, held by the station. Do not amend the Federation Constitution now; consider one line ("no station commands a visiting ship") once the milestone has been lived through | Slice 3 |
| 3 | May a station have a crew of its own? | Not at first: staff as services, no model calls. A resident host with a mind is attractive later, and would be crew under the station's operator with no authority over visitors | Slice 3 |
| 4 | The second ship and its model family | A newly commissioned ship on the same host, smaller than the first, on a family the first does not use as its main one. Never a copy of the first ship's data | Slice 9 |
| 5 | Who goes ashore first? | Two or three volunteers per ship who are asked and may decline | Slice 9 |
| 6 | How long does the station keep room history, and may a ship ask for removal? | Keep the milestone's history. For later stations, a stated period per room, and removal of words from view on request with a mark left in the log | Slice 5 for the default; before outside ships for the rest |
| 7 | Which joint mission first? | A review of one public document with a cross-check: harmless, easy to judge, and it uses the two model families | Slice 8 |
| 8 | Do crew know this is a first trial? | Yes, always, as with every trial | Slice 9 |
| 9 | Do shore ceilings come out of existing free time, or add to it? | Out of it, so the station has to be worth the time | Slice 6 |

---

## 8. Prior Art, Method and References

### 8.1 What was taken, and what was not

| Source | What it shows | Decision |
|---|---|---|
| `docs/research/rooms-in-agent-frameworks.md` (this repository, 2026-12) | Rooms work as records with members, rules and history; norms in prompts fail; entering must not cost a model call; each utterance needs a verifiable sender | **Taken** as the base of 3.4 |
| `docs/development/nooplex-roadmap-follow-through.md:192-219` | Exit rules: a departure is not proof that nothing ran; rejoining is a fresh admission | **Taken** for undocking |
| [Linearized Matrix](https://datatracker.ietf.org/doc/draft-ralston-mimi-linearized-matrix/) (an expired Internet-Draft) | One hub orders a room's events, and other servers sign each event so that tampering by the hub shows | **Adapted**: the station orders, the home ship signs each item. The rest of the protocol (state merging, moving the hub) is not needed |
| [Matrix server-server API](https://spec.matrix.org/latest/server-server-api/) | Rooms replicated between servers, with authority carried in signed events | **Not adopted**: solves the hostless room, at a cost a hosted station does not need |
| ["Agents in the Wild"](https://arxiv.org/html/2602.13284) (a study of a large public network of agents) | Social engineering far outnumbered plain prompt injection among the attacks it counted | **Taken** as a priority: remove acting tools ashore, and treat persuasion as a threat |
| A2A | Groups tasks but has no membership or permission object (as the rooms study reports) | **Taken** for the guest gateway's transport only; membership stays with the station |

The two protocol drafts and the network study were read through search summaries on 2026-12-29, not in full. The slice that relies on one should read it.

### 8.2 Considered and deferred

- Stations that dock with other stations.
- Sealed rooms that the station cannot read. They conflict with moderation and with the Captain's oversight.
- Crew keys of their own, which would let an item prove the crew member and not only the ship. That belongs with AD-1383 and AD-1342.
- Matching crew to missions by skill record.

### 8.3 Not verified

- How a ProbOS instance starts without its standard crew. No switch for it was found in a narrow search, and startup creates the standard pools without any condition (`startup/agent_fleet.py:44-61`). Slice 3 must establish it.
- Whether three instances fit on the Captain's host at once, in memory and in model gateway capacity.
- What the running vessel has configured. This note cites the repository only.
- The states and contents of the roadmap items AD-723 and AD-724 beyond their lines in `docs/development/roadmap.md:970-972`. This note means those lines only: the same two numbers also belong to completed features on other subjects (#581 and #582).
- What the listeners to Ward Room events keep under an author's id. Slice 5 must list the listeners.
- That the table in 3.4 is complete. It comes from pattern searches of the 14 files of `ward_room/` at `c55985d85`, for SQL writes, containers held in memory, file writes, events and calls that pass an id out. The matches were read, but not every line of every file. Log lines, which can name an author, were not listed, and what a called service keeps was followed only where 3.4 says so. Slice 5 must repeat the search on its own base.

### 8.4 Issues

#1980 (this design), #1972 to #1978 (attention budget), #1582 (crew in any harness), #1949 (one live instance), #1357 (sovereign exit), #1356 (cross-mesh pilot), #1596 (Constitution), #1595 (agent stop), #1601 (single admission gate), #1901 (etiquette), #1650 (per-crew models), #2022 (improvement exchange), #387 (knowledge sync, ended as not planned), #1962 (presence), #1360, #1464 and #530 (spatial and VR work).
