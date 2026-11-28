# Individual and Collective Reward: Finding the Balance

*Sean Galliher, 2026-11-28. Drafted by Claude Code (Opus 5.5).*
*Prompt: the Captain heard Geoffrey Hinton argue that agents should be trained so that collections of agents, and collections of agents and people, are rewarded for working well together, rather than each agent being rewarded for its own performance. This note works from the Captain's account. It has no transcript or source for the remarks, and it quotes none. Hinton was speaking mainly about training models.*

## Purpose

Record where ProbOS already stands on collective reward, where it doesn't, and the Captain's position: **individual and collective rewards both belong, as they do for people, and the work is in the balance.** This is a design reference. Nothing is built from it yet.

## The Captain's position

- Agents, like people, need both kinds of reward:
  - **individual** reward, so an agent is accountable for its own work and can earn agency;
  - **collective** reward, so the crew is pulled toward outcomes no member reaches alone.
- Neither replaces the other. All-individual reward breeds agents that optimise for themselves. All-collective reward lets weak or idle members ride on the rest.
- Hinton's point is about model training. ProbOS works one level up, in the harness: trust, routing and earned agency shape how fixed models behave together. The same principle applies there without retraining anything.

## Where ProbOS already stands

### Collective outcomes already flow into individual trust

ProbOS doesn't reward agents only for their own performance. When a team outcome is decided, its credit is split among the contributors by Shapley value:

- **Consensus** (AD-223, AD-224; `src/probos/consensus/shapley.py`): a quorum result's credit goes to each voter by marginal contribution. A decisive voter gets more than a redundant one.
- **Crew sessions** (AD-861 `CrewSynthesizer`, then AD-1130 outcome-only trust; `src/probos/cognitive/crew_trust.py`): a verified crew result's trust effect is weighted by bounded Shapley attribution, with a floor of 0.1 for every contributor (`crew_trust.py:303`, `:338`).
- **Trust itself** is a Beta distribution per agent (`src/probos/consensus/trust.py:372`, `record_outcome(..., weight=...)`). The weight is where the team's share arrives.

So the shape is already **a collective outcome, divided into individual shares.**

### Teamwork is measured

- **AD-557** (`src/probos/cognitive/emergence_metrics.py`): information-theoretic emergence. Partial information decomposition measures what crew pairs produce together that neither produces alone, as synergy against redundancy. It runs in dream cycles.
- **AD-566e** (`src/probos/cognitive/collective_tests.py`): collective qualification tests, including coordination breakeven (does working together earn more than it costs?) and a Woolley c-factor for agent teams, adapted from human-team research (Woolley et al., *Science*, 2010).
- **Hebbian routing** (`src/probos/mesh/routing.py`, `HebbianRouter`): pairs of agents that succeed together are routed together more often. AD-557 checks whether those links track measured synergy (`hebbian_synergy_correlation`).
- **The Counselor** responds to the two team failure modes AD-557 detects: groupthink, where redundancy dominates, and fragmentation, where synergy is near zero (`src/probos/cognitive/counselor.py:1815`, `:1939`).

### Earned agency is individual by design

Trust tiers and earned agency belong to each agent. That is the individual side of the balance, and it stays.

## The gaps

1. **No reward for the team as a team.** Shapley splits a team outcome into shares, but every share is still credit for one agent's marginal contribution. Nothing belongs to the group itself: a department or crew that works well together earns nothing as a unit.
2. **Measured teamwork never becomes reward.** AD-557 synergy and the AD-566e c-factor only diagnose. A synergy drop alerts the Counselor; a synergy rise changes no one's trust, routing weight or agency.
3. **The people are outside the measure.** AD-571 restricts emergence metrics to the crew (`emergence_metrics.py:364`). How well the crew works *with the Captain*, the human-and-agent half of Hinton's point, isn't measured at all.
4. **The free-rider floor is unexamined.** The 0.1 Shapley floor gives every contributor some credit, which is a collective reward in miniature. Whether it encourages participation or lets a redundant agent bank trust for nothing hasn't been measured.

## Where the balance is hard

- **Free-riding** (social loafing in human teams, Latané et al., 1979). Shared reward invites members to coast. Any collective term needs an individual term beside it that can still go down.
- **Collusion and groupthink.** If agreement is rewarded, agents learn to agree. A collective reward has to pay for *verified outcomes* and *synergy*, never for consensus itself. ProbOS's red-team verification and AD-557's redundancy measure are the guards that already exist.
- **Credit attribution.** Multi-agent reinforcement learning has studied this for decades: difference rewards (Wolpert and Tumer), counterfactual baselines (COMA, Foerster et al., 2018) and value decomposition (QMIX, Rashid et al., 2018). Shapley is one answer from that family, and ProbOS already uses it.
- **Goodhart.** Once synergy is rewarded it can be gamed, for example by agents padding their posts with complementary-looking content. A rewarded metric needs a check that doesn't feed the reward.

## Possible directions (research before any AD)

- **A collective trust term.** Beside each agent's Beta trust, keep a trust record for each department or standing team, earned from that team's verified outcomes. An agent's effective standing would blend its own trust with its team's, by a weight to be found.
- **Synergy as reward, gated by outcome.** Let a sustained AD-557 synergy rise feed the collective term, but only when the team's verified outcomes also hold up, so synergy can't be rewarded on its own.
- **Human-and-agent collaboration.** Measure how well crew members work with the Captain: corrections needed, directions taken up, work accepted first time. Include the Captain in a variant of the synergy measure. This would be the first ProbOS measure of a mixed team.
- **Test the floor.** Measure what the 0.1 Shapley floor does to participation and to redundant agents' trust, before building anything on top of it.
- **Find the weight by trial.** The balance between individual and collective reward should come from Ship Trials, not be set by hand: compare crews run at different blends on the same work.

## Is ProbOS ahead here?

On this point, partly, and the claim should stay narrow:

- **The idea isn't new.** Team reward and credit assignment are long-standing in multi-agent reinforcement learning, and the c-factor comes from human-team research.
- **What ProbOS has that is less common:**
  - collective outcomes already shape a crew of LLM agents' trust through Shapley attribution, in production, without retraining;
  - measured synergy and a c-factor for an LLM crew;
  - a Counselor that acts on team failure modes.
- **What it shares with the rest of the field:** its reward is still mainly individual, and it doesn't yet reward a mixed team of agents and people. That second gap is the one Hinton's remark points at.

## Decisions

1. **Absorbed as evidence.** Hinton's remark supports the collaborative-intelligence direction (DECISIONS.md, key decisions) and needs no change to it.
2. **The Captain's position is recorded:** individual and collective rewards both stay, and the work is in the balance.
3. **The four gaps are recorded.** Any work on them starts with measurement (the floor, then a blend in Ship Trials). No AD is opened yet.
