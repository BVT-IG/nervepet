# Changelog

## 1.7.0 — 2026-12-26

### Fixed Pythia-only package

- Bundle only Pythia-70M; remove LoafLM-10M, BeeLLM-Somnia 13M and DistilGPT2-82M from the package and code paths.
- Hide the tray AI dialogue toggle and AI model submenu; AI dialogue is now fixed and starts automatically.
- Remove model switching code and the model menu; keep only the fixed Pythia prompt path.
- Update README, Chinese README, architecture, design, parity, packaging and AI docs.
- Reduce headless checks to 38 with the Pythia-only test set.

## 1.6.1 — 2026-12-24

### DistilGPT2 label and compatibility

- Expose the bundled Databricks-finetuned DistilGPT2 GGUF as `DistilGPT2-82M` in the model menu and UI.
- Preserve the existing `databricks` profile/key and file name for backward compatibility.
- Add the `distilgpt2` selection key; both keys resolve to the same model file.
- Update the user-facing docs, packaging notice, and CLI version.
- Add a regression check that both model keys resolve.

## 1.6.0 — 2026-12-24

### Fourth fixed dialogue model

- Add the user-requested `pranil00/ONIX-pythia-70m-GGUF` model as `Pythia-70M`
  (Q8_0, Apache-2.0, context 2048).
- Add it to the fixed model list, tray AI model switcher, detection/needle
  logic, and prompt path.
- Bundle the model and its license notice in the single `.deb`.
- Add a regression test for Pythia-70M detection, context, and compact prompt.
- Strip XML-like tag artifacts (for example `</intl>`) from all free-model replies.
- Keep LoafLM-10M as the default; all four models remain local text-only
  alternatives with no model import or ONNX.

## 1.5.0 — 2026-12-24

### Third fixed dialogue model

- Add the user-requested `QuantFactory/distilgpt2-finetuned-databricks-GGUF`
  model as `Databricks-82M` (Q4_K_M, Apache-2.0, context 1024).
- Add it to the fixed model list, the tray AI model switcher, the model
  detection/needle logic, and the prompt path.
- Bundle the model and its license notice in the single `.deb`.
- Keep LoafLM-10M and BeeLLM-Somnia 13M as the default/tiny options; the
  82 MB third model is an explicit user choice.
- Add a regression test for Databricks detection, context, and compact prompt.

## 1.4.0 — 2026-12-24

### Digital-life loop

- Add a deterministic motivation planner in `nervepet/pet/motivation.py` that
  turns needs and motivation scores into explainable, bounded intentions.
- Gate autonomous intentions on sustained idle time, body state, carrying,
  target availability, safety, and energy pressure.
- Preserve the legacy `autonomous_intent()` API; movement remains under the
  existing FlyWire connectome and body state machine.
- Close the autonomous play loop: intentions have bounded lifetimes, catches are
  rewarded, and missed attempts gently affect boredom, frustration, and
  playfulness.
- Cancel autonomous play on user return or carry without penalizing the pet.
- Make exploration spatially novel using saved exploration positions and four
  safe screen-edge waypoints; ordinary play keeps its nearby target.
- Record successful exploration as a spatial episodic memory and allow later
  dialogue to retrieve the discovery.
- Add the `curious` dialogue group used for successful exploration bubbles.
- Clear autonomous-toy state in `clear_sugar()`.

### Behavior and visual boundary

- Add a deterministic six-hour replay check for bounded state, exact
  reproducibility, snapshot round-trips, and personality-distinct motivation.
- Add personality-driven idle micro-animation: curiosity/caution/stress affect
  subtle tilt, playfulness affects tiny idle bounce, and breathing is visible
  while awake and asleep. This is personality-driven body language, not a
  neural signal; the neural-visual firewall remains.
- Keep LoafLM-10M and BeeLLM-Somnia 13M as the default tiny voice models; do
  not grow the default footprint for generic chat capability.
- Make free speech more characterful with short personality/emotion impulses
  and high-entropy sampling within a small token budget.
- Add a compact, always-present personality/mood cue to tiny-model prompts.
- Keep NervePet text-only: no audio generation, speech synthesis, or playback.

### Documentation

- Add a detailed architecture reference covering the connectome/body boundary,
  needs, affect, personality, motivation gates, spatial novelty, episodic
  memory, text-only tiny-model dialogue, renderer behavior, persistence, and
  test limitations.
- Correct digital-life, renderer, AI, and parity documentation to match the
  implementation.
- Clarify that only play/explore are autonomous actions today; other motivation
  scores are observational, not implemented behaviors.
- Update bilingual README, contribution guide, design, and entropy docs for
  38 headless checks.

### Engineering

- Split long procedural head and wing renderers into helpers without changing
  drawing order or appearance; no function exceeds 80 lines.
- Add a CI engineering-entropy budget of 60; current score is 31.55 (87.6%
  below the 253.65 baseline).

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
