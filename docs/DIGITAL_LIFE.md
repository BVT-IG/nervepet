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
  playfulness. These are persisted per pet so future development can adapt
  them from experiences.
- **Motivation scores:** eat, rest, explore, social, play, seek comfort, and
  observe. The highest score and a short human-readable reason are exposed.
- **Persistence:** state is stored in the existing atomic profile JSON under
  `life_state`; older profile files are migrated by defaults without losing
  existing memories, bond, achievements, or statistics.
- **Observability:** the existing Journal "此刻" panel displays the current
  needs summary and the dominant motivation.
- **Dialogue grounding:** optional local dialogue receives a small chance of
  being prompted with the current inner-state summary.

## Causal inputs

The model advances from elapsed time, the observed `Fly` body state, satiety,
desktop idle duration, typing-activity level, and explicit pet/feed/play/
startle events. It does not read key contents, capture screenshots, or send
telemetry.

## Scientific and architectural boundary

The FlyWire LIF simulation and `Fly` state machine remain unchanged and
authoritative for walking, grooming, feeding, sleep, flight, and escape.
This layer only models companion needs, affect, motivation, and explainability.
It does not fabricate neural spikes, choose a body state, or claim biological
equivalence. In particular, a motivation score such as `explore` is currently
an internal tendency/observable recommendation, not a new locomotion command.

## Next increments

1. Connect motivation recommendations to safe, existing world affordances
   (food/toys/terrain) without bypassing the connectome's motor pathway.
2. Add event-based episodic memories with context, outcome, and importance.
3. Learn personality changes slowly from repeated outcomes, with deterministic
   replay tests and per-feature clamps.
4. Expand the Journal into a Life Observatory with recent events and
   motivation history.
5. Add long-running seeded simulations to check needs stability, bounded
   state, persistence, and distinct personalities.

The goal is not constant performance. Quiet observation and rest are valid
states; the pet should have an internal life without being forced to chatter.


## Phase 3 — Motivation-driven autonomous exploration

The companion can now select a low-risk play/explore intention from its current
needs and personality. After sustained user inactivity, a high boredom or
curiosity drive may place a stationary, non-edible play bubble in the scene.
The bubble is an environmental affordance, not a scripted movement command:
its odour is transduced by the existing SugarField into steering inputs, and
the existing FlyWire connectome remains responsible for steering and locomotion.
Autonomous play is gated by safety and energy needs and is rate-limited. The
user-controlled cursor-following play mode remains unchanged.

This is a bounded behavioral experiment, not evidence of consciousness or
unprompted goal formation. It provides a measurable loop: internal need ->
selected affordance -> sensory field -> connectome response -> observed outcome
-> episodic memory and gradual learning.
