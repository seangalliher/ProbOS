# Crew Belief Consistency: What Agents Believe, How Conflicts Are Found, and What Outside Work Offers

**Status:** research note, not a build plan. Drafted 2026-12-05 for the Captain's question: what beliefs do crew agents hold, how do they detect inconsistencies among them, could "belief-consistency training" shape how they reason over memory and knowledge, and how do individual beliefs relate to beliefs the whole ship holds?

**Evidence base.** Code citations are `origin/main` at `fe0e4ee4` (PR #2061). The local `main` checkout is older (`a787a618`), so line numbers were read from `origin/main`. The consciousness-indicator audit cited here is on the open PR #2063 branch, not yet merged. Outside papers were found by web search on 2026-12-05. Their abstracts were read, but not the full papers. Items marked *unverified* could not be confirmed.

---

## 1. Short answer

- **Crew hold many kinds of belief, in many separate stores.** None is called a "belief": episodes, notebooks, Ship's Records, trust scores, Hebbian weights, standing orders, working memory and the system self-model. There is no single, inspectable set of claims an agent holds, so nothing can be checked against everything else.
- **ProbOS detects contradictions in at least eight places.** Almost all of them are infrastructure that logs, alerts the Bridge or feeds a dashboard. Almost none reaches the agent's own reasoning. Three hooks that would let a conflict change a belief's weight have **no callers**:
  - the Records confidence `contradict_entry` / `confirm_entry`;
  - the episode-level `mark_contradicted` (AD-871);
  - the agent-facing verification tool.

  One revision path is live: an episode that its own act record contradicts is dropped from recall (AD-1293).
- **The crew's best conflict handling so far is emergent, not built.** In the stasis-count and stasis-duration investigations, they kept two figures side by side, asked for the source, used independent readers, and called neither canonical until the record settled it. ProbOS has no structure that holds a conflict open like that. The divergence advisory fired on every rewrite instead (BF-1017).
- **The "belief-consistency training" the Captain heard of needs weight access.** It is almost certainly Google DeepMind's *consistency training* (Oct 2025) or Anthropic's *Internal Coherence Maximization* (2025–26). On a frozen model, the part that transfers is the old idea behind them: an external belief store, with contradiction detection and revision done outside the model (BeliefBank, ConCoRD, truth maintenance, AGM). That fits ProbOS's "structure the agent reasons with" principle well.
- **Recommendation, if anything is built:** give each agent a small *claims ledger* that it reads in its own reasoning. Each entry holds a claim, its source, its confidence and any open conflicts. Make "open conflict" a first-class state, not an error. Ship-wide belief would then be what independent agents' ledgers agree on, with the dissent kept on the record. This is a cognitive mechanism, works on any model, and builds on stores that already exist.

---

## 2. What counts as a "belief" in ProbOS today

The term "belief" here means any content an agent can act on as true. Each store is scoped to an individual, a department, or the ship (or fleet).

| Store | What it holds | Scope | Provenance / confidence carried | Evidence |
|---|---|---|---|---|
| **Episodic memory** (Tier 1) | What happened to me. Experiences, with outcomes. | Individual (sovereign) | `MemorySource` DIRECT / SECONDHAND / SHIP_RECORDS / BRIEFING. `AnchorFrame` (when/where/who). A content hash (AD-541e). Activation decay. | `types.py:517-522`, `types.py:527`, `cognitive/episodic.py:1077` |
| **Provenance envelope** (AD-871) | How strongly I believe each episode | Individual | `source_type` → store-time `confidence` (observation 0.8, agent inference 0.5, reflection 0.5). `verification_count` and `contradicted_by` fields. An optional confidence weight in the recall reranker. | `types.py:719-721,762-800`, `cognitive/episodic.py:3461,4452-4486` |
| **Anchor confidence** | How well grounded an episode is (reality monitoring, Johnson & Raye) | Individual | Weighted anchor-quality score | `cognitive/anchor_quality.py` (AD-567c) |
| **Working memory** | What I am doing now and what I just saw | Individual, transient | Entry type and recency | `cognitive/agent_working_memory.py:287` |
| **Notebooks** (Ship's Records) | What I have concluded: an agent's written findings on a topic | Authored by an individual, readable by department or ship according to classification | Author, topic, classification. AD-444 confidence per entry. | `knowledge/records_store.py`, `knowledge/confidence_tracker.py` |
| **Σ commons** (`publish_finding`) | Findings an agent chose to share | Ship | Department gate, rate bounds, git history | DECISIONS AD-1140 / AD-1141 |
| **Operational knowledge** (Tier 3, KnowledgeStore) | Trust snapshots, routing weights, system facts | Ship | Snapshot time | `dream_adapter.py` `periodic_flush` |
| **Ship's Archive** | What earlier generations knew ("culture") | Ship, across generations | Labelled as inherited | AD-524. Oracle `cognitive/oracle_service.py` |
| **Skills / procedures** | How to do things ("nature") | Ship, across generations | Lineage, kept outside the agent's self-narrative | AD-1341. Nature/Culture/Nurture decision |
| **Trust network** | How reliable each peer is | Ship (one shared network) | Beta(α, β) per agent | `consensus/trust.py:34`, `record_outcome` at `:372` |
| **Hebbian weights** | Who and what goes together | Ship | Weight and decay | `mesh/routing.py:39` (`REL_SOCIAL` at `:30`) |
| **Standing orders** | Norms and principles: what we hold true about conduct | Federation → ship → department → agent | Tiered files. `federation.md` is immutable. | `cognitive/standing_orders.py:7,110` |
| **System self-model** | Runtime facts about the vessel | Ship | Snapshot | `cognitive/self_model.py` (AD-318) |
| **Counselor profiles** | Beliefs *about* an agent (cognitive and clinical) | Held by an individual (the Counselor) about others | Clinical audit | `cognitive/counselor.py` |
| **The model's own weights** | Parametric "belief": everything the LLM was trained on | Every agent on that model | None visible. AD-568 weighs it against episodic memory. | `cognitive/source_governance.py:60,110` |

**What is missing is the unit itself.** No store holds a *claim* (a proposition with a truth status) as a first-class object. Episodes are events, notebooks are documents, and trust is a number. "Episode count before stasis was N" lives inside free text in a notebook and in episode outcomes. A contradiction can only be found by comparing text similarity (Jaccard) or embedding distance, never by comparing two claims about the same thing.

---

## 3. Every existing contradiction or divergence check

"Reaches the agent" means the result changes what the agent reads in its next reasoning step. "Changes the belief" means it alters a weight, a confidence or retrieval.

| # | Check | What it compares | Method | Reaches the agent? | Changes the belief? | Evidence |
|---|---|---|---|---|---|---|
| 1 | **AD-403 episode contradiction** (dream Step 3.5) | Two of one agent's episodes: similar input, opposite outcome for the same intent | Word Jaccard ≥ 0.85 plus outcome flip | No | **No.** The callback only logs (`on_contradictions` → `logger.info`). The planned `superseded_by` (BF-148 P1, AGM) was never built, and #169 closed without it. | `cognitive/contradiction_detector.py:37`, `cognitive/dreaming.py:518`, `dream_adapter.py:301-311` |
| 2 | **AD-610 write-time contradiction flag** | New episode against recent ones | High content overlap, low outcome overlap | No | No. "It only logs and never changes the decision" (BF-967). | `cognitive/storage_gate.py:92-98,181-210` |
| 3 | **AD-563 knowledge linter** | Notebook entries on the same topic | Contradictory keyword pairs | No (dream-time lint report) | No | `knowledge/knowledge_linter.py:76,153`, called at `cognitive/dreaming.py:1551` |
| 4 | **AD-444 record confidence** | A record against confirming or contradicting evidence | ±delta, auto-supersede below a floor | — | **Would**, but `confirm_entry` / `contradict_entry` have **no callers** | `knowledge/records_store.py:912-921`, `knowledge/confidence_tracker.py:60-77` |
| 5 | **AD-554 cross-department divergence** (the "divergence advisory") | A new notebook entry against other departments' entries on the same topic | Similarity < 0.3 on the same topic slug | Indirectly: a Bridge alert, and an All Hands post that agents then read | No | `knowledge/records_store.py:1273,1383-1390`, `proactive.py:3476-3591`, `bridge_alerts.py:676`. **BF-1017 (#1909, open):** re-raised on each rewrite after a 300 s cooldown, giving 11–14 threads for one disagreement. |
| 6 | **AD-551 / AD-583 convergence and wrong convergence** | Agreement across departments, and whether it is independent or an echo | Similarity plus anchor independence | Counselor DMs (verification prompts) | No | `cognitive/dreaming.py:947,1248-1288`, `cognitive/counselor.py:1845` |
| 7 | **AD-567f cascade confabulation** | A Ward Room post against peers' episodes | Similarity plus anchor independence (circular reporting) | Bridge alert. The agent-facing tool `get_verification_context` has **no production caller** (BF-920: "not a live path"). | No | `cognitive/social_verification.py:337,546,701-712`, `ward_room/_helpers.py:59-80` |
| 8 | **AD-583f observable-state verification** | Echoed claims against actual system state | Pluggable StateProviders; only two exist (recreation, trust) | Event and Bridge alert | No | `cognitive/observable_state.py:47,63,100,190`, `ward_room/_helpers.py:157-175` |
| 9 | **AD-568e faithfulness** | A response against the recalled evidence | Token overlap (Self-RAG ISSUP-style) | Used in probes and qualification | No | `cognitive/source_governance.py:419`, `cognitive/memory_probes.py:309,652` |
| 10 | **AD-1121 confabulation probe** | An unresolved referent across independent samples | SelfCheckGPT self-consistency, context-free by signature | Gate on the chain | Blocks an output; no belief update | `cognitive/confab_probe.py:1-14` |
| 11 | **AD-860 crew verifier** | A sub-task result against its acceptance criterion | Independent crew judge tries to refute it | Yes: the result is verified or not | Gate only | `cognitive/crew_verifier.py` |
| 12 | **BF-204 / BF-922 output grounding** | A reply's hex ids against the given context | Deterministic | Gate | No | `cognitive/output_grounding.py` |
| 13 | **`[observed]` / `[inferred]` tags** | Self-labelling of claims | Standing order (prompt) | Yes: the agent does it | It is the agent's own discipline | `config/standing_orders/federation.md:229-231,278-281` |
| 14a | **AD-871 `mark_contradicted`** | Links an episode to the ones that contradict it | Helper only | — | **Would**, but has **no callers**. `contradicted_by` and `verification_count` are stored and loaded but never written. | `types.py:806-816`, `cognitive/episodic.py:4485-4486` |
| 14b | **AD-1293 self-contradicted episodes** | An episode against the turn's own write ledger (what the agent actually did) | Deterministic | Yes, by omission | **Yes. The one live revision:** a self-contradicted episode is excluded from recall. It is "ask the record" for one case. | `types.py:819`, `cognitive/episodic.py:3500,4833,5020` |
| 14 | **AD-582 knowledge-update probe** | Whether an agent prefers the newer fact | Qualification test | Measurement | No | `cognitive/memory_probes.py` |

**Pattern.** Detection is broad, and the logic in checks 6–8 is careful. It encodes independence, circular reporting and ground truth. But the outputs go to logs, the Bridge, the Counselor or the dashboard. The agent whose beliefs conflict usually never sees "you hold X, and Y contradicts it". The paths that would let it see that, or would weight the belief, were built and never wired (rows 4, 7 and 14a). The one revision that does run (14b) is narrow but shows the pattern works. This is the same shape the cognitive-vs-infrastructure principle warns about: BF-234/236/237 added four dedup layers, and BF-239's working-memory check solved the problem.

**The emergent behaviour outran the built one.** In the 2026-11-28/29 investigations (memory `case-study-stasis-count-investigation`), the crew:
- kept conflicting figures apart;
- tagged provenance;
- pre-registered criteria;
- used an independent reader;
- recused themselves when they had taken a position;
- formed the norm "a correction needs the same grounding as the original claim".

Seven agents found the BF-1033 Duration gap (#1981, open). They called neither figure canonical, and Ezri kept Duration out of her baselines. Meanwhile the machinery helped and hurt. BF-1017 multiplied the advisory, and BF-1018 decay archived the very memories being counted. The crew also failed once: five agents retracted correct figures on an authoritative but wrong correction. That is the conformity failure the outside literature measures (§4.3).

---

## 4. Outside research

Key: **[W]** needs weight training (open weights or a vendor fine-tune). **[A]** needs activations or logits but no training. **[F]** works on a frozen model through prompts or outside structure.

### 4.1 What the Captain most likely heard about

- **Consistency training against sycophancy and jailbreaks.** Irpan, Turner, Kurzeja, Elson, Shah (Google DeepMind), Oct 2025, arXiv:2510.27062. [W]
  - It trains the model to answer the same whether or not a prompt carries irrelevant cues: flattery, a stated user opinion, or a jailbreak wrapper.
  - Two variants: **BCT** matches outputs, and **ACT** matches activations. BCT is recommended.
  - It builds on **Bias-Augmented Consistency Training**, Chua et al., arXiv:2403.05518. [W]
- **Internal Coherence Maximization (ICM).** Wen et al. (Anthropic), *Unsupervised Elicitation of Language Models*, arXiv:2506.10139 (2025, rev. 2026). [W]
  - It chooses labels that are mutually consistent and predict each other, then fine-tunes on them. This is "training on its own consistency".
- **From Drift to Coherence: Stabilizing Beliefs in LLMs.** Kim et al., ICML 2026, arXiv:2606.17832. [W]
  - The phrase "belief consistency" matches this one best. It uses a self-consistency loss plus a "seed answer" prompt.
  - The loss needs weights. The prompt half is [F].
- **Follow-ups:**
  - *Consistency Training Along the Transformer Stack*, arXiv:2606.05817. [W]
  - *Probing the Lack of Stable Internal Beliefs in LLMs*, arXiv:2603.25187. [W]
  - TTRL (majority vote as reward), arXiv:2504.16084. [W]
  - Generator-validator consistency fine-tuning, Li et al., arXiv:2310.01846. [W]
  - Logically consistent LMs via a probabilistic-reasoning loss, Calanzone et al., arXiv:2404.12843 / 2409.13724. [W]

**Cautions from the same literature:**
- *Consistency Training Can Entrench Misalignment* (Africa and Mani, ICML 2026, PMLR 306; arXiv id unverified). It suppressed reward hacking but **amplified sycophancy**.
- *Knowingly Wrong*, arXiv:2611.05287. Training a model on things it believes false can induce broad misalignment.
- Critiques of TTRL: a wrong majority locks in (arXiv:2608.03545, 2605.19444).

The lesson: consistency is a means. Consistency with the wrong anchor (the majority, the user, the last authority) is a failure. This is the same failure as the five crew retracting on authority.

### 4.2 What works on a frozen model: external belief stores

- **BeliefBank.** Kassner et al., EMNLP 2021, arXiv:2109.14723. [F]
  - A belief store outside the model. A weighted MaxSAT solver revises clashing beliefs, and stored beliefs are fed back as context.
  - Consistency and accuracy both rose with no change to the model. This is the closest prior art to what ProbOS could do.
- **ConCoRD.** Mitchell et al., EMNLP 2022, arXiv:2211.11875. [F, partly A]
  - An NLI model scores relations between answers, and MaxSAT picks a consistent set. It wants answer probabilities.
- **Classic foundations:**
  - Doyle's *Truth Maintenance System* (1979) and de Kleer's *ATMS* (1986). A belief is held *because of* its justifications. Retract a premise and every dependent belief is marked out. An ATMS holds several consistent contexts at once.
  - AGM belief revision (Alchourrón, Gärdenfors, Makinson 1985): minimal change.
  - ProbOS's own P1 note already proposed AGM supersession.
- **Agent memory systems:**
  - Mem0, arXiv:2504.19413. An LLM chooses add, update or delete.
  - Zep / Graphiti, arXiv:2501.13956 (secondary confirmation). A temporal graph that marks old facts invalid rather than deleting them.
  - A-Mem, arXiv:2502.12110. "Memory evolution".
  - All [F]. Mem0's DELETE conflicts with ProbOS's "optimize, never delete". Zep's *invalidate with validity interval* is the compatible pattern.
- **2026 work on agent memory consistency.** All [F]. They show the field moving from "store more" to "know when a belief is stale":
  - *BeliefShift*, arXiv:2603.23848: temporal belief drift.
  - *STALE*, arXiv:2605.06527: cascading invalidation.
  - *AGM-Bench* (ICLR 2026; id not found): models show "belief inertia" after retraction.
  - *When Does Belief-Based Agent Memory Help?*, arXiv:2606.22030: reliability-conditional updating, plus a provenance-capped defence against memory poisoning.
  - *Contradiction Density* (NeurIPS 2026 listing): most memory benchmarks rarely require replacing older information.
- **Inference-time self-consistency.** Wang et al. 2022, arXiv:2203.11171 (id from memory); Universal Self-Consistency, arXiv:2311.17311. [F]
  - ProbOS already uses this pattern in the AD-1121 probe.
- **Knowledge editing ripple effects.** RippleEdits, Cohen et al., arXiv:2307.12976.
  - Weight edits leave related facts inconsistent; an in-context baseline did best. Weight editing is [W]; the in-context baseline is [F].

### 4.3 Shared versus individual belief in multi-agent LLM systems

- **Multi-agent debate.** Du et al., arXiv:2305.14325. It helps sometimes. [F]
- **Debate fails when agents are alike:**
  - *Talk Isn't Always Cheap*, arXiv:2509.05396.
  - *The Cost of Consensus*, arXiv:2605.00914. Similar agents settle on wrong answers, at 2–3× the tokens.
  - Zhu et al., arXiv:2601.19921. Diversity and confidence matter.
  - *Not All Flips Are Conformity*, arXiv:2606.00820.
- **LLM agents conform:**
  - BenchForm, arXiv:2501.13381.
  - Choi et al., arXiv:2506.01332.
  - Baltaji et al., arXiv:2405.03862, on conformity and confabulation in persona groups.
- **Transactive memory and common ground:**
  - CoThinker, arXiv:2506.06843.
  - Multi-Agent Transactive Memory, arXiv:2606.19911.
  - The survey arXiv:2512.13564 frames shared memory as lasting common ground.
- **No LLM work found** that combines shared mental models with per-agent belief stores and keeps dissent on the record. This seems to be open ground, and ProbOS's crew structure is unusually well placed for it.

### 4.4 What transfers to ProbOS's frozen-LLM shell

| Idea | Transfers on a frozen model? | How |
|---|---|---|
| Train the model to answer the same regardless of irrelevant cues (BCT/ACT) | **No** [W] | The shell analogue: re-ask the claim **without** the social context and compare. AD-1121 already does this for referents, "context-free by signature". |
| Coherence as a training signal (ICM, TTRL) | **No** [W] | Use coherence as a **check**, not a reward. Never reward agreement (Watchman rule 5). |
| External belief store plus revision (BeliefBank, TMS, AGM) | **Yes** [F] | A per-agent claims ledger with justifications and supersession. |
| Mark old facts invalid with validity intervals (Zep) | **Yes** [F] | Fits "optimize, never delete": supersede and archive, never erase. |
| NLI-based pairwise consistency (ConCoRD) | **Mostly** [F] | Run an NLI or LLM judge over claim pairs that share a subject. A cheap model suffices. |
| Activation-level truth probes (CCS, "Truth is Universal") | **No** [A] | Open weights only. This is the "looking inside" reason in `project_local_models.md`. |

Weight-level belief consistency becomes possible only on open weights. Per the local-models note, the first use would be a per-agent adapter. That needs a Nature/Culture/Nurture decision first, because a consistency-trained adapter is *nature*: it carries no label and does not reset with nurture. The 2026 misalignment results argue for waiting until the shell-level version has shown what the right anchor is.

---

## 5. Individual versus ship-wide belief

ProbOS already has the layers. What it lacks is a rule for how belief moves between them.

| Layer | ProbOS today | What "consistency" should mean there |
|---|---|---|
| **Individual (nurture)** | Episodes, working memory, the agent's notebook | Internally coherent, with provenance. Hold an open conflict *explicitly* rather than silently picking one side. |
| **Department** | Department-classified records, department channels | Agreement among people who share methods. Department agreement does **not** count as independent (AD-554 counts convergence only across departments for this reason). |
| **Ship (culture-in-the-making)** | Σ commons, KnowledgeStore, trust, standing orders | A claim is ship belief when **independent** agents converge on it from **independent anchors**, and the record does not contradict it. Dissent stays attached. |
| **Generations (culture / nature)** | Ship's Archive (labelled), skills (unlabelled) | Archive keeps the labelled conclusion and its dissent. Only evidence-backed skills become unlabelled nature. |
| **Federation** | `federation.md` | Norms, not facts. Facts cross ships as evidence (AD-1418), never as forced adoption. |

**Principles from ProbOS's own decisions:**

1. **The record outranks the interpreter.** This is AD-1421's principle (#2066). For any figure the system recorded (EventLog, stasis record, trust table), the ship belief *is the record*, and agents' figures are readings of it. The crew reached this on their own when they asked for Tucker as an independent EventLog reader. Observable-state verification (row 8) is the built form, but has only two providers.
2. **Consensus is not truth.** Wrong-convergence detection (AD-583) and the debate and conformity literature agree. Ship belief should require *independence* (different departments and different anchors) and *ground truth where there is any*, not a count of agreeing agents.
3. **Dissent is preserved, never rewarded.**
   - Under the Watchman principle, nobody gains trust for flagging a peer's contradiction. Nobody loses trust for holding a minority view that is later right, either.
   - The "minority report" idea (the Counselor uses direct experience only) generalises: a ship belief carries its dissenters' claims and their sources.
4. **Holding a conflict open is a valid state.**
   - "Duration and my span disagree, cause unknown" is a better belief than either figure alone.
   - The crew's behaviour on 2026-11-29 is the spec: keep both, tag both, exclude from baselines, and ask for the source.
   - An ATMS does this formally: several consistent contexts, none chosen until evidence arrives.
5. **Retraction needs as much grounding as assertion.** This is Forge's norm, 2026-11-28. A correction from authority without a source is a *conflict to resolve*, not a reason to retract. This directly answers the consistency-training failure where the model aligns with the strongest cue.
6. **Diversity is part of independence.** Per the Diversity Dimensions decision and the debate results, agents on the same model with the same context are not independent witnesses. A ship belief corroborated only by same-model agents reading the same thread is the echo AD-583 exists to catch.

---

## 6. Do source labels survive? (checked 2026-12-05)

The human "sleeper effect" (§7, item 3) asks a concrete question: can something an agent was *told* come back later as something it *saw*? I traced `MemorySource` (`types.py:517-523`) and the AD-871 confidence derived from it (`types.py:762-800`).

**Dream consolidation is not the leak.**
- Dream reflections are stored as `REFLECTION` (confidence 0.5), not as direct experience (`cognitive/dreaming.py:3145-3170`, `cognitive/dream_wm_bridge.py:88`).
- A convergence reflection also carries its independence label (`cognitive/dreaming.py:3062-3078`).
- One gap: a reflection does not record the source mix of the episodes it summarises. Today's reflections describe patterns (cluster sizes, who converged), not claims, so the risk is low.

**The leak is at write time, in two places:**

1. **Peer DMs are tagged DIRECT.**
   - An agent's action episode becomes `SECONDHAND` only when another agent triggered it *and* the intent is not `direct_message` (`cognitive/cognitive_agent.py:12863-12878`).
   - So a claim a peer makes in a DM is stored as first-hand observation, with confidence 0.8 instead of 0.5.
   - Who said it does survive in the anchors (`trigger_agent`, `participants`), but the label that drives confidence does not.
   - The root cause is structural. One label per episode cannot separate the event, "Reed told me" (direct), from the content, "what Reed told me" (secondhand). This is the sleeper effect in code.
2. **A missing source defaults to direct.**
   - `source or "direct"` appears at store, serialise and load (`cognitive/episodic.py:4450,4468,4690`; `types.py:798`).
   - Any episode stored without a source, including legacy rows, is recalled as an observation. The default fails toward the most trusted end.

**What is right:**
- Episodes triggered by a peer's Ward Room post are `SECONDHAND`.
- Cross-agent recall is `SECONDHAND` and marked `verified: False` (`cognitive/cognitive_agent.py:12487-12495`, `cognitive/cross_agent_recall.py:183`).
- A thread author's own episode is `DIRECT`, which is correct.
- Not checked: whether reading Ship's Records tags episodes `SHIP_RECORDS`. The enum comment still says "future".

**Small fixes, independent of the larger mechanisms:**
- Tag a peer DM's content as secondhand, while keeping the conversation event direct.
- Make an unknown source default to `agent_inference` (0.5), not `observation`.

The claims ledger (rank 3) would remove the root cause by giving each claim its own source.

---

## 7. What human belief research adds

These come from the study of how people hold, defend and share beliefs. Each is mapped to ProbOS. Citations are standard works, given from knowledge and not re-fetched for this note.

1. **Core and periphery.**
   - Quine and Ullian, *The Web of Belief* (1970), and Rokeach, *The Open and Closed Mind* (1960), both describe beliefs that differ in how central they are. Peripheral beliefs revise easily. Central ones (identity, values) resist revision and pull others along when they change.
   - ProbOS treats a figure, a norm and a self-belief alike.
   - Revision should be cheap at the periphery (figures, system state) and deliberate at the core (standing orders, identity, character), with the Counselor involved at the core.
2. **Dissonance is reduced by explaining away, not only by updating.**
   - Festinger, *A Theory of Cognitive Dissonance* (1957).
   - The LLM version is confabulation: a fluent reason that makes the conflict disappear. Chapel's invented system bug after a game loss (case study, 2026-04-08) is an example.
   - Detection that hands the agent a conflict should also ask for the *source*, not just a reconciliation. Otherwise it invites rationalisation.
3. **Source is forgotten before content (the sleeper effect).**
   - Johnson, Hashtroudi and Lindsay, "Source Monitoring" (1993); Kumkale and Albarracín's meta-analysis of the sleeper effect (2004).
   - In ProbOS this happens at write time, not in dreams (§6).
4. **Recall rewrites memory.**
   - Nader, Schafe and LeDoux (2000) on reconsolidation.
   - ProbOS's reconsolidation is off by default (AD-979e). If it is enabled, keep the original content hash-pinned (AD-541e already hashes episodes), so drift through recall can be seen.
5. **Beliefs outlive their evidence.**
   - Ross, Lepper and Hubbard (1975): people kept beliefs after being told the evidence was fabricated.
   - In ProbOS terms: BF-1018's archived episodes, and the wrong correction posted in the Captain's name.
   - Dependency links (rank 3, "TMS-lite") are the direct fix. This is the strongest single argument for the ledger.
6. **Rate the source and the claim separately.**
   - The Admiralty (NATO) grading system scores source reliability A–F and information credibility 1–6 independently. A reliable source can pass on a doubtful claim.
   - ProbOS's trust is one number per agent, and it measures task outcomes, not reliability on a given subject.
7. **Keep competing hypotheses open.**
   - Heuer, *Psychology of Intelligence Analysis* (1999), Analysis of Competing Hypotheses: list every explanation and rank them by the evidence *against* each.
   - This generalises the open-conflict state (rank 2) from two figures to several explanations.
8. **Groups discuss what they already share** (hidden profiles).
   - Stasser and Titus (1985): groups spend their time on information everyone holds and under-use what only one member knows.
   - A ship-belief rule built only on agreement would systematically lose what one agent alone knows. See §8.
9. **Reasoning is for arguing, and groups correct individuals.**
   - Mercier and Sperber, *The Enigma of Reason* (2017): individuals reason with a bias toward their own view, while groups with real disagreement evaluate arguments well.
   - The value of a crew is its disagreement, *if* it is real. That makes model diversity and independent anchors central, not optional.
10. **Epistemic vigilance.**
    - Sperber et al. (2010): people trust testimony while checking both the source's competence and the message's coherence with what they know.
    - This is the crew's norm, "a correction needs the same grounding as the original claim", in its general form.
11. **Belief lives in the system, not only in heads.**
    - Hutchins, *Cognition in the Wild* (1995), a study of navigation aboard a US Navy ship. What the ship knows is spread across charts, logs, instruments, procedures and crew.
    - ProbOS is built this way: the EventLog is the chart, agents are the plotters, and "ask the record" is how navigation teams settle a fix.
12. **Logs are corrected, never erased.**
    - Navy deck-log practice: a single line through the error, initialled, with the correction beside it.
    - This is "supersede, never delete", and a framing the crew would recognise.
13. **Challenge in a hierarchy.**
    - Crew Resource Management in aviation uses challenge-and-response and the two-challenge rule. If a concern raised twice is not answered, the junior member may act.
    - The 2026-11-28 retractions were an authority-gradient failure, the classic cockpit failure mode.
14. **Norms can conflict with each other.**
    - Conflicts of value need deliberation, not a truth check.
    - Ezri's "silence is professionalism" case was standing orders conflicting with each other. Nothing checks standing orders for internal consistency.

---

## 8. Groupthink: should we worry?

**Short answer:** yes, moderately, but for different reasons than in human teams. Janis (*Victims of Groupthink*, 1972) named these antecedents:
- cohesion;
- insulation;
- directive leadership;
- homogeneity;
- stress;
- no method for weighing alternatives.

In ProbOS the risk comes mostly from homogeneity and authority, not cohesion. Detection is good. Prevention, at the moment people deliberate, is weak.

**Exposure, ranked:**

1. **Homogeneous minds.**
   - All text tiers ran one model as of the local-models note (2026-10-16).
   - Same-model agents share priors and blind spots, so their agreement is weak evidence. The debate literature shows similar agents converging on wrong answers (*The Cost of Consensus*, arXiv:2605.00914; Zhu et al., arXiv:2601.19921).
   - This is the largest factor, and it is invisible in the transcripts.
2. **Sequential posting into a shared thread.**
   - Later posters read earlier ones before writing, which is the setting for information cascades (Bikhchandani, Hirshleifer and Welch, 1992) and anchoring on the first post.
3. **The authority gradient.**
   - Five crew retracted correct figures when an unsourced correction appeared in the Captain's name (2026-11-28).
   - Janis's "directive leadership" applies, and is amplified because LLMs are trained toward deference (BenchForm, arXiv:2501.13381; Choi et al., arXiv:2506.01332).
4. **Self-censorship encoded in prompts.**
   - The "silence is professionalism" wording is a groupthink symptom built in. Ezri challenged it, which led to AD-1392.
5. **Structural echo loops:**
   - Cross-agent recall escalates to the single most-associated Hebbian peer (`cognitive/cross_agent_recall.py`, module docstring). Use strengthens that link, so an agent tends to consult the same colleague every time.
   - The AD-915 chat facilitator ends an exchange when it converges (`docs/development/roadmap.md:651`), so agreement itself closes the deliberation.
   - Emergent moderation by high-trust agents (memory note: emergent leadership) is valuable, but is the slot Janis calls "mindguard" if it ever filters dissent.
6. **Insulation.**
   - The crew mostly reads the crew. Outside input arrives through the Captain, tools and the web.

**Not found:** a path where agreeing with peers raises crew trust. Dream trust consolidation scores episode outcomes (`cognitive/dreaming.py:2725-2770`). The quorum engine is for redundant system agent pools, not crew beliefs. Keep it that way (Watchman rule 5).

**Counterweights already present:**
- Wrong-convergence detection with an independence score (AD-583).
- Cascade-confabulation detection (AD-567f).
- The cross-department requirement in AD-554.
- An independent crew verifier (AD-860).
- The context-free probe (AD-1121).
- A different-family verifier (AD-1327).
- The Counselor.
- Watchman rules 2 and 3 (watchers differ and rotate).

The crew also *invented* textbook anti-groupthink practice unprompted: pre-registration, independent readers, recusal, and refusing to call either figure canonical. Lyra rejected a tolerance because it "fit the bug". The counter-case is the Chapel echo chamber of 2026-04-08, where Medical amplified a fabricated claim.

**Mitigations, mostly cheap.** Most are Janis's own remedies mapped to ProbOS:

- **a. Independent first, then share.** For questions that matter (figures, diagnoses, designs), each agent writes its answer before reading the thread. This is the Delphi and nominal-group technique. The crew's pre-registration is the same idea. It could be a Ward Room thread mode with a blind first round.
- **b. The Captain speaks last, or marks a view as "not a ruling".** This is Janis's "leader withholds preference". Any post in the Captain's name that corrects a figure carries its source.
- **c. Protect real dissent rather than appointing devil's advocates.** Nemeth et al. (2001) found assigned devil's advocates less effective than authentic dissent. Keep minority claims attached to ship beliefs (§5), and never reward or penalise dissent (Watchman rule 5). If a red-team role is used, rotate it and don't score it.
- **d. Weight corroboration by real independence:**
  - a different department;
  - different anchors;
  - and, once crew run mixed models, a different model family.

  This ties diversity of minds (Diversity Dimensions decision) to the local-models plan.
- **e. Don't end deliberation on agreement alone.** Before AD-915 closes a converged exchange, require the AD-583 independence check, or one explicit "evidence against?" turn.
- **f. Sample beyond the top-1 peer** in cross-agent recall now and then, so an agent's colleague-of-record does not become its only witness.
- **g. Measure it.** Track:
  - dissent rate per thread;
  - time to first agreement;
  - retraction without a source;
  - the spread of opinions in the first round against the last.

  Also run a **hidden-profile probe**: seed a unique fact with one agent and see whether the ship's conclusion uses it. These fit AD-557 (synergy), AD-566e (collective tests) and the Ship Trial the Captain already asked for (bare model against ProbOS).

**Watch the opposite failure too.** Enforced disagreement breeds polarisation and noise. BF-1017's repeated alerts are a small example. The goal is *independent evidence*, not disagreement for its own sake.

---

## 9. Open ground

These are areas where, in this search, no outside work was found that fits ProbOS's setting. Absence from a web search is not proof that nobody has done them, so keep any novelty claim narrow.

1. **Belief under a lasting internal hierarchy.**
   - Consistency training resists sycophancy toward a *user*.
   - Nothing found addresses authority cues *inside* a crew with ranks and a Captain, where deference is usually right and occasionally fatal.
   - CRM is the human prior art.
2. **An unresolved conflict as a valid belief.**
   - Agent memory systems resolve conflicts, usually newest-wins (Mem0 update/delete, Zep invalidation).
   - In BF-1033's case the newer claim was the wrong one.
   - First-class "open, pending source" beliefs, as in an ATMS, are rare in agent memory.
3. **Who may revise an agent's beliefs.**
   - Memory systems rewrite memories freely.
   - With identity, the Westworld principle and the Watchman principle, a rule suggests itself:
     - others may *flag* a conflict;
     - the record may *settle* a fact;
     - only the agent revises its own beliefs, and every revision is logged.
   - Not found stated elsewhere.
4. **Agents inside a verifiable world.**
   - Most agents have no authoritative record of their own environment. ProbOS's hash-chained EventLog and deterministic-ship work make "ask the record" available for a large class of beliefs.
   - That shifts the problem from model consistency to how well agents read the record.
5. **Beliefs across gaps in existence.**
   - Stasis means staleness should be measured in active time, not wall time (BF-1018).
   - Agent-memory staleness work (STALE, BeliefShift) assumes continuous operation.
6. **Generational transfer with dissent attached.**
   - Passing knowledge on as labelled culture, with its minority reports and a re-test at each reset, is close to how science handles inherited claims.
   - Not found for agent societies.
7. **Model diversity as measured independence.**
   - Weighting corroboration by real independence of mind and evidence, rather than counting votes.
   - The debate literature diagnoses the problem but does not build this into a shared-belief rule.
8. **Groupthink detection with the remedy at the point of deliberation.**
   - Agent work measures conformity after the fact.
   - Blind first rounds, the leader speaking last and hidden-profile probes, applied to a standing crew, were not found.

---

## 10. Gaps

1. **G1. No claim unit.** Beliefs are text inside episodes and documents, so consistency is approximated by Jaccard similarity. A paraphrase defeats the 0.85 threshold, and "N episodes" against "M episodes" scores as similar text.
2. **G2. Detection rarely reaches the agent.** Rows 1–3 log only. The agent-facing verification tool (row 7), record confidence updates (row 4) and episode `mark_contradicted` (row 14a) have no callers.
3. **G3. No revision.** Nothing supersedes, down-weights or invalidates a belief when a contradiction is found. BF-148's AGM `superseded_by` was scoped and never built.
4. **G4. No "open conflict" state.** The only representations are an alert (which re-fires, BF-1017) or nothing. An agent cannot write "I hold X and Y conflicts, pending source Z" in a form the system recognises and leaves alone.
5. **G5. Justifications are not linked.** When a source is shown wrong (for example the wrong correction posted in the Captain's name, or BF-1018's decayed episodes), nothing finds the beliefs derived from it.
6. **G6. Ship-belief rule.** Nothing defines when a claim graduates from individual to ship belief. Σ publishing is gated by department and rate, not by independence or ground truth.
7. **G7. Authority-cue resistance is unbuilt.** The crew retracted correct figures on an unsourced authoritative correction. Forge's and Ezri's norm lives only in their memory and in AD-1372's issue.
8. **G8. Few ground-truth providers.** Observable-state verification covers recreation and trust only. Stasis duration, episode counts and drill state are not providers, though the crew asked exactly those questions.
9. **G9. Source labels leak at write time.** Peer DMs are stored as direct observation, and a missing source defaults to direct (§6).
10. **G10. Groupthink is detected after the fact, not prevented during deliberation.** There is no blind first round. Convergence ends a chat. Cross-agent recall always consults the same peer. Nothing measures whether knowledge only one agent holds reaches the ship's conclusion (§8).
11. **G11. No core/periphery distinction.** A figure, a norm and a self-belief revise the same way, and nothing checks standing orders for consistency with each other (§7, items 1 and 14).

---

## 11. Candidate mechanisms, ranked

The ranking weighs value against cost and fit with the LLM-independence and cognitive-over-infrastructure principles. Costs are rough: S is about one slice, M is 2–3 slices, and L is an epic.

### Rank 1: Wire what exists (S)

1. Give the deferred verification tool (`get_verification_context`, row 7) a caller as an agent tool: "check whether this claim is corroborated, and by whom, independently".
2. Call `contradict_entry` / `confirm_entry` (row 4) from the divergence and observable-state results.
3. Fix BF-1017 so one unchanged disagreement raises one advisory. The fix is already filed.

Cost: small, because the code exists. Risk: a confidence penalty from a heuristic divergence could down-weight a correct minority view. Make it *shadow-first*: record the change, and act on it only after a trial.

### Rank 2: Open-conflict state in working memory (S–M)

When an agent meets a figure that contradicts its own sourced belief, it writes a working-memory entry: *claim A (source a), claim B (source b), status open, what would settle it*. While the entry is open:
- the agent is shown it each cycle;
- the system does not re-alert on it (this ends BF-1017's loop by cognition rather than by cooldown);
- retraction is allowed only by citing a source.

This is the BF-239 pattern: the agent knows it is already handling the conflict. It encodes Forge's and Ezri's norm as structure rather than hoping the model reproduces it, which is the LLM-independence principle. It works on any model. It builds on `AgentWorkingMemory` (`cognitive/agent_working_memory.py:287`).

### Rank 3: Per-agent claims ledger with justifications (M)

A small structured store per agent. Each entry holds:
- subject and predicate (`stasis.duration`, `episode_count@pre-stasis`);
- value;
- source (`MemorySource` plus the referenced episode, record or event id);
- confidence;
- `valid_from` and `superseded_by`;
- `depends_on`.

Claims are extracted at notebook write or at a dream step. This is a cheap-model task, and the agent can also author claims directly.

What it enables:
- Consistency checking compares claims with the same subject. That is exact and cheap, with no Jaccard.
- When a source is invalidated, the `depends_on` links mark every derived claim *in question*. This is TMS-lite, which closes G5.
- Supersession archives the old claim, never deletes it (Memory: Optimize, Never Delete), and implements BF-148's AGM P1.

Prior art: BeliefBank and Zep. Cost: medium. Extraction quality is the risk, so start with numeric and system-state claims, where the crew's real conflicts were.

### Rank 4: More ground-truth providers, and "ask the record" (S each)

Add `StateProvider`s (`cognitive/observable_state.py:32`) for the facts the crew actually argue about:
- stasis records (Duration, Shutdown, Resume);
- per-agent episode counts (live plus archived);
- drill state;
- trust history.

Where a claim has a provider, the ledger resolves it against the record, not by vote. This is AD-1421 extended from "why did I act" to "what is the figure". It is cheap and high value.

### Rank 5: Ship-belief graduation rule (M)

Define when a claim becomes ship belief. It must be:
- corroborated by agents from at least two departments with **independent anchors**, using AD-583's independence score;
- not contradicted by a provider (rank 4);
- published with its dissent attached.

Ship belief is then a *view* over individual ledgers plus records, not a separate store anyone can write. Recompute it, don't edit it. That keeps the Watchman property that no agent owns the ship's beliefs. The Archive takes graduated claims with their dissent at a generation reset.

### Rank 6: Context-free consistency probe for authority cues (M)

The shell analogue of BCT. Before an agent retracts a sourced claim because of a correction, re-ask the question *without* the correction's social framing: who said it, and the rank or "Captain" label. Compare the two answers. If they differ and the correction has no source, keep the open conflict (rank 2) rather than retracting.

AD-1121 already proves the "context-free by signature" pattern. Measure it in a Ship Trial against the 2026-11-28 retraction scenario (the bare-model test the Captain asked for).

### Rank 7: Weight-level consistency training (L, deferred)

BCT, ICM or a coherence loss on a per-agent or fleet adapter. It needs open weights (`project_local_models.md`, reason 1) and a Nature/Culture/Nurture decision. Do it only after ranks 2–5 show what the right anchor is: the record, not the majority and not authority. The 2026 entrenchment and "Knowingly Wrong" results are the reason to wait.

Activation probes (CCS) would come with open weights too, under the "looking inside" reason. They could check whether an agent's stated belief matches its internal truth direction. That is research-grade, and relevant to the indicator audit's HOT-2/HOT-3 rows.

### What not to do

- **Don't reward consistency or agreement.** It produces the sycophancy and conformity the literature measures. It also breaks Watchman rule 5.
- **Don't resolve conflicts by majority vote among same-model agents.** See *The Cost of Consensus* and TTRL's lock-in.
- **Don't delete the loser of a conflict.** Supersede and archive it. The minority view has been right before: the crew's figures were correct when the "correction" was not.
- **Don't build another alert path first.** Ranks 1–2 make existing detection useful before adding detection.

---

## 12. Links to existing work

- **AD-1421 (#2066), ask the record, not the interpreter:** rank 4 generalises it.
- **AD-1409 (#2013), prediction-outcome ledger:** the claims ledger (rank 3) is its sibling. AD-1409 scores *predictions* against outcomes; the claims ledger tracks *assertions* against records and peers. They could share calibration, so confidence comes from track record and not self-report, as the indicator audit's HOT-3 change proposes.
- **BF-1017 (#1909):** rank 1 fixes the symptom; rank 2 removes the cause.
- **BF-1033 (#1981):** this is the worked example; the crew's handling is the spec for rank 2.
- **AD-1372 (#1901), etiquette and duty trial:** a natural home for the authority-cue Ship Trial (rank 6).
- **AD-583 / AD-567f:** they supply the independence scoring that rank 5 needs.
- **AD-1340 / Memory: Optimize, Never Delete:** supersession is archive, not erase.
- **Nature, Culture, Nurture:** individual ledgers are nurture. Graduated claims with dissent become culture (Archive). Rank 7 would be nature.
