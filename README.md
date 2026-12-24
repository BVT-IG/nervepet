# NervePet

**A Linux desktop pet driven by a real 668-neuron FlyWire connectome.**

[English](README.md) | [简体中文](README.zh-CN.md)

[![Tests](https://github.com/BVT-IG/nervepet/actions/workflows/tests.yml/badge.svg)](https://github.com/BVT-IG/nervepet/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Data: CC BY-NC 4.0](https://img.shields.io/badge/Data-CC%20BY--NC%204.0-lightgrey.svg)](DATA_LICENSE.md)

![NervePet: 咕咕 and 初代小飞](docs/img/skins.png)

NervePet is an open-source desktop companion for Linux. It is not a looping
animation: a leaky integrate-and-fire (LIF) simulation of a real 668-neuron
subset of the adult *Drosophila melanogaster* brain wiring diagram runs at
1 kHz, and the pet's movements are produced by that circuit. A separate
companionship layer turns firing rates into mood, dialogue, and a journal, but
it never fabricates an escape or a body-state transition.

This is a scientifically grounded, deliberately small model. The project is
useful both as a desktop toy and as a readable, reproducible example of
connecting a real connectome simulation to an interactive application.

## Highlights

- **A real circuit, not a script.** 668 neurons and 18,968 signed FlyWire
  synapses, simulated at 1 kHz. The giant-fibre (GF) escape pathway is driven
  by LC4/LPLC2 loom detection, with the ≈4 ms first-spike latency preserved
  from the upstream model.
- **Observable science.** The brain window shows 23,210 reconstructed soma
  positions. Clicking a region injects current into the nearest circuit
  neurons; clicking GF makes the pet escape through the real pathway.
- **Local, private, text-only AI.** Four fixed text models, LoafLM-10M, BeeLLM-Somnia 13M,
  DistilGPT2-82M and Pythia-70M, run through a bundled `llama-server`. Output is only text
  bubbles and a local journal: no audio generation, speech synthesis, or playback.
  A compact trait/mood cue keeps each tiny model grounded in its current inner state. There is no model import,
  no ONNX, no telemetry, no account, and no external network access (model requests use localhost only).
- **A body worth looking at.** Built-in characters 咕咕 and 初代小飞 are drawn
  procedurally with cairo. Blinks, breathing, and subtle idle posture now reflect
  the pet's learned curiosity, caution, playfulness, and stress. Custom characters
  combine body, head, eyes, four legs, tail, wings, pattern, and accessory parts.
- **Companionship that accumulates.** Petting, treats, and play raise mood and
  bond, unlock achievements, and write a local journal that is saved
  atomically.
- **An explainable digital-life layer.** Needs, affect, and personality evolve
  from observed body state, idle time, and real interactions. The primary pet's
  state persists in its profile; low-risk play or exploration affordances may
  appear after sustained inactivity and safety/energy gates. Exploration targets
  favor locations far from remembered discoveries; only play and explore are
  currently autonomous actions, and the 668-neuron circuit still owns movement.
- **Reproducible checks.** Two upstream-derived simulation suites plus 40
  headless pet tests protect the neural/body parity and the interaction layer.

## Quick start

Requirements: Ubuntu 24.04+ (X11, or Wayland through XWayland), Python 3.10+,
GTK 3, and the system packages listed below. No GPU is required.

```sh
sudo apt install python3-numpy python3-cairo python3-xlib python3-gi \
                 python3-pil gir1.2-ayatanaappindicator3-0.1 fonts-noto-cjk
```

Run from a checkout:

```sh
./run.sh
```

The launcher clears snap-editor GTK environment conflicts; prefer `./run.sh`
over calling `python3 -m nervepet` directly from a snap-packaged terminal.
See [CONTRIBUTING.md](CONTRIBUTING.md) for the full setup and verification
workflow.

Release artifacts, when published, are available on the
[Releases](https://github.com/BVT-IG/nervepet/releases) page. To build
the single `.deb` locally (it bundles the four GGUF models and `llama-server`):

```sh
./packaging/build_linux.sh
```

The source repository intentionally does not store model weights. The release
package does, under the notices in [docs/AI_DIALOGUE.md](docs/AI_DIALOGUE.md).

## Use it

| Action | Result |
|---|---|
| Left-click the pet | Pet it. Mood, bond, and a short reaction. |
| Drag | Carry it; it lands and settles. |
| Right-click | Small context menu. |
| Ctrl + right-click | Place a star cookie at the cursor. |
| Click a cookie / bubble | Remove it; the pet may find it through its odour field. |
| Tray → Brain | Open the live connectome viewer; click to stimulate. |
| Tray → Journal | Open the local journal and live neural readouts. |
| Tray → Character Studio | Build a custom character from parts; manage recovery. |
| Tray → AI Models | Switch between LoafLM-10M, BeeLLM-13M, DistilGPT2-82M and Pythia-70M. |
| Tray → AI Dialogue | Toggle local AI dialogue at runtime. |

Useful flags:

```sh
./run.sh --no-llm          # force the fixed Chinese dialogue bank
./run.sh --brain           # open the brain window at startup
./run.sh --skin fly        # start with 初代小飞
./run.sh --skin capybara   # start with 咕咕
./run.sh --pettest         # headless companion checks (40)
```

## How it works

```text
cursor / clock / idle / odour
          │  sensory currents
          ▼
668-neuron LIF circuit at 1 kHz
          │  firing rates, GF spikes
          ▼
Fly state machine: walk, groom, feed, sleep, fly
          │  pose + state
          ▼
PetRenderer (cairo)       PetSoul (mood, dialogue, journal)
```

The scientific core is in `nervepet/simcore/` and `nervepet/body/`. The pet
layer (`nervepet/pet/`) and platform layer (`nervepet/platform/`) sit on top.
The brain viewer uses 23,210 soma positions from FlyWire v783; the interactive
circuit itself uses 668 of those neurons. See
[docs/PARITY.md](docs/PARITY.md) for the measured real-versus-modelled split.

### Real circuit vs. modelled interaction

| Observation | Real connectome | Modelled / interactive layer |
|---|---|---|
| Startle escape | Giant fibre → escape motor neurons | — |
| Loom detection | LC4/LPLC2 + delayed inhibition | Cursor motion → loom current |
| Steering / walking | DNa01/DNa02, DNp09 | Odour and cursor bearing → sensory current |
| Grooming | DNg11 | — |
| Sleep / arousal | Circuit baseline and gating | Idle time, clock, stimulation |
| Cookie contact / feeding | DNa/DNp09 produce approach | Contact taste and satiety are modelled |
| Bubble pursuit | Same appetitive steering pathway | Bubble, reward, and play state are interactive |
| Petting, hearts, speech bubbles | — | Companionship layer; mood/bond and sensory gain only |
| GF ring/arc | Real GF spike (≈0.4 s visual) | — |

The simulation never fakes a GF spike or a body-state transition. The
interaction layer may scale sensory gain (for example, while being petted or
carried), but it does not choose "escape now" for the circuit.

## AI dialogue

The dialogue layer is intentionally separate from the body:

- AI chooses **what to say**, never what the body does.
- With AI enabled, roughly 75% of speech is free model output and 25% comes
  from the fixed Chinese bank. When AI is off or unavailable, the fixed bank
  is the fallback.
- A custom character can add a flat list of extra lines. Those lines join the
  same fixed-line pool and are drawn with equal probability; the shared 200+
  lines remain reachable.
- Models are fixed and bundled in the release package: LoafLM-10M (default,
  license `other`, project owner confirmed use), BeeLLM-Somnia 13M
  (Apache-2.0), the user-requested DistilGPT2-82M
  (`distilgpt2-finetuned-databricks` Q4_K_M, Apache-2.0), and the
  user-requested Pythia-70M (ONIX `pythia-70m-Q8_0`, Apache-2.0), all run by
  llama.cpp on `127.0.0.1`.
- The AI does not write to the simulation, drive legs or wings, or trigger GF.
  No telemetry is sent anywhere.

See [docs/AI_DIALOGUE.md](docs/AI_DIALOGUE.md) for model cards, sampling,
licensing, and privacy details.

## Digital life

A separate, explicitly modelled layer (`nervepet/pet/life.py`) gives the primary
pet a slow internal state:

- **Needs:** hunger, energy pressure, curiosity, comfort, social need, boredom,
  and safety pressure.
- **Affect:** valence, arousal, stress, curiosity, attachment, confidence, and
  frustration, updated with inertia and bounded to `[0, 1]`.
- **Personality:** curiosity, sociability, caution, activity, persistence, and
  playfulness; small clamped changes follow repeated real interactions.
- **Episodic and spatial memory:** salient events record context, outcome,
  importance, and state snapshots; successful exploration also remembers the
  reached desktop location in the existing local profile JSON.
- **Autonomous intention:** a deterministic motivation planner weighs needs,
  applies safety/energy/idle gates, and emits an explainable, bounded intention
  for either a nearby play bubble or a spatially novel exploration target.
  Odour sensing still drives the real DNa/DNp09 pathway; the circuit remains
  authoritative for movement. Other motivation scores are observational only.

The digital-life layer is **not** a claim that the 668-neuron circuit contains
mammalian-style emotions or consciousness. It does not set `Fly.state`, fake a
giant-fibre spike, or override locomotion. The older `Profile.mood` remains a
coarse display/chatter value; `life_state.emotions` is the richer modelled
affect. The primary persistent pet owns the saved life state; additional
temporary pets use transient life models. See
[docs/DIGITAL_LIFE.md](docs/DIGITAL_LIFE.md) for details and limits, and
[docs/ARCHITECTURE.zh-CN.md](docs/ARCHITECTURE.zh-CN.md) for the full architecture.

## Character system

Built-in characters are **咕咕** (capybara) and **初代小飞** (the original fly).
The fly is locked. 咕咕 can be hidden and restored.

Custom characters are assembled from independent parts:

- body: 6 shapes
- head: 6 shapes
- eyes: 8 styles
- legs: 6 styles (always four leg slots, driven by the 668-neuron gait)
- tail: 7 styles
- wings: 6 styles
- pattern: 8 styles
- accessory: 7 styles

Cute, dark, and abstract are **attributes of individual parts**, not whole-
character presets. A custom character can mix them freely. Characters are
stored as JSON under `~/.local/share/nervepet/characters/`; deleted custom
characters go to a bounded recovery station (12 items / 8 MB). See
[docs/PET_DESIGN.md](docs/PET_DESIGN.md) for the data model and design.

## Tests and reproducibility

```sh
./run.sh --simtest          # 6 circuit invariants
./run.sh --behaviortest     # 21 simulation-to-body checks
./run.sh --pettest          # 40 headless pet checks
python3 tools/entropy_report.py --check --max 60
python3 tools/bench_runtime.py
```

The simulation and body suites are seeded by default (`DEFAULT_SEED =
20260821`) so failures are reproducible. `--pettest` runs without a display or
GTK and covers journals, achievements, petting/feeding/play, dialogue,
modular parts, migration, recovery, custom lines, and the neural-visual
boundary. CI runs all three suites on Ubuntu. See
[docs/REFACTOR.md](docs/REFACTOR.md) for the engineering-entropy metric and
the current result.

## Scientific scope and limitations

NervePet is **not** a whole-brain simulation, a biophysical Hodgkin–Huxley
model, or a learning system. Its scope is deliberately narrow:

- The interactive circuit is a 668-neuron subset of FlyWire v783; the brain
  viewer's 23,210 somas are a larger anatomical reference set. The full
  FlyWire connectome is much larger.
- Neurons are leaky integrate-and-fire units at 1 kHz, not detailed
  compartmental models. Synaptic weights and morphology are simplified.
- Sensory transduction, contact taste, satiety, play rewards, and the pet's
  behavioural state machine are modelled around the circuit.
- The two dialogue models are very small character models. Their output is
  often random or nonsensical by design; they are not assistants.
- The digital-life needs, affect, personality, and episodic memory are
  modelled above the circuit; they are not properties of the 668 neurons.
- The characters are original procedural art inspired by popular animal
  characters; they are not official assets and are not affiliated with any
  rights holder.
- The Linux desktop layer uses X11/XWayland and GTK. Windows is not currently
  supported; see [docs/WINDOWS.md](docs/WINDOWS.md) for the backend work that
  would be required.

The code is MIT-licensed. The FlyWire-derived data under `upstream/data/` is
**CC BY-NC 4.0** and is therefore for non-commercial use; see
[DATA_LICENSE.md](DATA_LICENSE.md). Model licenses are documented separately.

## Architecture and design references

- [Detailed architecture and digital-life reference (简体中文)](docs/ARCHITECTURE.zh-CN.md)
- [Digital-life model, planner, memory and safety gates](docs/DIGITAL_LIFE.md)
- [Tiny text models, sampling, fallback and privacy](docs/AI_DIALOGUE.md)
- [Renderer, character parts and visual/behavior boundaries](docs/PET_DESIGN.md)
- [Upstream parity and regression coverage](docs/PARITY.md)
- [Engineering entropy and runtime efficiency](docs/REFACTOR.md)
- [Windows port status and required backend work](docs/WINDOWS.md)

## Project layout

```text
nervepet/
├── simcore/          # FlyWire data loader, LIF simulation, signal builder
├── body/             # fly state machine and gait model
├── pet/              # skins, parts, characters, profile, soul, life, dialogue, AI
├── render/           # cairo pet/brain/cookie renderers
├── platform/         # Linux overlay, GTK windows, tray, desktop senses
├── world/            # odour field and treats/toys
├── tests/            # simtest, behaviortest, pettest
├── app.py            # runtime wiring and main loop
└── cli.py            # command-line entry points
packaging/            # .deb and launcher
docs/                 # design, parity, AI, Windows, refactor notes
tools/                # art generation, benchmarks, entropy report, checks
upstream/             # untouched macOS reference implementation
```

## Data, licenses, and citation

- **Code:** MIT; see [LICENSE](LICENSE).
- **FlyWire-derived data:** CC BY-NC 4.0; see
  [DATA_LICENSE.md](DATA_LICENSE.md) and `upstream/data/`.
- **Dialogue models:** LoafLM-10M (`other`; project owner confirmed use),
  BeeLLM-Somnia 13M (Apache-2.0), DistilGPT2-82M
  (`distilgpt2-finetuned-databricks` Q4_K_M, Apache-2.0), and Pythia-70M
  (ONIX `pythia-70m-Q8_0`, Apache-2.0). llama.cpp is MIT. Details and notices are in
  [docs/AI_DIALOGUE.md](docs/AI_DIALOGUE.md).

If you use this work, please cite the FlyWire publications:

- Dorkenwald, S. et al. *Neuronal wiring diagram of an adult brain.*
  Nature 634, 124–138 (2024).
- Schlegel, P. et al. *Whole-brain annotation and multi-connectome cell
  typing of Drosophila.* Nature 634, 139–152 (2024).

The macOS reference project is
[DenisSergeevitch/desktop-fly](https://github.com/DenisSergeevitch/desktop-fly),
preserved unmodified under `upstream/`. The Linux port lives in this
repository. NervePet is not an official FlyWire or Janelia project.

## Contributing

Contributions are welcome from developers, neuroscientists, designers, and
anyone who wants a more honest desktop pet. Please read
[CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

Good contributions include:

- a new modular character part, or a clearer part renderer;
- a bug fix with a focused regression check;
- a documented improvement to the real-versus-modelled boundary;
- a reproducibility or packaging improvement;
- accessible documentation or a translation.

Please do not edit `upstream/`; it is the parity reference. Keep the
"presentation must not fabricate neural events" invariant. Run the three test
suites and the entropy report before submitting.

## Acknowledgements

NervePet builds on the open FlyWire connectome data and on the original
DesktopFly project by Denis Shiryaev. It also thanks everyone who reports a
bug, writes a test, draws a part, or improves an explanation. The project is
maintained in public and is intended to be readable, testable, and useful to
the people who study or simply enjoy small living systems.

---

**One-sentence summary:** a desktop pet whose escape, steering, walking, and
grooming are produced by a real 668-neuron connectome running at 1 kHz, wrapped
in a local, privacy-respecting companionship layer.
