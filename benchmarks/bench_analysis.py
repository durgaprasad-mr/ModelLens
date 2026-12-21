"""Measured micro-benchmarks for ModelLens' local (non-provider) work.

No Django settings, network, or provider keys needed: the analysis and
catalog modules are imported directly. Run:

    python benchmarks/bench_analysis.py            # table
    python benchmarks/bench_analysis.py --json     # machine-readable

Numbers are medians over repeated runs on whatever machine executes this;
they say nothing about provider latency, which dominates live comparisons.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


analysis = _load("modellens_analysis", "generator/analysis.py")
catalog = _load("modellens_catalog", "generator/catalog.py")

PARAGRAPH = (
    "The harbor gauge reported a steady rise through the morning tide. "
    "Operators compared the sensor reading against the manual staff gauge, "
    "checked the telemetry relay for delayed packets, and logged the "
    "difference before the next scheduled transmission window opened. "
)
# Four ~500-word answers with overlapping but distinct wording.
OUTPUTS = [
    {"key": f"model-{i}", "name": f"Model {i}",
     "text": (PARAGRAPH * 12) + (" ".join(f"variant{i} detail{j}" for j in range(40)))}
    for i in range(4)
]


def bench(label: str, fn, iterations: int, repeats: int = 7) -> dict:
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        for _ in range(iterations):
            fn()
        samples.append((time.perf_counter() - start) / iterations * 1000)
    return {
        "benchmark": label,
        "iterations_per_repeat": iterations,
        "median_ms_per_op": round(statistics.median(samples), 4),
        "min_ms_per_op": round(min(samples), 4),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    result = analysis.analyze_outputs(OUTPUTS)
    assert result and len(result["pairs"]) == 6, "benchmark fixture must analyze cleanly"
    rows = [
        bench("analyze_outputs: 4 answers, ~500 words each", lambda: analysis.analyze_outputs(OUTPUTS), 200),
        bench("text_stats: one ~500-word answer", lambda: analysis.text_stats(OUTPUTS[0]["text"]), 1000),
        bench("tokenize: one ~500-word answer", lambda: analysis.tokenize(OUTPUTS[0]["text"]), 1000),
        bench("catalog mode filter: all models", lambda: [
            key for key, model in catalog.MODEL_CATALOG.items()
            if catalog.model_supports_mode(model, "text")
        ], 1000),
    ]
    payload = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "catalog_models": len(catalog.MODEL_CATALOG),
        "results": rows,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Python {payload['python']} on {payload['platform']}")
        print(f"Catalog models: {payload['catalog_models']}")
        for row in rows:
            print(f"{row['benchmark']:<52} median {row['median_ms_per_op']:>8.4f} ms/op"
                  f"  (min {row['min_ms_per_op']:.4f}, n={row['iterations_per_repeat']}x7)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
