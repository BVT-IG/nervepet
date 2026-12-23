## Unreleased

- Split long procedural head and wing renderers into smaller helpers without changing drawing order or appearance; the engineering entropy score falls to 31.55 (87.6% below baseline), with no long functions.


- Make autonomous exploration spatially novel: select the least-visited of four safe edge waypoints using the pet's saved exploration episodes; ordinary play keeps its nearby target.
- Keep the same modeled odour-to-connectome path and add a deterministic waypoint-selection regression check.


- Add a compact, always-present personality/mood cue to tiny-model prompts, grounding text in the pet's current inner state without expanding the context budget substantially.
- Add regression coverage for stable trait and mood grounding.


- Add a deterministic six-hour digital-life replay check for bounded state, exact reproducibility, persistence round-trips, and personality-distinct motivation.
- Keep NervePet text-only: no audio generation, speech synthesis, or sound playback subsystem.


- Add personality-driven idle micro-animation: curiosity/caution/stress affect subtle tilt, playfulness affects tiny idle bounce, and breathing is visible while awake and asleep.
- Add headless coverage that checks personality changes alter the idle pose.

## Unreleased

- Record successful autonomous exploration as a spatial episodic memory, including the reached desktop coordinates.
- Learn a small curiosity/persistence update from exploration and allow later dialogue to retrieve the actual discovery.
- Add a regression check for spatial discovery persistence.

## Unreleased

- Close the autonomous play loop: intentions now have bounded lifetimes, successful catches are rewarded, and missed attempts gently update boredom, frustration and playfulness.
- User return/carry interruption cancels autonomous play without penalizing the pet.
- Add a regression check for learning from missed autonomous play.

## Unreleased

- Keep LoafLM-10M and BeeLLM-Somnia 13M as the default tiny voice models; do not grow the default footprint for generic chat capability.
- Make free speech more characterful with short personality/emotion impulses and high-entropy sampling, allowing harmless mistakes, tangents, dream fragments and nonsense.
- Add regression coverage for the tiny-model sampling budget and prompt path.

# Changelog

## Unreleased

- Add a deterministic motivation planner that turns existing needs and motivation scores into explainable, bounded intentions.
- Gate autonomous intentions on sustained idle time, body state, carrying state, target availability, safety pressure, and energy pressure.
- Preserve the legacy `autonomous_intent()` API and keep movement under the existing FlyWire connectome and body state machine.
- Add headless regression coverage and document the intention-planning boundary.

## 1.3.0 — 2026-12-23

### Digital life

- Add an explainable needs / affect / personality model in
  `nervepet/pet/life.py`.
- Persist the primary pet's `life_state` in the existing atomic profile JSON.
- Record salient episodes with context, outcome, importance, and state
  snapshots in episodic memories.
- Add bounded, gradual personality learning and per-event memory cooldowns.
- Show needs and the dominant motivation in the Journal.
- Add optional inner-life and stored-memory context to local dialogue.
- Add low-risk autonomous play after sustained inactivity, using a stationary
  non-edible bubble as an environmental affordance. The real DNa/DNp09 pathway
  still drives steering and walking.

### Fixes and integration

- Respect the petting throttle before updating digital-life state; rapid
  clicking can no longer farm needs/affect.
- Clear autonomous bubbles when the user returns or starts carry/play; do not
  silently convert them into the cursor-following play mode.
- Document the scope of legacy `Profile.mood` versus `life_state.emotions`,
  primary-pet persistence, and the current meaning of `explore`.
- Update the bilingual README, contribution guide, design, and entropy docs.

### Performance

- Fuse sugar concentration/contact/attractant sensing into one stable pass
  while preserving the original formulas.
- Compact particle and sugar-drop lists in place, preserving identity/order.
- Hoist the invariant LIF firing-rate coefficient out of the hot loop.

## 1.2.2

- Merge custom character dialogue lines into the global 203-line fixed pool
  instead of replacing it; all shared lines remain reachable.
- Add the single model-bundled Linux package and bilingual project
  documentation.

## 1.2.1

- Add flat per-character exclusive dialogue lines.
- Keep randomize/reset from clearing them.

## 1.2.0

- Remove ONNX and model import; bundle fixed LoafLM-10M and BeeLLM-Somnia 13M.
- Reduce built-ins to 咕咕 and 初代小飞; add modular part-based characters and
  automatic migration of older custom characters.
