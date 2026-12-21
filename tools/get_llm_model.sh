#!/usr/bin/env bash
# Download the two optional tiny dialogue models for NervePet:
#   LoafLM-10M F32  (cat companion, upstream license: other, 41 MB)
#   BeeLLM-Somnia 13M Q8_0 (bee companion, Apache-2.0, 14 MB)
set -euo pipefail
DEST="${NERVEPET_MODEL_DIR:-$HOME/.local/share/nervepet/models}"
BEE_OUT="$DEST/BeeLLM-13M-Somnia-Q8_0.gguf"
LOAF_OUT="$DEST/LoafLM-10M-F32.gguf"
BEE_MIRROR="https://hf-mirror.com/Sauers/BeeLLM-Somnia/resolve/main/BeeLLM-13M-Somnia-Q8_0.gguf"
BEE_HF="https://huggingface.co/Sauers/BeeLLM-Somnia/resolve/main/BeeLLM-13M-Somnia-Q8_0.gguf"
BEE_SHA="692c37356b159fd5ee402c9fda79332f174b76d584c799589b017ef800a03002"
LOAF_MIRROR="https://hf-mirror.com/exnivo/LoafLM-10M/resolve/main/LoafLM-10M-F32.gguf"
LOAF_HF="https://huggingface.co/exnivo/LoafLM-10M/resolve/main/LoafLM-10M-F32.gguf"
LOAF_SHA="8255358b776541d0e5ac4e8221f0eddaf28c62e9fc1647b2ec2798dcf2cff8ce"

mkdir -p "$DEST"

fetch() {
    local label="$1" out="$2" sha="$3" mirror="$4" hf="$5"
    if [ -f "$out" ] && echo "$sha  $out" | sha256sum -c - >/dev/null 2>&1; then
        echo "model already present: $out"
        return 0
    fi
    echo "Downloading $label ..."
    if ! curl -L --fail --retry 5 --retry-delay 3 --continue-at - -o "$out" "$mirror"; then
        echo "mirror failed, trying Hugging Face ..." >&2
        curl -L --fail --retry 5 --retry-delay 3 --continue-at - -o "$out" "$hf"
    fi
    echo "$sha  $out" | sha256sum -c -
    echo "Installed: $out"
}

fetch "BeeLLM-Somnia 13M (about 14 MB)" "$BEE_OUT" "$BEE_SHA" "$BEE_MIRROR" "$BEE_HF"
fetch "LoafLM-10M (about 41 MB)" "$LOAF_OUT" "$LOAF_SHA" "$LOAF_MIRROR" "$LOAF_HF"
