#!/bin/bash
# Launch NervePet with a clean environment.
# See tools/desnap.sh — snap-packaged editors may export conflicting GTK vars.
set -u
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

PY=python3
if [ -x "$DIR/.venv/bin/python" ]; then
    PY="$DIR/.venv/bin/python"
fi

# Optional offline dependency tree (not committed): .deps/python (site-packages)
# and .deps/lib (shared libraries, including blas/ and lapack/).  This lets the
# app run on a machine where the system numpy package is unavailable.
DEPS=()
if [ -d "$DIR/.deps/python" ]; then
    DEPS+=("PYTHONPATH=$DIR/.deps/python${PYTHONPATH:+:$PYTHONPATH}")
    DEPS+=("LD_LIBRARY_PATH=$DIR/.deps/lib:$DIR/.deps/lib/blas:$DIR/.deps/lib/lapack${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}")
fi

if ! ./tools/desnap.sh env "${DEPS[@]}" "$PY" -c 'import numpy, cairo, gi, Xlib, PIL' >/dev/null 2>&1; then
    echo "NervePet needs the Python packages listed in README Requirements:" >&2
    echo "  sudo apt install python3-numpy python3-cairo python3-xlib python3-gi \\" >&2
    echo "                   python3-pil gir1.2-ayatanaappindicator3-0.1 fonts-noto-cjk" >&2
    echo "  (or provide an offline dependency tree in .deps/)" >&2
    exit 1
fi

exec ./tools/desnap.sh env "${DEPS[@]}" "$PY" -m nervepet "$@"
