# Plato's Key (Representation Transfer Between Models) Absorption

*Sean Galliher, 2026-11-28. Drafted by Claude Code (Opus 5.5).*
*Source: Cheng, Liu, Yau and Ré (Hazy Research, Stanford), "Plato's Key", [blog post](https://hazyresearch.stanford.edu/blog/2026-11-25-platos-key), 2026-11-25. Read: the whole post, about 22,000 characters, through a fetch agent's structured summary, not line by line. No paper, code or data is linked from the post.*

**All numbers in this note are the authors' own.** None was reproduced here.

## Purpose

Record what the post shows, what bears on ProbOS and the Nooplex, and what is decided. Nothing in it can be built today: ProbOS reaches its models through APIs that expose no hidden states. What it gives is evidence, a measurement lesson, and one tension to write down before it matters. These are design references only.

## What the post shows

- **The question.** The Platonic Representation Hypothesis ([arXiv 2405.07987](https://arxiv.org/abs/2405.07987)) says networks converge on similar representations of the world. The post asks the stronger question: are they *interchangeable*?
- **The method.** Factual recall is treated as key-value lookup:
  - early-to-middle layers build a *key* at the subject token ("France");
  - later layers retrieve the *value* ("Paris") from the weights.

  The donor model's key at one layer is mapped into the recipient's space and written into the recipient's hidden state. The map is a rotation plus one global scale (orthogonal Procrustes), fitted in closed form on fewer than 5,000 facts that both models recall. Nothing is trained, and no weights change. The layer pair is chosen by measured transfer on a validation split.
- **Setup.** 12 frozen base models from 8 families, 1.5B to 27B parameters; 20 model pairs; 8,800 facts over 16 relations.
- **Results:**
  - **Transfer works, partly.** The recipient gives the donor's answer in a median **41%** of swaps (34 to 46%). The reference is a model's own key for a different subject, which scores 55%, so the rotation keeps a median **73%** of that. Random and shuffled controls score 0.6 to 2.2%.
  - **Family doesn't matter much.** Pairs across families keep 75% of the reference, and pairs within a family keep 69%.
  - **Maps chain.** Composing A→B and B→C, without running B, keeps a median **99%** of the direct A→C rotation's accuracy (47 chains, none below 92%).
  - **The shared space is small.** Keeping a model's top 256 principal components keeps 74% of the full rotation's accuracy, and the top 1,024 keep 90%. Model widths range from 1,536 to 5,120.
  - **Similarity is the wrong guide.** Picking layers by mutual-kNN similarity, the hypothesis's own metric, gives a median transfer of 4.5%, about a tenth of what picking by measured transfer gives. Similarity peaks in the first 5% of depth, and transfer at 22 to 38%.
  - **"Dark memories."** Of 2,600 facts a donor recalled and a recipient missed, **56%** were in the recipient after all: it answered them with three in-context examples, under a paraphrase, or ranked the answer first among up to 50 candidates. A rotated donor key recovered **18%** of those dark memories (267), with no weight change. No control recovered more than 1.1%.
- **Limits, stated or implied by the authors.** The tested scope is single-token factual recall, base models only, at most 27B parameters, and 16 relations. Reasoning, post-trained models and other modalities are untested. A single shared space is offered as "consistent with" the results, not shown. No compute cost is reported. The dark-memory checks are heuristics.
- **Future directions the authors name:** porting knowledge between models without retraining, reusing hidden states for cheaper inference, and communication between models through representations ("Neuralese"). None was tested.

## What bears on ProbOS

### 1. Diverse brains, shared culture: evidence, and a sharper claim

The Captain's collaborative-intelligence thesis holds that diverse brains (models) integrate through a shared culture. The diversity-scaling absorption (`docs/research/diversity-scaling-absorption.md`) records the gain from diversity and the risk of convergence (Goel et al.: converging models make the same mistakes, row 2's CAPA). This post adds two things:

- **Families aren't foreign to each other underneath.** Knowledge from one family is readable by another after a single rotation, and as readable as within one family. That is evidence that a shared culture across model families has common ground to build on.
- **The useful difference is in what each model reaches, not in how it represents it.** The donor recalled facts the recipient had stored but could not reach. So the payoff of a second model is *complementary recall*: one model reaches what another misses. That is more precise than "diverse models think differently", and it is measurable. It strengthens the case for the CAPA row: choose pairs of agents by measured overlap in their misses, not by family.

**ProbOS today:** the three LLM tiers all name the same model (`config/system.yaml:34-36`, `claude-sonnet-5.5` for fast, standard and deep), so the crew have no model diversity yet. The argument applies once crew run on different models. Measuring the benefit of cooperation is the open epic #1139.

### 2. Dark memories: a failure to recall is not a failure to know

The post measures a gap ProbOS already designs for: knowledge that is stored but not reached.

- **The honest-absence cue** (AD-981b, `src/probos/cognitive/cognitive_agent.py:10430-10502`) tells an agent its own recall is weak or empty, instead of letting it confabulate. Dark memories support its framing: weak recall means "not reached", not "not known".
- **Self-distillation** (AD-487, #79, closed; config at `docs/development/config-reference.md:3226`) has the model explore and write down what it knows, so that later recall doesn't depend on the right prompt. That is the same gap approached from the prompt side, with the record kept as text.
- **Asking a colleague** (crew consultation, AD-594, `src/probos/consultation/`) is the social version of the donor key: another mind reaches what this one missed. Once crew run on different models, item 1 says a colleague on another model is the more likely to reach it.

The authors' three checks (examples in context, a paraphrase, ranking candidates) are prompt-level ways to reach a dark memory. Only the paraphrase has a counterpart in ProbOS recall: AD-584b embeds a question and its declarative variant (see `memo-memory-as-a-model-absorption.md`). These are checks on the model's own knowledge, though, and ProbOS recall reads stored episodes, not weights. No change follows.

### 3. Measure function, not similarity

The hypothesis's own similarity metric picked the wrong layers, at a tenth of the transfer that measuring transfer found. ProbOS ranks episodic recall by cosine similarity (`src/probos/cognitive/episodic.py:775`, `"hnsw:space": "cosine"`; `:95`, `similarity = 1.0 - distance`). That is the same kind of proxy. The lesson matches the memory-reliability-first direction and the recall probes (AD-582, and AD-1362's hard-negative distractors, #1859): judge recall by whether the right episode comes back and the answer is right, never by the similarity score alone.

### 4. Communication through representations: a tension to record now

The authors name direct exchange of representations between models as a direction. For ProbOS it is out of reach and, as a channel between crew, against a principle:

- **Out of reach.** It needs hidden-state access. ProbOS calls models through the Copilot proxy and other OpenAI-compatible endpoints. Ollama's API returns final embeddings, not hidden states at a chosen layer. Only crew on local open weights, run through a library that exposes layers, could do it. That falls under the local-models goal.
- **Against inspectable communication.** Crew communicate in language that the Captain, the Counselor and the Ship's Computer can read: the Ward Room, DMs and Records. That is what makes confabulation, echo chambers and drift visible (the agreement cascade in `docs/research/crew-development-research.md:291` was found by reading the crew's threads). A latent channel would be faster and lossy-but-dense, and unreadable. If it is ever considered, it belongs at most below the crew, as a mechanism of the Ship's Computer (for example a cache between local models), and never as a way crew talk to each other.

## Decisions

| # | Idea | Decision | Reason | Owner |
|---|---|---|---|---|
| 1 | Complementary recall as the measured payoff of model diversity | **Absorb as evidence**, add to the measurement plan | It sharpens the CAPA row of the diversity-scaling absorption into a measurable claim: does a second model reach what the first misses? | A comment on #1139 when its measurement design is next revised |
| 2 | Dark memories | **Absorb as framing.** No change | Supports AD-981b's "weak recall is not absence" and the case for consultation and self-distillation. ProbOS recall reads episodes, not weights | None |
| 3 | Measure transfer, not similarity | **Absorb as a principle.** No new work | Already the direction of AD-582 and AD-1362. Cite it when a recall change is justified by a similarity score | None |
| 4 | Knowledge transfer between models by rotation | **Watch** | Needs hidden-state access and local open weights; base models and single facts only; no code released | Local-models goal |
| 5 | Latent communication between crew | **Reject as a crew channel.** Watch only as a Ship's Computer mechanism between local models | Crew communication must stay readable: it is how confabulation and echo chambers are caught | None |

## Blind spots

- **Read through a summary.** The post was read in full by a fetch agent, and this note works from its structured summary, not from the page line by line. A figure or caveat it compressed may be missing here.
- **Base models only.** The crew run on post-trained chat models. Whether post-training keeps or breaks the shared geometry is untested, and that is where ProbOS would need it.
- **One kind of knowledge.** Single-token facts are the easiest case. Crew knowledge that matters (procedures, judgement, character) is untested and may not be a key-value lookup at all.
- **The "online excitement"** was not examined. This note rests on the post alone.

## Prior art considered

- **The Platonic Representation Hypothesis** (Huh et al., [arXiv 2405.07987](https://arxiv.org/abs/2405.07987)): the claim the post tests. Read only as the post describes it.
- **Key-value factual recall** (Geva et al., [arXiv 2012.14913](https://arxiv.org/abs/2012.14913); Meng et al., ROME, [arXiv 2202.05262](https://arxiv.org/abs/2202.05262)): the model of recall the method relies on. Not read.
- **MeMo** (`docs/research/memo-memory-as-a-model-absorption.md`): the other recent look at knowledge in weights. Its rejection of crew memory in weights stands, and nothing here reopens it.
