#!/usr/bin/env python3
"""Reproducible engineering-entropy report for the pet layer.

The upstream-derived ``simcore/`` and ``body/`` modules are parity-frozen and
excluded from the score.  ``tests/`` is excluded too (it is the guard, not the
optimised surface).

Metrics
-------
duplicate_ratio   repeated 6-line windows / all 6-line windows
dead_defs         functions/classes/methods never referenced by another symbol
unused_imports    imports whose bound name never appears in the module
long_functions    functions longer than 80 lines
max_function_lines / max_cc   the worst single function
entropy_index     weighted sum of the above (lower is better):

    E = 10*dead_defs + 5*unused_imports + 8*long_functions
        + 0.25*max_function_lines + 0.5*max_cc + 100*duplicate_ratio

Run from the repository root:
    python3 tools/entropy_report.py
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "nervepet"
SKIP_PARTS = {"tests", "__pycache__"}
# The connectome/body parity layer is deliberately kept verbatim.
PARITY_DIRS = {"simcore", "body"}
DEFAULT_MAX_ENTROPY = 60.0
# Public compatibility/query methods are intentionally callable by downstream users.
PUBLIC_API = {"concentration_at", "attractant_vector", "autonomous_intent"}

# Measured before the 2026-12 cleanup, with the same formula.  Keeping the
# baseline here makes the reduction reproducible instead of a number in prose.
BASELINE = {
    "dead_defs": 8,
    "unused_imports": 4,
    "long_functions": 9,
    "max_function_lines": 225,
    "total_cc": 1133,
    "avg_cc": 3.83,
    "max_cc": 50,
    "duplicate_ratio": 0.00398,
    "entropy_index": 253.65,
}


def files():
    for p in sorted(ROOT.rglob("*.py")):
        parts = set(p.parts)
        if parts & SKIP_PARTS or parts & PARITY_DIRS:
            continue
        yield p


def norm_lines(path: Path) -> list[str]:
    out = []
    for line in path.read_text().splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        s = re.sub(r"\s+", " ", s)
        out.append(s)
    return out


def measure() -> dict:
    paths = list(files())
    # ---- duplicated 6-line windows -------------------------------------
    width = 6
    windows: dict[tuple[str, ...], int] = {}
    total_windows = 0
    for p in paths:
        ls = norm_lines(p)
        for i in range(max(0, len(ls) - width + 1)):
            w = tuple(ls[i:i + width])
            total_windows += 1
            windows[w] = windows.get(w, 0) + 1
    duplicate_windows = sum(c - 1 for c in windows.values() if c > 1)
    duplicate_ratio = duplicate_windows / total_windows if total_windows else 0.0

    # ---- definitions, references, imports ------------------------------
    defs: list[tuple[str, str]] = []
    used: set[str] = set()
    exported: dict[Path, set[str]] = {}
    for p in paths:
        tree = ast.parse(p.read_text())
        exported[p] = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if not (node.name.startswith("__") and node.name.endswith("__")):
                    defs.append((node.name, p.name))
            elif isinstance(node, ast.Name):
                used.add(node.id)
            elif isinstance(node, ast.Attribute):
                used.add(node.attr)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "__all__":
                        try:
                            exported[p] = set(ast.literal_eval(node.value))
                        except Exception:
                            pass
            elif isinstance(node, ast.Import):
                for a in node.names:
                    used.add(a.asname or a.name.split(".")[0])
                    used.add(a.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                for a in node.names:
                    used.add(a.asname or a.name)
                    used.add(a.name)

    dead_defs = [d for d in defs if d[0] not in used and d[0] not in ("main", "run") and d[0] not in PUBLIC_API]

    unused_imports: list[tuple[str, str]] = []
    for p in paths:
        tree = ast.parse(p.read_text())
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        attrs = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        names |= exported.get(p, set())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    base = a.asname or a.name.split(".")[0]
                    if base not in names and base not in attrs:
                        unused_imports.append((base, p.name))
            elif isinstance(node, ast.ImportFrom) and node.module != "__future__":
                for a in node.names:
                    if a.name == "*":
                        continue
                    base = a.asname or a.name
                    if base not in names and base not in attrs:
                        unused_imports.append((base, p.name))

    # ---- function length + cyclomatic complexity ------------------------
    funcs: list[tuple[str, str, int, int]] = []
    for p in paths:
        tree = ast.parse(p.read_text())
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = getattr(node, "end_lineno", node.lineno) - node.lineno + 1
                cc = 1
                for n in ast.walk(node):
                    if isinstance(n, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try,
                                      ast.ExceptHandler, ast.IfExp, ast.With, ast.AsyncWith)):
                        cc += 1
                    elif isinstance(n, ast.BoolOp):
                        cc += len(n.values) - 1
                funcs.append((node.name, p.name, length, cc))
    long_funcs = [f for f in funcs if f[2] > 80]
    max_lines = max((f[2] for f in funcs), default=0)
    max_cc = max((f[3] for f in funcs), default=0)
    total_cc = sum(f[3] for f in funcs)
    score = (
        10 * len(dead_defs)
        + 5 * len(unused_imports)
        + 8 * len(long_funcs)
        + 0.25 * max_lines
        + 0.5 * max_cc
        + 100 * duplicate_ratio
    )
    reduction = (
        (BASELINE["entropy_index"] - score) / BASELINE["entropy_index"] * 100.0
        if BASELINE["entropy_index"] else 0.0
    )
    return {
        "files": len(paths),
        "nonblank_lines": sum(len(norm_lines(p)) for p in paths),
        "duplicate_windows": duplicate_windows,
        "total_windows": total_windows,
        "duplicate_ratio": round(duplicate_ratio, 5),
        "dead_defs": len(dead_defs),
        "dead_def_names": sorted(dead_defs),
        "unused_imports": len(unused_imports),
        "unused_import_names": sorted(unused_imports),
        "long_functions": len(long_funcs),
        "long_function_names": sorted((f[0], f[1], f[2]) for f in long_funcs),
        "max_function_lines": max_lines,
        "total_cc": total_cc,
        "avg_cc": round(total_cc / len(funcs), 2) if funcs else 0,
        "max_cc": max_cc,
        "entropy_index": round(score, 2),
        "baseline_entropy_index": BASELINE["entropy_index"],
        "entropy_reduction_pct": round(reduction, 1),
        "baseline": BASELINE,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Report or enforce pet-layer engineering entropy.")
    parser.add_argument("--check", action="store_true",
                        help="exit nonzero when the entropy index exceeds the budget")
    parser.add_argument("--max", type=float, default=DEFAULT_MAX_ENTROPY,
                        help=f"maximum allowed entropy index (default: {DEFAULT_MAX_ENTROPY})")
    args = parser.parse_args()
    report = measure()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.check and report["entropy_index"] > args.max:
        print(
            f"engineering entropy {report['entropy_index']:.2f} exceeds budget {args.max:.2f}",
            file=sys.stderr,
        )
        raise SystemExit(1)
