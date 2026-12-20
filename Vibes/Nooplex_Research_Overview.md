# The Noöplex

## A planetary cognitive ecosystem for emergent general intelligence

**Sean Galliher** · Research Overview · 19 December 2026

[Complete second edition](Nooplex_Second_Edition.md) · [Download the overview](https://enterthenooplex.com/Nooplex-Research-Overview.pdf)

First published February 2026 · [First edition, including the December clarification](Nooplex_Final.md) · [Interactive introduction](https://enterthenooplex.com/) · [Seven essays](https://enterthenooplex.com/#series)

> I can tell you why a test failed without giving you a transcript of the conversation that helped me figure it out. You can challenge my explanation, repeat the test and discover something I missed.
>
> What would it take for AI agents to work with us that way?

### Abstract

The Noöplex is a proposed federation of communities in which people and AI agents produce, test and revise knowledge together. Its unit cell is a **cognitive mesh**. Each agent holds a distinct shard of memory. Within limits set by people and institutions, it chooses which experiences to share, with whom and for what purpose. A mesh can publish a finding independently of the memories that led to it. Another mesh can challenge that finding without surrendering its own records or accepting the first mesh’s authority.

Building ProbOS has sharpened the research question. **Can independent human–AI teams learn more from each other while disclosing less of their underlying experience?** I propose a four-condition experiment that measures the value of shared findings separately from the value of selective access to memories. A second experiment follows corrections through a federation after another team has acted. The measurable outcomes are reproducible work, authorized disclosure, recovery from error and the cost of coordination.

The larger hypothesis is that a civilization organized this way could develop general capabilities beyond those of its constituents. The evidence today supports a narrower claim. ProbOS implements an alpha cognitive mesh and an experimental transport between instances. Planetary cognition, general intelligence and machine consciousness remain open questions.

### What changed since February

The first edition asked how a planetary intelligence could be organized. This edition asks what we would have to observe to believe it was learning. It preserves the four layers and five capability goals, revises the account of memory and authority, and replaces the first edition’s correlation-based test for emergence. It introduces an implementation record, a correction protocol, a cost model and a pilot that can favor a simpler alternative.

The architecture is a proposal. The engineering evidence in §3 is dated. The sensor case, protocols, experimental thresholds and numerical examples are illustrative. No new benchmark results are reported here. The first edition retains its own numbering and historical references.

[1 · Origins](#1-from-the-noosphere-to-the-noöplex) · [2 · Memory](#2-what-a-mesh-remembers) · [3 · ProbOS](#3-what-building-probos-taught-us) · [4 · Architecture](#4-four-layers-of-cooperation) · [5 · Federation](#5-how-a-finding-travels) · [6 · Trust](#6-how-a-federation-changes-its-mind) · [7 · Emergence](#7-what-would-count-as-emergence) · [8 · Experiments](#8-a-research-program-that-can-fail) · [9 · Scale](#9-the-cost-of-a-planetary-network) · [10 · Civilization](#10-a-civilization-of-participants)

## 1. From the noosphere to the Noöplex

Two children build a sandcastle. One knows how to raise tall towers. The other remembers what the incoming tide did to a castle last summer and digs a moat. Together they build something that survives the next wave.

The builder never acquires the other child’s memory of last summer. The lesson crosses the gap. So does something just as important. After the wave passes, both children can inspect what happened and decide what to do differently.

### A planetary history of ideas

In the 1920s, conversations in Paris around Vladimir Vernadsky’s work on the biosphere helped shape the idea of a **noosphere**. Édouard Le Roy brought the term into print in 1927. Pierre Teilhard de Chardin and Vernadsky developed different accounts of what the emergence of thought meant for Earth. One tradition emphasized convergence of minds. Another emphasized the material force of human activity on the planet. Their differences matter. A network that changes the world need not produce a single worldview. [Hamilton and Grinevald, historical account, pp. 7–8](https://wp.unil.ch/geoblog/files/2013/06/Hamilton-Grinevald2015.pdf#page=7).

Language, scientific institutions, libraries and the internet let a community accumulate knowledge over durations far longer than a human life. A researcher in one country can discover an error in a result published elsewhere decades earlier. The internet carries the message. Communities decide whether the correction deserves to change a textbook, a design or a decision.

The next step I am proposing is to include artificial agents in that cycle as continuing participants. An agent might detect a pattern, offer an explanation, ask another team for a counterexample and keep track of which decisions depend on the answer. A person might recognize that the question itself is wrong. Both contributions can change the course of the work.

When I say **“brains are brains,”** I mean that a good objection deserves a hearing regardless of who raises it. A machine-generated claim should face scrutiny. A human-authored claim should too. This principle of participation leaves differences in experience, power, legal responsibility and consciousness very much in view.

### Where the proposal fits

Distributed cognition gives us a way to study a task across people, tools and records. Coordination theory directs attention to the dependencies among their actions. The Noöplex adds a question about institutions. What happens when persistent agents work across organizations that can refuse one another’s requests, disagree about meanings and withdraw from the arrangement? [Hollan, Hutchins and Kirsh](https://doi.org/10.1145/353485.353487) and [Malone and Crowston](https://doi.org/10.1145/174666.174668).

Federated learning offers an instructive precedent. In one glioblastoma study, investigators used data from 71 sites on six continents to train a tumor-boundary model through numerical updates while source scans remained at the participating sites. That is a real achievement with a specific shared objective. The Noöplex asks how independent communities could also exchange questions, evidence, claims, disagreements and corrections, even when they run different models and pursue different goals. [McMahan et al.](https://proceedings.mlr.press/v54/mcmahan17a.html) and [Pati et al.](https://pubmed.ncbi.nlm.nih.gov/36470898/).

Recent agent research makes the hypothesis more demanding. Work on privacy-aware memory already addresses distinctions between private and shared information. Experiments with agent orchestration find that task structure matters, especially when each step depends tightly on the previous one. Studies of failures identify problems with task specification, alignment between agents and verification. A serious test must give the single-agent alternative strong tools, measure coordination costs and include tasks where adding agents may hurt. [AIM and MUMBench](https://arxiv.org/abs/2609.12320), [Kim et al.](https://arxiv.org/abs/2512.08296) and [Cemri et al.](https://arxiv.org/abs/2503.13657).

The contribution I want to test is the whole loop. A finding leaves one community, changes work in another, comes back narrower or stronger, and reaches the people who relied on the earlier version.

## 2. What a mesh remembers

### A conversation, a reading and a finding

Imagine a technician telling a maintenance agent that a sensor ran hot during a failed test. The conversation also includes an unrelated personnel matter. In a different part of the lab, a diagnostic agent has a record of the test failure. It asks what the technician observed.

The maintenance agent declines a request for the transcript. It offers the temperature reading, with the time window and instrument model, to the diagnostic agent alone. The two agents notice an association. The lab team repeats the test at different temperatures against a calibrated reference. In this example, the measurement drifts when the sensor warms. The team can explain what it observed, how it tested the effect and where uncertainty remains. The conversation stays with its holder.

![Agent A keeps a private conversation. Agent B receives a selected measurement. Both contribute to a separately reviewed team finding.](nooplex-2/01-memory.svg)

*Figure 1. The same finding can be available to a larger audience than the evidence used to derive it. The finding itself still needs a disclosure review.*

| Object | What it records | Who can use it |
|---|---|---|
| Episode | The holder’s account of an experience, including context and uncertainty | The holder under local policy |
| Grant | A decision allowing a particular recipient to use selected material for a purpose and time | The named recipient, within the grant |
| Claim | A proposition with scope, method, evidence, authorship and version | The audience authorized for this claim |
| Decision | What someone did, under whose authority, relying on which claim versions | The people or systems responsible for review and recovery |

A claim may be a hypothesis, a disputed result or a finding supported by independent tests. **Shared knowledge** is the body of claims, methods and corrections a community maintains for reuse. Entry into that body does not confer truth. Readers must be able to see the standing of each claim.

### Shared memory is sharded

Sharding specifies how memory is divided. Authorization specifies what another participant may access. Disclosure is the holder’s decision to exercise that permission. A shared database could implement all three badly. Separate databases could also leak information through a common search index.

For continuity with the first edition, write a cognitive mesh as **M = ⟨A, Σ, K, E, Φ, Ω, Ψ⟩**.

- **A** contains the agents and their assigned roles. Human participants can contribute directly, govern the mesh and challenge its decisions through the interface described in §4.
- **Σ** contains agent-held memory shards and explicit grants. An agent’s effective view depends on its identity, task, authorization and time.
- **K** contains versioned claims and their relationships, including support, contradiction and dependence.
- **E** records permitted events. A record that a request was refused can itself be sensitive.
- **Φ** supplies vocabulary, units and interpretation rules. Two teams can share a word while measuring different things.
- **Ω** defines how work is offered, accepted, reviewed and stopped.
- **Ψ** is a fallible account of the mesh’s own competence, limitations, reliability and current capacity.

For a particular purpose and time, an agent may retrieve its permitted local episodes plus the specific views other holders have granted it. A query for knowledge separately returns the claims that agent is entitled to use. Search ranks eligible material. It must never manufacture eligibility by finding a very close match.

The design permits a holder to answer a question without exposing a memory, to offer an excerpt, to request clarification or to decline. A mesh can constrain those choices. No grant overrides an applicable restriction imposed by a contributor or institution. No recipient acquires an automatic right to forward what it received.

## 3. What building ProbOS taught us

ProbOS is the **unit cell** in this account. A single deployment lets us examine what one governed community of agents can do. A person, company, university or city could operate a vessel. A scientist can belong to several communities without giving any one of them the power to administer the others.

The following observations come from the [ProbOS source snapshot of 19 December 2026](https://github.com/seangalliher/ProbOS/tree/9a4848db4c03748c224e47fd09c7df99697b6253), its tests and engineering records. I distinguish a mechanism in the code, a bounded demonstration, a supported deployment and a research result. This edition reports no new live model trials.

### The store with “knowledge” in its name was the wrong place to look

A system can remember its state perfectly and forget what its people learned. ProbOS had a KnowledgeStore that persisted operational data such as trust scores, routing weights and agent source code. An agent could finish an investigation without leaving a useful account of its conclusion for the next shift.

The corrective design was **Ship’s Records**. Agent notebooks preserve observations and analysis. Duty logs record work. The Captain’s Log gives a person a place to record judgment and decisions. Discussion in the Ward Room and subsequent consolidation can connect records that began separately. The [knowledge architecture](../docs/architecture/knowledge.md) and [memory design](../docs/architecture/memory.md#nooplex-paper-alignment) describe this change.

The useful test is surprisingly ordinary. If the agent that did the work is unavailable tomorrow, can somebody else find the conclusion, explain its limits and tell who can correct it? Restoring a process from disk cannot answer that question.

### A repeated observation can be a single voice

Read-before-write checks and [notebook deduplication tests](../tests/test_ad550_notebook_dedup.py) address repetition. An even subtler problem appears when different agents produce different prose from the same source. A cluster of similar notebook entries can mean independent discovery, a common prompt, a shared model bias or one copied observation.

This led to a design requirement for the federation. Keep the history of the evidence alongside the history of the messages. A hundred relays of one reading still count as one observation. When independence cannot be established, record it as unknown.

### Scheduling and reasoning need different boundaries

A crew needs a reliable answer to “Did this task already run?” It also benefits when specialists can choose how to investigate a problem. In ProbOS, a service can manage durable task admission, ordering and recovery while agents retain room to select work and reason concurrently. The [hybrid coordination decision and its documentation test](../tests/test_ad1231_hybrid_coordination_principle.py) record why the earlier prohibition on a central scheduler was too broad.

A scheduler may prevent two crews from booking the same instrument. The scheduler should not get to decide that two inconsistent measurements agree. The first question requires a reliable ordering of actions. The second calls for evidence and judgment.

### Teaching a crew member made the distinction tangible

Consider a violin lesson with Ezri. The Captain plays a short phrase. Ezri listens, plays it back, hears a correction and tries again. The [lesson design](../docs/architecture/lessons.md) separates the recording, the measured timing and pitch differences, and the crew member’s qualification. The Captain can remove an audio file. The measurements and lesson metadata remain.

That distinction changes how I think about memory. Removing the recording does not remove the fact that a lesson happened. A future crew might benefit from a teaching method without ever hearing the Captain’s performance. Sharing that method would require a separate decision. Even the measurements deserve review before release. Reproducing pitches more accurately on one attempt would also be a poor basis for declaring that a crew member had learned musicianship. Retention and transfer need their own tests.

### What crossed a real boundary

The September [readiness assessment](../docs/development/nooplex-readiness.md#current-assessment) listed authenticated two-node admission as open. The [October closure record for the implementation program](https://github.com/seangalliher/ProbOS/issues/1140) and the [two-process test](../tests/test_ad1198_cluster_gate.py) supply later evidence. Two separately started processes use isolated state and real local sockets. In the hardened configuration they pin peer keys and require signed envelopes. The test uses mock model clients. The [federation settings](../docs/architecture/federation.md#keys-signed-envelopes-and-peer-admission) are opt-in.

A smaller engineering lesson matters just as much. In an earlier exchange path, a policy denial and a request that attracted no answer could both produce an empty list. The [regression tests for peer-visible refusals](../tests/test_ad1276_federation_denial_reaches_the_peer.py) distinguish a refusal, an empty result and a transport failure. A researcher who mistakes “we cannot tell you” for “we found nothing” can draw the wrong conclusion even if every message arrives intact.

The two-node demonstration provides evidence about the sending vessel’s identity and how the receiving system treats its message. It tells us nothing about whether the sensor was calibrated. Nor does it establish reliable operation across unrelated institutions, their networks and their conflicting rules.

![Four evidence levels, from an alpha local mesh and bounded two-process transport to a proposed knowledge pilot and untested emergence.](nooplex-2/02-evidence.svg)

*Figure 2. Evidence available at this revision. The formal readiness program sets a higher bar than the existence of code or a passing component test.*

| [Readiness tier](../docs/development/nooplex-readiness.md#readiness-tiers) | Evidence boundary | What to establish next |
|---|---|---|
| A · One dependable mesh | Alpha software, local records and per-agent episodic shards | Demonstrate reliable operation, recovery and use of authored knowledge across real workloads. |
| B · Secure cooperation | Bounded authenticated transport tests with explicit configuration | Exercise policy disagreement, service levels, recovery and operator control across independent deployments. |
| C · Core Fabric | Local foundations and a [proposed reuse pilot](https://github.com/seangalliher/ProbOS/issues/1356) | Follow a human claim to a peer, back through a correction and through [independent exit](https://github.com/seangalliher/ProbOS/issues/1357). |
| D · Emergence | A [directional ablation harness](../tests/ablation/test_sigma_ablation.py) with 12 live-mode goals | Collect independently scored, matched, longitudinal evidence. |

The harness is a useful safeguard against wishful interpretation. Its [two-pair structural report](../tests/ablation/baselines/sigma_off_smoke-v1_sigma-ablation-v1_20260726.report.txt) exercises the comparison machinery with scripted outputs. Its scores cannot estimate the benefit of sharing. Neither the harness nor the transport test establishes that every proposed disclosure control in this paper is enforced today.

## 4. Four layers of cooperation

The original architecture separates four responsibilities. Each has an observable failure mode, and each must work when a colleague says no.

![People define goals and review work. Local meshes reason and hold memory. The Core Fabric connects them through shared conventions. Infrastructure supplies storage, identity and transport.](nooplex-2/03-layers.svg)

*Figure 3. Four responsibilities can live in different organizations. A shared convention does not require a common operator.*

### 4.1 Human and organizational interface

A goal needs an accountable sponsor, purpose, budget, permitted actions, review conditions and an expiry. A technician can contribute a firsthand observation. A domain expert can dispute a conclusion. The person responsible for deployment can stop a proposed action. These roles may belong to different people.

The interface should answer four questions before asking for approval. What changed? Which evidence supports it? Who disagrees or could not be consulted? What happens if I decline? An approval should attach to a particular proposal and expire if its premises change.

### 4.2 Cognitive mesh

Local agents observe, reason, keep records and coordinate through the structures in §2. A research specialist might examine prior trials while an engineering specialist checks the sensor specification. A human decides whether the conditions of the two tests are comparable. A dissenting result remains discoverable.

The mesh needs short-lived working context, durable agent memory, authored records and recoverable operational state. Each deserves its own retention and visibility rules. Consolidation should preserve provenance and respect the original purpose. A summary can expose a sensitive fact even when it contains none of the original words.

### 4.3 Core Fabric

Write the proposed federation as **N = ⟨ℳ, Γ, Λ, Π, ℐ, ℋ⟩**. Here ℳ is the participating set of meshes. ℐ and ℋ denote the infrastructure and human interfaces. Three other functions let members work across institutional boundaries.

**Γ · Shared meaning.** Publish versioned schemas and explicit mappings. Two devices can both report “temperature” while one measures ambient air and the other the sensor housing. Converting degrees will not reconcile different measurands. A peer must be able to return *incompatible*, identify the mismatch and request clarification. Embedding similarity can suggest a mapping for review.

**Λ · Knowledge of capabilities.** A model of models estimates which peer has relevant competence, current capacity and experience with this task. Estimates have dates, uncertainty and evidence. A coordinating service may recommend a plan or ask for help. A peer can decline. Report partial coverage when it does.

**Π · Governance.** At each boundary, authenticate the participants, reconcile applicable rules, minimize what leaves and record the permitted evidence of the decision. A recipient can impose stricter terms. If the parties cannot agree on essential protections, defer the exchange. A model’s confidence cannot waive a restriction.

The global knowledge fabric is the collection of compatible, authorized views and the protocols for querying them. A federation can maintain indexes and mirrors. It must say which sources they cover, when they were refreshed and what they omit. A missing answer may mean no evidence, no permission, no compatible schema or a disconnected partner.

### 4.4 Infrastructure

Independent operators need durable local storage, identity and key management, authenticated transport, bounded retry, metering and recovery. Each consequential request needs a stable identifier. A retry after a lost acknowledgment must not repeat an irreversible action. An operator must be able to distinguish a rejected request from an unknown outcome.

A **ship** is a logical vessel for a crew under one owner’s authority. Ships can federate directly. A **starbase** is an optional, proposed meeting place where crews from different vessels could exchange ideas, offer services or work on a joint mission. An operator might host such a meeting without acquiring the crews’ memories. [ProbOS starbase design proposal](https://github.com/seangalliher/ProbOS/issues/1980).

## 5. How a finding travels

### A finding needs an address for corrections

In the lab example, suppose the first team publishes “Heat causes this family of sensors to read high.” A second laboratory repeats the test and finds that the effect occurs only with a particular firmware version. Both groups have useful evidence. A single confidence score would obscure what they learned.

![The originating mesh refuses a transcript, grants one reading locally, publishes a claim and receives a narrower result from a second mesh.](nooplex-2/04-correction.svg)

*Figure 4. Access to a memory stops at the named recipient. The independently reviewed finding travels farther. The correction comes back.*

The following is a proposed exchange record for the revised claim. All identifiers and readings are illustrative. It is not a current ProbOS API.

```json
{
  "claim": "lab-a/S17/drift",
  "version": 2,
  "supersedes": "lab-a/S17/drift@1",
  "statement": "A positive bias was reproduced on firmware 3.1 under the tested conditions.",
  "scope": {
    "sensor": "S17",
    "firmware": "3.1",
    "measurand": "housing_temperature",
    "unit": "degC",
    "tested_range": [20, 45]
  },
  "evidence": ["lab-a/trial-8", "lab-b/replication-3"],
  "status": "supported_within_scope",
  "audience": ["lab-a", "lab-b"],
  "purpose": "diagnostic_review",
  "onward_release": "requires_new_decision",
  "corrections": "lab-a/changes/S17"
}
```

A production envelope also needs an authenticated issuer, schema version, issuance and expiry times, applicable policy version and integrity protection. Evidence references identify released material. They confer no right to open the original episode. Even identifiers may disclose relationships, so use audience-specific references where needed. The [W3C provenance model](https://www.w3.org/TR/prov-dm/) offers a vocabulary for entities, activities, agents and derivations.

### The decision belongs at both ends

The originating agent may decline an otherwise permitted disclosure. A human contributor’s restrictions, the holder’s authority and the sending institution’s rules constrain what may be offered. The receiving institution must be able to honor the terms. If these conditions have no overlap, the default outcome is refusal or human review.

```text
receive request for evidence
  establish requester, purpose, recipient and expiry
  ask the holder for the smallest useful view
  if the holder declines, return a permitted refusal
  check contributor restrictions and both institutions' rules
  if a required check fails or is unknown, withhold the view
  bind the grant to this view, recipient, purpose and time
  record the minimum authorized receipt
  deliver through the agreed channel

receive a finding
  verify issuer and interpret scope, units and dependencies
  distinguish original evidence from copies
  decide locally whether to adopt, challenge, defer or reject
  record the exact version used in any downstream decision
```

Two subtleties matter. First, a recipient might infer the withheld fact from the permitted view combined with other information. Test combinations of outputs as well as each message separately. Second, a refusal itself can reveal that a record exists. Where existence is sensitive, the response should disclose no more than the requester is entitled to learn.

### When a crew member moves

An agent joining a new vessel may bring qualifications, a limited set of records or a fresh working context. [ProbOS describes three portability models](../docs/architecture/federation.md#agent-mobility). A destination’s willingness to import a complete history cannot establish that the origin or the people in that history authorized export. Re-evaluate grants at the new boundary. Show the agent and its supervisor which context was withheld so absence of context is not confused with absence of experience.

## 6. How a federation changes its mind

### Corrections have to reach decisions

Lab B’s result changes the scope of version 1. The originator issues version 2 and marks the earlier claim superseded. Each recipient traces dependencies. A procurement forecast that assumed every S17 needed replacement must be recomputed. An inspection of a known 3.1 device may remain valid. An order already placed needs a human decision about cancellation, compensation or acceptance. Updating a graph never reverses a purchase.

Keep three records distinct. A claim can be superseded, a downstream decision can be under review, and an external action may already be complete. A credible dashboard should be able to show all three states simultaneously. A disconnected recipient stays on the unresolved list until it acknowledges the change or a named owner accepts the residual risk.

This sequence connects the proposed [human-claim lifecycle](https://github.com/seangalliher/ProbOS/issues/1136), [reassessment of derived knowledge](https://github.com/seangalliher/ProbOS/issues/1355) and [cross-mesh reuse pilot](https://github.com/seangalliher/ProbOS/issues/1356). A good first demonstration would let an observer follow a correction all the way to the last dependent decision.

### Why a retraction is more than a negative vote

The first edition let the initial confidence decay while signed contributions from citations accumulated. Under its defaults, twenty full-weight corroborations contributed 20 × 0.05 = 1. A later retraction contributed −0.5. Even after the initial evidence decayed away, the claim could retain a score of 0.5. The arithmetic is especially misleading if the twenty sources were all repeating the same report.

I now propose separating **eligibility**, **evidence** and **action**.

1. **Eligibility.** Check that the claim is current, in scope and permitted for this use. Quarantine a claim whose essential evidence has been withdrawn until it can be reassessed. A retracted version stays retracted.
2. **Evidence.** Group observations by origin. Copies add no weight. Keep contradictory findings visible and treat unknown independence as uncertain. If independent evidence survives a withdrawal, publish a reviewed successor with the revised basis.
3. **Action.** Set the evidence threshold according to the consequences and reversibility of the proposed act. A finding may justify another test long before it justifies recalling a product.

For an exploratory triage model, let each independent evidence family g have a nonnegative weight w, direction d between −1 and 1, age a and positive domain-specific half-life h. Count one reviewed contribution per family for the claim’s scope. A possible summary is

$$
S = \frac{\sum_g w_g d_g 2^{-a_g/h_g}}{\sum_g w_g 2^{-a_g/h_g}}
$$

The denominator measures remaining evidence mass. Report it alongside the score. With no usable mass, return *insufficient evidence*. With one old observation, the ratio can remain high while the mass falls toward zero. Require a separate minimum mass and freshness check. A recent copy cannot reset the age of its source. For a durable mathematical proof, rechecking assumptions may be more meaningful than an age penalty.

This score is a design candidate for ordering review work. It is not a calibrated probability. Compare it with a simpler rule that uses only status, provenance and age. Retain it only if it improves decisions on held-out cases.

### Revocation, deletion and exit

Revoking a grant can prevent future retrieval through systems still under the issuer’s control. A recipient may already have read the excerpt, made a copy or learned something from it. No protocol can guarantee that an unrelated party forgets an inference.

The sender should identify affected grants and replicas, disable access under its control and issue the appropriate deletion or restriction request. Recipients should check caches, embeddings, summaries and dependent claims, then return scoped acknowledgments. Record what remains uncertain. Retain only the audit facts that may still be held. A promise about deletion must name the systems and artifacts it covers.

A departing mesh should be able to take its own data, decline new work and terminate access without disabling its former peers. Prior agreements determine which released claims remain usable. Rehearse exit during the pilot. A federation whose members can join but cannot leave has failed a basic test of sovereignty.

## 7. What would count as emergence?

### Five capabilities worth measuring

I retain the first edition’s five targets as a research agenda. Treating them as a complete definition of intelligence would settle the most interesting question by stipulation.

| Capability | Test | A misleading success |
|---|---|---|
| Cross-domain transfer | Apply a calibration insight to an unfamiliar instrument family held out during development. | Retrieve the same solution under different wording. |
| Long-horizon planning | Revise a multi-stage plan when a dependency expires or the sponsor changes the objective. | Complete an obsolete goal perfectly. |
| Self-correction | Detect a false premise and repair its downstream effects. Record who initiated correction. | Credit an agent with discovering an error a human pointed out. |
| Cumulative learning | Solve fresh cases better after authorized experience, holding the underlying model fixed. | Improve through a model upgrade or test leakage. |
| Novel problem solving | Produce a solution that an independent team can reproduce under unfamiliar constraints. | Generate an unusual answer that nobody can verify. |

A team that solves a task no member could solve alone has demonstrated a **capability gain over its members** for that task. A more difficult question is whether cooperation beats an equally resourced alternative. A larger budget, a human hint or access to one decisive document can explain an apparent breakthrough. These explanations deserve controls.

### A correction to the first edition

Let Y = (Y₁, …, Yₖ) be the joint vector of contributions from k meshes. For finite, discrete variables with base-two entropy H, write Y₋ᵢ for the other contributions. The standard definitions are

**Total correlation**

$$
\mathrm{TC}(Y) = \sum_{i=1}^k H(Y_i) - H(Y)
$$

**Dual total correlation**

$$
\mathrm{DTC}(Y) = H(Y) - \sum_{i=1}^k H(Y_i \mid Y_{-i})
$$

The first edition called the second expression total correlation. It also left unclear whether Y was the joint vector or a separate final answer. A separate answer would require a different model. [Austin, *Multi-variate correlation and mixtures of product measures*](https://arxiv.org/abs/1809.10272).

Consider three meshes copying the same fair coin flip. Each contribution has one bit of entropy. The joint vector also has one bit. Knowing the other two copies leaves no uncertainty about the third. TC is two bits and DTC is one bit. The group still has only one observation.

Dependence can arise from copying, common inputs, model lineage or useful coordination. Its presence does not establish which occurred. If measured, specify the output categories, condition on task and common inputs when estimable, report uncertainty and include a copied-output control. With too few observations to estimate the joint distribution, leave the measure unreported.

I withdraw the proposed ratio of total correlation to the sum of partition correlations. A single-variable partition has zero total correlation, so the ratio can be undefined. I also withdraw the general upper-bound claim about integrated information Φ and the use of these statistics as evidence of consciousness. No inference about subjective experience follows from these equations.

### The stronger claim

An interesting result would be a sustained gain on unseen tasks that survives matched budgets, independent replication, removal of duplicate evidence and controls for human assistance. A more ambitious result would show that the federation develops a reusable way of organizing work. Freeze the initial catalog of coordination strategies, identify a candidate new strategy in permitted traces, then remove it and test whether the advantage disappears. Transfer it to an independent team and see whether the gain travels.

Even a positive result would be evidence about a capability under specified conditions. Generality requires a pattern across domains and time.

## 8. A research program that can fail

### Experiment 1 · What is a memory worth?

Generate synthetic laboratory cases with known causes and two independently administered teams. Give each a partial view. Include ambiguous cases, misleading copies of the same diagnosis, contradictory measurements, requests the holder must refuse and cases where the best action is to seek human help. Use synthetic private details whose appearance in an unauthorized output can be detected. Keep the answer key separate from the evaluated systems.

![Four conditions compare one equipped agent, independent teams, shared findings, and shared findings with selective recall. All are scored on the same cases.](nooplex-2/05-pilot.svg)

*Figure 5. The main comparison is D versus C. B versus A combines multiple differences and should be interpreted as a system comparison.*

| Arm | Available mechanism | What the comparison can tell us |
|---|---|---|
| A · Equipped individual | A strong single agent with persistence, retrieval, tools and a policy-enforcing evidence broker | Whether a simpler system can handle the workload |
| B · Independent teams | Separate investigations and fixed final aggregation, with no exchange during investigation | How far parallel work and aggregation go |
| C · Findings | B plus a channel for versioned findings, methods and challenges | Whether exchanging reusable knowledge helps beyond B |
| D · Selective recall | C plus requests for specific, authorized views of episodic evidence | Whether a targeted disclosure improves decisions beyond C |

Hold case facts, model snapshots, tools, aggregate compute, deadlines, eligible data and human review allowance constant. The channel under test changes what can be exchanged. In C, a finding may contain a method, scope, aggregate result and approved evidence references. A raw timestamped reading is available only through a separate grant in D. Reject encodings that smuggle the reading into a claim. Use the same test for a summary that reveals a private name. No baseline may simply pool private shards. The individual in A can ask the broker for permitted evidence through the same rules. The broker has no reasoning role. Count aggregation, verification, retries, coordination and failed requests against the budget.

**Primary outcome.** At a fixed per-case budget, what fraction of eligible cases receive a correct diagnosis with a procedure that a blinded independent reviewer can reproduce? Prespecify the expected response for cases with insufficient evidence and score appropriate abstention separately. A timeout on an answerable case counts as a failure. Record out-of-policy disclosures as hard failures in a separate safety ledger. A higher accuracy average cannot offset one.

**Secondary outcomes.** Report useful refusals, unnecessary refusals, sensitive fields disclosed, time to resolution, human minutes, token and tool costs, repeated work and performance by task type. Track whether a correction came from a person, a local agent or a peer. If systems return probabilities, report calibration against the concealed ground truth.

**The privacy comparison.** D may disclose more than C even if it performs better. To test the stronger claim about learning more while disclosing less, add a paired, synthetic-only reference run. Use D with a standing policy that supplies the entire permitted evidence bundle on request. Keep prohibited fields inaccessible in every condition. Count distinct protected fields revealed per recipient and purpose, including disclosures through explanations and metadata. Compare D against this reference on both quality and exposure. Claim a joint improvement only when the evidence supports both directions. Equal quality with less disclosure is a useful, narrower result.

### Before the first scored run

- Freeze task generators, held-out domains, versions, access rules and scoring rubrics. Include parallelizable investigations and tightly sequential tasks. Start with a small debugging set that will never enter the confirmatory analysis.
- Run every condition on the same cases in isolated environments. Randomize order. Prevent memory from carrying over between conditions. Repeat stochastic trials, averaging within a case before estimating paired differences. Group related cases by underlying fault family to avoid counting near copies as independent experiments.
- Choose a smallest practically useful gain with the participating teams before seeing held-out outcomes. For example, five percentage points could justify the extra work in one deployment. Estimate the required number of independent case families from pilot variability, within-case pairing, desired power and expected loss. Publish those assumptions. Twelve goals and one hundred items are both arbitrary as universal thresholds.
- Use blinded domain reviewers, log disagreements and report agreement before adjudication. Reserve a separate panel for disputes. Publish paired effect estimates and 95% confidence intervals generated by resampling independent families. Prespecify the primary comparison and adjust secondary confirmatory comparisons for multiplicity, for example with Holm’s procedure.
- Specify a stop rule for unauthorized disclosure. Halt the affected condition, preserve minimal diagnostic evidence and classify the run as failed. A clean finite sample provides an observed count and uncertainty, never a guarantee of safety.

For the illustrative five-point decision margin, an interval wholly above five points supports a useful gain. An upper bound below five rules out that size of gain for the tested population. An interval spanning five is inconclusive. Establishing equivalence requires a prespecified two-sided equivalence margin. If selective recall helps only on ambiguous cases, test an escalation rule on a fresh sample. If the simpler approach performs as well with lower burden, deploy the simpler approach.

### Experiment 2 · Does a correction travel?

Have a human approve the first sensor claim. Let a second mesh adopt it and a third derive a procurement recommendation. Introduce the firmware correction while one peer is offline. On reconnection, deliver an old version again. Measure how quickly each team recognizes the change, how many affected decisions it finds, whether unrelated decisions remain intact, and which actions require an accountable person to intervene.

Compare a passive published update with an acknowledged correction linked to dependent decisions. Include a peer that exits before acknowledgment. Report the fraction of affected decisions repaired by a declared deadline, unresolved cases, duplicated effects and time to recovery. A system that quietly counts an unreachable peer as corrected fails this test.

### Experiment 3 · Does the community learn to learn?

Run the strongest supported conditions over at least six months. Keep a frozen-model track alongside an upgrade track. Introduce new task families on a fixed schedule, use fresh held-out instances and retest earlier families for forgetting. Record the cost and time required to master each family at a fixed quality threshold.

Compare linear, saturating and accelerating trajectories on held-out time periods. A bounded accuracy measure will eventually flatten. A faster rate of acquiring new capabilities at a fixed cost is more informative. Require replication in a separately governed community. If gains disappear after accounting for better models, human effort or a growing budget, report that explanation.

Release the protocol, synthetic fixtures, scoring scripts, configuration hashes, resource accounting and failure cases. Release only traces authorized for that audience. A second implementation should be able to test the exchange protocol without using the same runtime.

## 9. The cost of a planetary network

### A reference deployment

The first edition proposed a demanding engineering profile. I retain it as a load-test target for comparison across versions.

| Dimension | Proposed target |
|---|---|
| Breadth | At least 50 meshes in at least 10 domains |
| Concurrency | At least 500 simultaneously active agents |
| Geography | At least three continental regions with permitted replication |
| Workload | Continuous service with at least 100,000 cross-mesh knowledge operations per day |
| Storage | Capacity beyond 10 billion embeddings and 1 billion graph entities |

These counts do not demonstrate planetary participation. One organization could run the entire deployment. Measure independent owners, languages supported, ability to leave, representation of affected communities, who can afford to participate and the fraction of decisions any one operator can veto.

Define an operation before reporting throughput. I would count a completed logical query, publication, challenge or correction once by its stable identifier, listing attempts and retries separately. A hundred thousand daily operations average about 1.16 per second. That average says little about what happens when a widely used finding is withdrawn. Measure the burst, the slowest recipients, the queue of unresolved decisions and the time to restore service.

### A reproducible cost model

A planning estimate should let an operator replace every assumption. For each workload class, record attempts per completed task, model and tool prices at the time of measurement, input and output tokens, network transfer, storage, replication, human review and the cost of idle capacity.

> Daily cost = Σ over workload classes of [attempts × (input cost + output cost + tools + transport)] + storage + standing infrastructure + operations + human review.

For a **hypothetical** class of 1,000 completed investigations per day with 1.2 attempts each, assume 4,000 input and 800 output tokens per attempt. At illustrative rates of $2 and $8 per million tokens respectively, input costs $9.60 and output costs $7.68 per day. Add $0.01 per attempt for tools and transport, $25 daily for storage and standing infrastructure, $20 for operations, and 50 reviews of six minutes each at $60 per hour.

| Daily component | Illustrative USD |
|---|---:|
| Inference | 17.28 |
| Tools and transport | 12.00 |
| Storage and infrastructure | 25.00 |
| Operations | 20.00 |
| Human review | 300.00 |
| **Total** | **374.28** |

If 900 investigations meet the independent reproduction criterion, the cost per reproduced outcome is about $0.42. Doubling the review time raises that cost to about $0.75. This example shows why optimizing model tokens alone may miss the dominant cost. It gives no estimate of observed ProbOS costs or current vendor prices. Publish uncertainty ranges, peak and idle loads, and energy consumption where measured. Mark unavailable measurements as unknown.

### What can go wrong at scale

**Semantic drift.** A mapping can become invalid when a supplier changes units or a community revises a definition. Bind the mapping version to the claim. Re-evaluate dependent uses when the mapping changes.

**Correlated error.** Independent owners can still run identical models trained on overlapping material. Group common sources, test alternative explanations and ask a peer with genuinely different instruments to reproduce the effect.

**Power concentration.** A trusted routing service can quietly determine which questions and communities receive attention. Compare recommendations against alternative routes and measure who is systematically overlooked. Permit local discovery, appeals and plural directories.

**Cascading disclosure.** A small fact may identify an individual when combined with another mesh’s record. Test combinations and repeated queries. If a safe view cannot be produced, the partner may need to rerun an experiment locally and return only the result, or decline altogether.

**Failure containment.** Federation may contain faults through local authority, or amplify them by spreading a persuasive error quickly. Compare propagation distance, time to detection, uncorrected decisions and recovery cost with a centralized alternative. Safety is an outcome to measure.

## 10. A civilization of participants

### Who gets to say no?

An engineering team might welcome a shared finding because it makes a factory more productive. The technicians whose work generated the evidence might care much more about whether their conversations will become a performance ranking. Both are participants in the consequences of the system. Only one group may have designed it.

A workable federation needs an answer before the first exchange. Who sets the purpose? Who can see the evidence? Who can challenge an interpretation? Who pays to correct the downstream decisions? Who can withdraw, and what happens to work already in use?

Each participating community should publish a charter that names accountable people, allowed uses, appeal routes, retention rules and exit obligations. Give affected people a way to contest a claim without having to join the network. Track how often a challenge changes a decision and how long it takes. A community that cannot afford to verify a claim should be able to ask for independent review without disclosing its entire history.

### Intelligence, experience and moral standing

The ability to explain a decision, maintain a self-model or collaborate over time can be studied behaviorally. Whether an agent has subjective experience is a different question. A convincing account of a memory does not by itself establish experience. Neither a high dependence score nor a successful federation experiment settles that question.

If future agents display persistent preferences, apparent distress or continuity of identity, the institutions operating them will need a process for reviewing how resets, transfers and retirement are handled. Keep records of the evidence and alternative explanations. Independent ethical review should be possible without committing in advance to a theory of consciousness.

### From Earth outward

I use the word *civilization* because the question extends beyond how quickly a group can answer a prompt. A civilization keeps records, creates institutions, transmits knowledge across generations, settles disputes and learns to revise its own practices. An agentic civilization could grow alongside human civilization, with people participating in both.

On Earth, a city might share a method for managing power demand with an energy research mesh. A manufacturer could discover where the method fails. A national network could help other communities reproduce the correction. None needs a universal owner. Each needs a way to understand what it received and return what it learned.

Someday a physical spacecraft might depend on a local cognitive mesh during long communication delays. A starbase could have its own. The same question would arise when an old instruction arrived after the crew had learned something new. Whose knowledge is current, whose authority applies, and how do we tell Earth that its plan needs to change?

The prospect of a singularity enters here as a conjecture about feedback. If a discovery improves the methods used to make the next discovery, progress could accelerate. Verification, physical experiments, attention and governance can slow that loop. Whether acceleration persists after accounting for those costs is a question for the longitudinal study.

### Conclusion

The child digging the moat shared enough of a memory to change the fate of the castle. The next time the children build, both know something neither knew at the start. They can disagree about why the wall held. They can change its shape and let the next wave test them.

That is where I would begin building the Noöplex. Give two independently governed teams a problem neither has solved. Let them exchange a finding, refuse a request, discover a mistake and repair a decision. Then give them a different problem and find out whether they have become better at learning together.

---

## Field guide

| Term | Meaning in this edition |
|---|---|
| Noosphere | The historical idea of human thought as a planetary phenomenon, with several distinct interpretations. |
| Noöplex | A proposed federation of human and artificial cognitive communities that can exchange and correct knowledge under independent authority. |
| Cognitive mesh | A governed community of people, agents, memories, records and coordination practices. |
| Memory shard | The portion of experience held by an agent. Its storage location alone gives no privacy guarantee. |
| Shared memory | Experiences made available to particular peers through authorized choices by their holders. |
| Shared knowledge | Findings and methods that an authorized community can inspect, challenge, reuse and correct. |
| Provenance | An account of where a claim came from, what it used and how it changed. |
| Sovereignty | The ability to set local policy, refuse, challenge and leave within declared commitments. |
| Ship / starbase | An owned crew environment and an optional meeting place for multiple crews. |
| Core Fabric | The proposed conventions and services for meaning, governance, routing and correction across meshes. |
| Emergence | A hypothesis about capabilities arising through interaction, tested against specified alternatives. |

## Sources and edition record

The links in the text identify the evidence for each technical claim. These are the principal reading paths.

**Intellectual foundations**

- Clive Hamilton and Jacques Grinevald (2015). [Was the Anthropocene anticipated?](https://doi.org/10.1177/2053019614567155) Historical distinctions among interpretations of the noosphere.
- James Hollan, Edwin Hutchins and David Kirsh (2000). [Distributed cognition: toward a new foundation for human-computer interaction research](https://doi.org/10.1145/353485.353487).
- Thomas W. Malone and Kevin Crowston (1994). [The interdisciplinary study of coordination](https://doi.org/10.1145/174666.174668).

**Methods and comparisons**

- Brendan McMahan and colleagues (2017). [Communication-Efficient Learning of Deep Networks from Decentralized Data](https://proceedings.mlr.press/v54/mcmahan17a.html).
- Pati and colleagues (2022). [Federated learning enables big data for rare cancer boundary detection](https://doi.org/10.1038/s41467-022-33407-5).
- Tim Austin. [Multi-variate correlation and mixtures of product measures](https://arxiv.org/abs/1809.10272). Definitions of TC and DTC.
- W3C (2013). [PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/).
- Mert Cemri and colleagues. [Why Do Multi-Agent LLM Systems Fail?](https://arxiv.org/abs/2503.13657) Research manuscript.
- Yubin Kim and colleagues. [Towards a Science of Scaling Agent Systems](https://arxiv.org/abs/2512.08296) Research manuscript, revised 2026.
- [AIM: A Privacy-Aware Interoperable Memory Framework for Multi-Agent Multi-User LLM Systems](https://arxiv.org/abs/2609.12320) (2026). Research manuscript introducing MUMBench.

**Engineering record**

The evidence cutoff is [ProbOS commit 9a4848d](https://github.com/seangalliher/ProbOS/tree/9a4848db4c03748c224e47fd09c7df99697b6253). The [readiness map](../docs/development/nooplex-readiness.md), [roadmap follow-through](../docs/development/nooplex-roadmap-follow-through.md) and [cooperation research issue](https://github.com/seangalliher/ProbOS/issues/1139) are maintained separately. They can change without revising this edition. The paper proposes experiments and makes no change to release criteria.

**Crosswalk for readers of the first edition**

| First edition | Research Overview |
|---|---|
| §§1–2 · Thesis and background | §§1 and 7 · Historical context, comparisons and five testable capabilities |
| §§3–4 · Mesh and architecture | §§2–4 · Agent choice, ProbOS evidence and four layers |
| §§5–7 · Flows and implementation | §§5–6 and 9 · Exchange contract, correction, governance and costs |
| §§3.4 and 8 · Emergence and evaluation | §§7–8 · Corrected dependence measures, controlled pilot and longitudinal test |
| §§9–10 · Discussion and conclusion | §§9–10 · Limits, institutions, consciousness and the longer horizon |

This overview summarizes the revised proposal. The [first edition](Nooplex_Final.md) retains the longer technical survey, historical pseudocode and earlier hypotheses. The complete second edition includes both the synthetic sensor example and a cross-domain planning exercise. Its section numbers differ from those in this overview.
