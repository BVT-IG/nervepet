# Digital Life Layer (v1.2)

NervePet's FlyWire connectome and `Fly` body state machine remain authoritative
for movement and body transitions. This document describes the deliberately
small, explainable companion model layered above them. It does not claim that
the 668-neuron circuit contains the needs or emotions defined here.

For the complete data flow, persistence, text-only dialogue and test boundary,
see [the architecture reference](ARCHITECTURE.zh-CN.md).

## Internal state

Implementation: `nervepet/pet/life.py`.

All needs, emotions and personality values are finite and clamped to
`[0, 1]`. Invalid/missing persisted values fall back to defaults.

### Needs

| Key | Meaning | Main observed causes |
|---|---|---|
| `hunger` | hunger pressure | rises slowly with time; feeding and satiety reduce it |
| `energy` | energy pressure | activity raises it; sleeping lowers it |
| `curiosity` | novelty-seeking pressure | sustained idle time raises it; activity lowers it |
| `comfort` | comfort pressure | carrying raises it; not being carried lets it settle |
| `social` | social-contact pressure | prolonged idle raises it; detected typing lowers it |
| `boredom` | boredom pressure | idle raises it; activity/feeding lowers it |
| `safety` | safety pressure | a real GF startle event raises it; it decays gradually |

These are engineered behavioral variables, not measurements of subjective
experience. The update uses elapsed time and observations; it does not inspect
typed key contents or capture the user's screen.

### Affect

The emotion map contains `valence`, `arousal`, `stress`, `curiosity`,
`attachment`, `confidence`, and `frustration`. Explicit events can apply a
small immediate delta. A slower inertia update then moves values toward targets
derived from needs and observed body activity. A single frame cannot rewrite
the whole emotional state.

### Personality and learning

Six traits are persisted: curiosity, sociability, caution, activity,
persistence, and playfulness. A recorded negative startle outcome raises
caution by 0.0015; a positive outcome would apply the inverse delta. Learning is intentionally tiny and bounded
(`[0.05, 0.95]`). Example per-event changes:

| Observed event | Trait update |
|---|---|
| pet | sociability +0.0020 |
| feed | persistence +0.0008 |
| play | playfulness +0.0018; curiosity +0.0008 |
| successful explore | curiosity +0.0012; persistence +0.0005 |
| negative startle outcome | caution changes by the configured small event delta |

This is deterministic, hand-authored incremental adaptation, not gradient
training, reinforcement-learning policy optimization, or LLM fine-tuning.
Random dialogue never changes personality.

## Motivation and intention

The model computes seven motivation scores: eat, rest, explore, social, play,
seek_comfort, and observe. Each score combines a need with one personality
trait (or a safety baseline). The highest score and a short reason are exposed
to the Journal.

**A motivation score is not an implemented autonomous action.** The runtime
currently executes only two low-risk intentions: `play` and `explore`.
Eat/rest/social/seek_comfort/observe remain observable internal tendencies;
they do not trigger automatic feeding, sleeping, or social behavior.

Implementation: `nervepet/pet/motivation.py`.

### Planner gates

The deterministic planner returns an immutable `Intention` proposal, not a
motor command. It requires:

- desktop idle time of at least 45 seconds;
- the pet is not being carried;
- a target is available;
- body state is not sleeping, flying, or feeding;
- safety pressure is below 0.72;
- energy pressure is below 0.88.

It then selects one of the currently supported actions:

| Action | Condition | Target | Planned duration |
|---|---|---|---:|
| play | boredom ≥ 0.62 and play score ≥ 0.34 | nearby familiar stationary bubble | 18 s |
| explore | curiosity ≥ 0.78 and boredom ≥ 0.48 | a less-visited safe screen-edge waypoint | 32 s |

The application clamps active intention duration to 8–60 seconds and applies
cooldowns between attempts. These gates prevent the pet from repeatedly
creating goals while the user is active, the pet is sleeping, or its safety /
energy pressure is high.

### Spatial novelty

Exploration chooses among four safe points near the scene edges. For each
candidate, the selector measures its distance to the nearest saved exploration
position and chooses the candidate with the greatest such distance (maximin
novelty). With no previous discoveries, the current pet position is used as
the reference. The final point is clamped to the current scene bounds.

This is not a world map, object recognition, terrain model, or general path
planner. It is a small deterministic spatial-memory heuristic.

## Closed-loop behavior

Both autonomous actions create a non-edible toy bubble in the world. The bubble
is an environmental affordance, not a movement instruction:

```text
needs/personality
       ↓
bounded intention
       ↓
stationary toy at a selected position
       ↓
SugarField / odour transduction
       ↓
DNa01/DNa02 + DNp09 neural steering
       ↓
Fly body state and locomotion
       ↓
contact / timeout / interruption
       ↓
outcome feedback + episodic memory
```

- A successful autonomous play catch records a play event and reward.
- A successful explore catch calls `PetSoul.explored(x, y)`, lowers curiosity
  and boredom slightly, applies a small positive affect update, records the
  actual reached scene coordinate, and uses the `curious` fixed-line group for
  the discovery bubble.
- A timed-out self-started bubble attempt (whether play or explore) currently
  uses the shared missed-play feedback: it gently increases boredom and
  frustration and slightly reduces confidence.
- Returning desktop activity or beginning a carry removes the autonomous
  bubble without a failure penalty.
- A user manually removing an autonomous bubble does not count as a successful
  pet catch or award the play reward.

The existing odour and connectome path still decides whether the pet reaches
the target. The planner never sets `Fly.state`, heading, speed, or position.

## Episodic memory and persistence

The primary pet's `life_state` is stored in the existing profile JSON. Each
salient memory can include:

- event kind, importance, body-state context and outcome;
- a snapshot of needs, emotions and personality;
- learning count;
- optional `position` for successful exploration.

The profile keeps at most 200 memories. Exploration positions are read from
recent saved explore episodes when selecting future targets. Memory events use
per-kind cooldowns to keep the journal bounded. The primary persistent pet owns
the durable profile; additional temporary pets currently have transient
LifeModels and are not independently persisted.

The legacy `Profile.mood` remains a coarse companionship/display value.
`life_state.emotions` is a separate multi-dimensional modeled affect map.
They are not interchangeable.

## Dialogue grounding

The optional tiny text model may receive a compact cue containing the dominant
personality trait and current mood label. Some prompts may also include recent
body events, neural population activity, or the latest saved memory. The model
may refer to a memory, but it must not invent a physical event or control the
body. Memory is passed as short prompt context; there is no embedding database
or semantic vector retrieval.

See [AI dialogue](AI_DIALOGUE.md) for sampling, output filtering, fallback,
local-only execution, and model licenses.

## Visual expression

Idle blinks, breathing, subtle tilt, and tiny playfulness bounce are visual
body language derived from the modelled personality/affect. They are **not**
driven by neural firing rates and are not a replacement for connectome-driven
walking, grooming, feeding, sleep, flight, or escape. The neural-visual
boundary remains: no continuous aura, pulse ring, eye-gaze modulation, or
stride/wing modulation from neural readouts.

If a future product decision requires no continuous body motion at all, this
personality micro-animation is the isolated place to disable it; it does not
touch the connectome or `Fly.state`.

## Scientific and privacy boundary

- The digital-life model is not part of the 668-neuron connectome.
- It does not fabricate neural spikes, force body-state transitions, or
  override locomotion.
- It observes idle/typing level, but not key contents or screenshots.
- It does not send profile data, dialogue, or telemetry to a cloud service.
- Text generation is optional; fixed local dialogue works without it.
- NervePet is text-only: no audio generation, speech synthesis, or playback.

## Validation

The current CI runs:

```sh
./run.sh --simtest
./run.sh --behaviortest
./run.sh --pettest
python3 tools/entropy_report.py --check --max 60
```

The 39 headless pet checks include bounded intention gates, spatial exploration
memory, feedback after missed autonomous play, personality-dependent idle
micro-animation, compact prompt grounding, and a deterministic six-hour
life-state replay. Headless tests do not replace live desktop testing or
real-model latency/quality measurements.

## Deliberate next steps

1. Independently persist additional pets only after a stable multi-pet identity
   and migration model exists.
2. Extend world affordances only when the full sensory → connectome → body
   path remains intact.
3. Add a readable Life Observatory for recent episodes and motivation history.
4. Benchmark existing tiny GGUF models before considering any quantized
   replacement; compare size, RSS, latency, throughput, and text quality.
5. Keep the pet free to be quiet. More dialogue or more motion is not
   automatically more lifelike.
