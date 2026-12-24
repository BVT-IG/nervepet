# Contributing to NervePet

Thank you for helping the neural desktop pet. Contributions are welcome from
developers, neuroscientists, designers, packagers, technical writers, and
translators.

The macOS original
[`DenisSergeevitch/desktop-fly`](https://github.com/DenisSergeevitch/desktop-fly)
is kept verbatim in `upstream/` and must not be edited: it is the parity
reference for `simcore/` and `body/`. The Linux port and the pet layer live
under `nervepet/`.

## Set up and run

```sh
sudo apt install python3-numpy python3-cairo python3-xlib python3-gi \
                 python3-pil gir1.2-ayatanaappindicator3-0.1 fonts-noto-cjk
./run.sh
```

For headless work no display is required:

```sh
./run.sh --simtest          # 6 circuit invariants
./run.sh --behaviortest     # 21 simulation-to-body checks
./run.sh --pettest          # 40 headless pet checks
python3 tools/entropy_report.py
python3 tools/bench_runtime.py
```

Run all three suites after changing simulation, body, soul, character, or
rendering code. The core suites are seeded by default so failures are
reproducible; `--pettest` is deterministic and headless. The headless suites
cannot verify compositor stacking, XShape hit regions, pointer grabs, the tray,
or GTK widget layout; changes to those areas also need a live desktop test.

NervePet is Linux-only at present. A Windows build would first need a native
Win32/Qt window, tray, and input backend; PyInstaller alone is not enough. See
[`docs/WINDOWS.md`](docs/WINDOWS.md).

## Architecture

| Layer | Path | Responsibility |
|---|---|---|
| Connectome | `nervepet/simcore/` | FlyWire data, 1 kHz LIF, signal builder |
| Body | `nervepet/body/` | Fly state machine and gait |
| Companionship | `nervepet/pet/` | skins, parts, characters, profile, soul, digital life, AI |
| Presentation | `nervepet/render/` | cairo pet, brain, cookie, and text rendering |
| Platform | `nervepet/platform/` | X11/GTK overlay, tray, windows, desktop senses |
| Wiring | `nervepet/app.py`, `nervepet/cli.py` | runtime, controls, flags |

The pet layer is not in upstream. See
[`docs/PET_DESIGN.md`](docs/PET_DESIGN.md) for its design and
[`docs/PARITY.md`](docs/PARITY.md) for the measured real-versus-modelled split.

## Invariants to protect

- **Presentation must not decide behaviour.** `PetSoul` and renderers may read
  `Fly` state and firing rates; they must not set `FLYING`, fake a GF spike, or
  inject a body-state transition. The interaction layer may scale sensory gain
  (loom during petting/play, carrying). Do not add continuous neural visuals:
  no aura, pulse ring, body shake, pupil/gaze change, breathing/stride
  modulation, or wing flutter. The only neural-like visual is the transient
  giant-fibre electric ring/arc, driven by a real GF spike, lasting about
  0.4 s.
- **Dialogue is context, not a neural signal.** `pet/soul.py` may quote live
  rates in a bubble, but it never feeds a line back into the simulation.
  Custom character lines join the fixed-line pool; they must not replace the
  shared 207-line bank or change AI's role.
- **Digital life is modelled above the connectome.** `pet/life.py` may propose
  a low-risk environmental affordance, but it may not set `Fly.state`, fake a
  giant-fibre spike, or bypass the DNa/DNp09 pathway. The primary pet's
  `life_state` persists in its profile; additional temporary pets use
  transient models. Fast repeated petting must respect the same throttle as
  bond/statistics.
- **Keep the taste boundary honest.** The 668-neuron circuit has no gustatory
  pathway. Cookie approach uses real DNa/DNp09; contact/feeding and play
  rewards are modelled. Document any change to that split.
- **Do not edit `upstream/`.** It is the parity reference.
- **Legs stay honest.** Custom four-legged characters use four leg slots driven
  by `Pose.legs` from the 668-neuron gait. The original fly keeps its analytic
  six-leg renderer.
- **Set the overlay's input shape after `map-event`.** GDK rewrites it while
  mapping, which otherwise makes the window swallow clicks. Suppress the
  substrate tap when a click lands on a pet, or petting will startle it through
  the giant fibre.
- **No GI/cairo bridge.** Draw into a pycairo `ImageSurface`, blit through
  `GdkPixbuf`, and shape through XShape. CJK bubble text goes through Pillow
  (`render/text.py`).
- **The simulation runs on the GLib main loop.** There is no render thread.

## AI and character data

- AI is optional. The four fixed models are LoafLM-10M, BeeLLM-Somnia 13M, Databricks-82M and Pythia-70M;
  there is no model import or ONNX. `--no-llm` disables model speech. See
  [`docs/AI_DIALOGUE.md`](docs/AI_DIALOGUE.md) for licenses and behavior.
- A custom character is JSON built from modular parts. The files live under
  `~/.local/share/nervepet/characters/` and are validated by
  `pet/parts.py` and `pet/characters.py`. Deleted characters go to a bounded
  recovery station. Add a regression check for any new data field.
- Cute, dark, and abstract are per-part attributes, not whole-character
  presets. Do not reintroduce global style presets.
- The built-in cast is 咕咕 and 初代小飞. 咕咕 is hideable; 初代小飞 is locked.

## Art and character names

All in-repo character art is original procedural code. Do not import
copyrighted images, fonts, sprite sheets, or model weights. The characters are
fan-inspired; do not imply affiliation with any rights holder. Keep the data
license boundary clear: code is MIT; FlyWire-derived data under
`upstream/data/` is CC BY-NC 4.0.

## Packaging and verification tools

- Build the single Linux package with `./packaging/build_linux.sh`. It bundles
  the four fixed GGUF models and `llama-server`; build prerequisites and output
  paths are in [`packaging/README.md`](packaging/README.md).
- `tools/make_art.py` regenerates `docs/img/skins.png` and `docs/img/pets.gif`
  from production renderers. Regenerate artwork when rendering changes.
- `tools/entropy_report.py` prints the engineering-entropy index defined in
  [`docs/REFACTOR.md`](docs/REFACTOR.md); avoid regressions when adding code.
- `tools/flakiness.py` measures unseeded behaviour-test stability.
- `tools/shot.sh` and `tools/overlay_check.py` help with live compositor tests.

## Pull requests

Keep changes focused and explain the scientific or user-visible reason. Include
tests for behavior changes, update docs when a boundary changes, and mention
which suites were run. For algorithm or data changes, add measured evidence
rather than screenshots alone. Avoid changing the license or upstream files
without an explicit maintainer decision.

For security or credential issues, do not paste secrets into an issue or commit.
Report them privately to the repository owner.
