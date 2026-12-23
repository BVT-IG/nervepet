## Unreleased

### Documentation

- Add a detailed architecture reference covering the connectome/body boundary, needs, affect, personality, motivation gates, spatial novelty, episodic memory, text-only tiny-model dialogue, renderer behavior, persistence, and test limitations.
- Correct digital-life, renderer, AI, and parity documentation to match the current implementation.
- Clarify that only play/explore are autonomous actions today; other motivation scores are observational, not implemented behaviors.
- Explicitly document the text-only product scope: no audio, speech synthesis, or sound playback.

### Behavior and engineering

- Make autonomous exploration spatially novel using saved exploration episodes and four safe screen-edge waypoints.
- Add feedback from missed autonomous play and persist successful exploration coordinates.
- Add personality-driven idle micro-animation and compact inner-state cues for tiny-model text.
- Split long renderer methods and enforce a CI engineering-entropy budget of 60.0.
- Current measured entropy index: 31.55 (87.6% below the 253.65 baseline); 38 headless pet checks.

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
