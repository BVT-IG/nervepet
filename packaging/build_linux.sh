#!/usr/bin/env bash
# Build the single model-bundled Ubuntu .deb.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
VERSION="$(awk -F'"' '/^version = /{print $2; exit}' pyproject.toml)"
FULL_VERSION="${VERSION}+models"
LLAMA_BIN="${LLAMA_BIN:-$HOME/llama.cpp/build/bin}"
LLAMA_SERVER="${LLAMA_SERVER:-$LLAMA_BIN/llama-server}"
MODEL_SRC="${MODEL_SRC:-$HOME/model/sauers/models/BeeLLM-Somnia/BeeLLM-13M-Somnia-Q8_0.gguf}"
LOAF_MODEL_SRC="${LOAF_MODEL_SRC:-$HOME/.local/share/nervepet/models/LoafLM-10M-F32.gguf}"
DATABRICKS_MODEL_SRC="${DATABRICKS_MODEL_SRC:-$HOME/Downloads/nervepet-models/distilgpt2-finetuned-databricks.Q4_K_M.gguf}"
PYTHIA_MODEL_SRC="${PYTHIA_MODEL_SRC:-$HOME/Downloads/nervepet-models/pythia-70m-Q8_0.gguf}"
OUT="$ROOT/dist"
BUILD="$ROOT/build/package"
rm -rf "$BUILD"
mkdir -p "$OUT"

copy_app() {
    local dest="$1"
    install -d "$dest/usr/lib/python3/dist-packages"
    cp -a nervepet "$dest/usr/lib/python3/dist-packages/"
    find "$dest/usr/lib/python3/dist-packages/nervepet" -type d -name __pycache__ -prune -exec rm -rf {} +
    find "$dest/usr/lib/python3/dist-packages/nervepet" -type d -exec chmod 755 {} +
    find "$dest/usr/lib/python3/dist-packages/nervepet" -type f -exec chmod 644 {} +
    install -d "$dest/usr/lib/python3/dist-packages/nervepet/data"
    cp -a upstream/data/brain_points.json upstream/data/circuit.json \
          upstream/data/DATA_LICENSE.md "$dest/usr/lib/python3/dist-packages/nervepet/data/"
    chmod 644 "$dest/usr/lib/python3/dist-packages/nervepet/data/"*
    install -d "$dest/usr/bin" "$dest/usr/share/applications" \
              "$dest/usr/share/icons/hicolor/512x512/apps" \
              "$dest/usr/share/doc/nervepet/docs/img" \
              "$dest/usr/share/doc/nervepet/tools"
    install -m 755 packaging/linux/nervepet "$dest/usr/bin/nervepet"
    install -m 644 packaging/linux/nervepet.desktop "$dest/usr/share/applications/nervepet.desktop"
    install -m 644 packaging/linux/nervepet.png "$dest/usr/share/icons/hicolor/512x512/apps/nervepet.png"
    install -m 644 README.md README.zh-CN.md LICENSE DATA_LICENSE.md "$dest/usr/share/doc/nervepet/"
    install -m 644 docs/AI_DIALOGUE.md docs/DIGITAL_LIFE.md docs/WINDOWS.md docs/REFACTOR.md \
           "$dest/usr/share/doc/nervepet/docs/"
    cp -a docs/img/. "$dest/usr/share/doc/nervepet/docs/img/"
    install -m 755 tools/get_llm_model.sh "$dest/usr/share/doc/nervepet/tools/"
}

copy_llm() {
    local dest="$1"
    for required in "$LLAMA_SERVER" "$MODEL_SRC" "$LOAF_MODEL_SRC" "$DATABRICKS_MODEL_SRC" "$PYTHIA_MODEL_SRC"; do
        if [ ! -f "$required" ]; then
            echo "missing required file: $required" >&2
            exit 1
        fi
    done
    install -d "$dest/usr/share/nervepet/models" \
              "$dest/usr/lib/nervepet/llm/lib" \
              "$dest/usr/share/doc/nervepet"
    cp -a "$MODEL_SRC" "$dest/usr/share/nervepet/models/"
    cp -a "$LOAF_MODEL_SRC" "$dest/usr/share/nervepet/models/"
    cp -a "$DATABRICKS_MODEL_SRC" "$dest/usr/share/nervepet/models/"
    cp -a "$PYTHIA_MODEL_SRC" "$dest/usr/share/nervepet/models/"
    cp -a "$LLAMA_SERVER" "$dest/usr/lib/nervepet/llm/llama-server"
    cp -a "$LLAMA_BIN"/libllama-server-impl.so \
          "$LLAMA_BIN"/libllama-common.so* "$LLAMA_BIN"/libllama.so* \
          "$LLAMA_BIN"/libmtmd.so* "$LLAMA_BIN"/libggml.so* \
          "$LLAMA_BIN"/libggml-base.so* "$LLAMA_BIN"/libggml-cpu.so* \
          "$dest/usr/lib/nervepet/llm/lib/"
    chmod 755 "$dest/usr/lib/nervepet/llm/llama-server"
    install -m 644 /usr/share/common-licenses/Apache-2.0 \
          "$dest/usr/share/doc/nervepet/MODEL_LICENSE-APACHE-2.0"
    install -m 644 packaging/LOAF_LM_NOTICE.txt \
          "$dest/usr/share/doc/nervepet/MODEL_NOTICE-LoafLM-10M.txt"
    install -m 644 packaging/DISTILGPT2_MODEL_NOTICE.txt \
          "$dest/usr/share/doc/nervepet/MODEL_NOTICE-DistilGPT2-82M.txt"
    install -m 644 packaging/PYTHIA_MODEL_NOTICE.txt \
          "$dest/usr/share/doc/nervepet/MODEL_NOTICE-Pythia-70M.txt"
    install -m 644 "$HOME/llama.cpp/LICENSE" \
          "$dest/usr/share/doc/nervepet/LLAMA_CPP_LICENSE"
}

DEBROOT="$BUILD/deb-root"
copy_app "$DEBROOT"
copy_llm "$DEBROOT"
mkdir -p "$DEBROOT/DEBIAN"
SIZE="$(du -sk "$DEBROOT" | cut -f1)"
cat > "$DEBROOT/DEBIAN/control" <<CONTROL
Package: nervepet
Version: $FULL_VERSION
Section: games
Priority: optional
Architecture: amd64
Installed-Size: $SIZE
Depends: python3 (>= 3.10), python3-gi, python3-cairo, python3-numpy, python3-pil, python3-xlib, gir1.2-gtk-3.0, gir1.2-ayatanaappindicator3-0.1, fonts-noto-cjk, libssl3t64, libgomp1, libzstd1, zlib1g
Maintainer: NervePet contributors <nervepet@localhost>
Homepage: https://github.com/BVT-IG/nervepet
Description: living FlyWire connectome desktop pet with fixed tiny models
 NervePet is a desktop pet driven by a real 668-neuron FlyWire
 connectome simulation at 1 kHz. It bundles its fixed character
 models, LoafLM-10M, BeeLLM-Somnia 13M, DistilGPT2-82M and Pythia-70M, and
 a local llama-server runtime. Models are not user-imported; only these are
 selectable.
CONTROL
dpkg-deb --root-owner-group --build "$DEBROOT" "$OUT/nervepet_${FULL_VERSION}_amd64.deb"
(cd "$OUT" && sha256sum "nervepet_${FULL_VERSION}_amd64.deb" > SHA256SUMS)
echo "Built:"
ls -lh "$OUT/nervepet_${FULL_VERSION}_amd64.deb" "$OUT/SHA256SUMS"
