# Digital Life Layer (v1)

NervePet's connectome remains the authority for body transitions and locomotion.
The digital-life layer is an explainable companion model layered above it; it
does not claim that the 668-neuron FlyWire subnetwork contains the needs or
emotions defined here.

## What is added

- **Needs:** hunger, energy pressure, curiosity, comfort, social need, boredom,
  and safety pressure.
- **Affect:** valence, arousal, stress, curiosity, attachment, confidence, and
  frustration. Values have inertia and remain bounded to [0, 1].
- **Personality:** curiosity, sociability, caution, activity, persistence, and
  playfulness. Small, clamped changes follow real interactions. These values
  persist for the **primary persistent pet**; extra temporary pets use
  transient models because they are not separately persisted.
- **Motivation scores:** eat, rest, explore, social, play, seek comfort, and
  observe. The highest score and a short human-readable reason are exposed.
- **Persistence:** the primary pet's state is stored in the existing atomic
  profile JSON under `life_state`; older profile files are migrated by defaults
  without losing existing memories, bond, achievements, or statistics.
- **Episodic memory:** salient events record context, outcome, importance, and
  snapshots of needs, emotions, and personality, with per-event cooldowns.
- **Gradual learning:** observed pet/feed/play/startle events contribute tiny,
  clamped personality changes. Sleep and wake are recorded as episodes without
  being treated as learning events.
- **Observability:** the existing Journal "此刻" panel displays the current
  needs summary and dominant motivation.
- **Dialogue grounding:** optional local dialogue may be prompted with the
  current inner-state summary or the latest stored episode. These are context
  only; the model still cannot write to the simulation.

## Intention planning (v1.1)

Autonomous intent selection is isolated in `nervepet/pet/motivation.py`. It converts the existing motivation scores into an immutable `Intention` proposal with an action, target, explanation, score, confidence, and bounded duration. The first supported target is a stationary play bubble; the existing `SugarField → DNa/DNp09` path still determines whether and how the pet approaches it.

The planner is deterministic and rule-based. It requires sustained desktop inactivity, rejects sleeping/flying/feeding states, refuses to act while the pet is carried or the target is unavailable, and blocks high safety or energy pressure. Play and explore thresholds preserve the existing policy. The old `LifeModel.autonomous_intent() -> str | None` API remains as a compatibility wrapper for the runtime.

This is deliberately a small closed-loop increment, not an LLM-controlled agent. The proposal is inspectable and testable; it does not execute movement, write neural currents, or override `Fly.state`.

## Causal inputs

The model advances from elapsed time, the observed `Fly` body state, satiety,
desktop idle duration, typing-activity level, carrying state, and explicit
pet/feed/play/startle events. It does not read key contents, capture
screenshots, or send telemetry.

## Scientific and architectural boundary

The FlyWire LIF simulation and `Fly` state machine remain unchanged and
authoritative for walking, grooming, feeding, sleep, flight, and escape.
This layer only models companion needs, affect, motivation, memory, and
explainability. It does not fabricate neural spikes, choose a body state, or
claim biological equivalence.

A motivation score such as `explore` is currently an internal tendency and an
observable recommendation, not a new locomotion command. The autonomous
activity described below creates an environmental affordance; it never assigns
`Fly.state`, changes heading, or injects a fake neural signal.

The older `Profile.mood` remains a coarse display/chatter value used by the
original companionship layer. `life_state.emotions` is the richer modelled
affect. They are deliberately separate; future work may unify them, but the
current code does not treat one as a synonym for the other.

## Autonomous play / exploration

After sustained user inactivity, a high boredom or curiosity drive may place a
stationary, non-edible play bubble in the scene. The bubble is an environmental
affordance, not a scripted movement command: its odour is transduced by the
existing `SugarField` into steering inputs, and the existing FlyWire connectome
remains responsible for steering and locomotion.

Autonomous play is gated by safety and energy needs and rate-limited. When the
user returns to the desktop—or starts carrying the pet—the autonomous bubble is
cleared; it is not silently converted into the user-controlled play bubble.
Starting user play also clears any remaining autonomous bubble first. The
user-controlled cursor-following play mode remains unchanged.

`explore` now chooses among four safe edge waypoints by maximizing distance
from the pet's recorded exploration positions (maximin novelty); `play` keeps
the nearby familiar target. Both use the same non-edible odour affordance, so
movement still follows the real steering circuit. This is spatial exploration,
not a terrain simulation. This is a bounded behavioral
experiment, not evidence of consciousness or unprompted goal formation. It
provides a measurable loop: internal need → selected affordance → sensory field
→ connectome response → observed outcome → episodic memory and gradual
learning.

## Runtime work

The feature branch also includes independent runtime work:

- fused sugar concentration/contact/attractant sensing, preserving the original
  formulas and accumulation order;
- in-place particle and sugar-drop compaction, preserving list identity and
  item order;
- hoisting the invariant LIF firing-rate coefficient out of the per-millisecond
  loop.

These changes have regression checks for sensing equivalence and storage reuse.
They are not needed for the conceptual digital-life model, but keep the extra
per-frame bookkeeping inexpensive.

## Validation

`--pettest` covers 38 headless checks. A deterministic six-hour simulation is
replayed twice to verify bounded needs/affect/personality, exact snapshot
reproducibility, persistence round-trips, and distinct motivation profiles.
Tiny-model dialogue also receives a compact, always-present cue derived from
the dominant personality trait and current mood.
CI runs `--simtest`, `--behaviortest`, `--pettest`, and a wheel build. The
integration smoke test for autonomous play creation/cleanup is exercised under
Xvfb.

## Next increments

1. Persist additional pets independently once the multi-pet profile model
   exists; today only the primary pet's life state is durable.
2. Decide whether to unify the legacy `Profile.mood` with
   `life_state.emotions`, and expose both clearly in the Journal if not.
3. Connect more motivations to safe, existing world affordances without
   bypassing the connectome's motor pathway.
4. Expand the Journal into a Life Observatory with recent episodes and
   motivation history.
5. Add richer but still bounded environmental affordances only when they reuse the existing sensory/motor path.

The goal is not constant performance. Quiet observation and rest are valid
states; the pet should have an internal life without being forced to chatter.
