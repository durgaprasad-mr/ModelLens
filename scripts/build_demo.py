#!/usr/bin/env python3
"""Regenerate demo/models.json from the Django catalog and bundled samples.

The static demo in demo/ makes no provider calls. It lists every catalog
model and shows an illustrative sample card for each one (bundled samples
from generator/demo.py, rotated in demo/app.js for models without their
own). Run after changing the catalog or samples:

    python scripts/build_demo.py
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "model_lens_project.settings")
os.environ.setdefault("DJANGO_DEBUG", "1")

import django  # noqa: E402

django.setup()

# Plain storage so sample image URLs resolve without a collectstatic manifest.
from django.conf import settings  # noqa: E402

settings.STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

from generator.catalog import MODEL_CATALOG, MODES, model_developer, model_supports_mode  # noqa: E402
from generator.demo import sample_comparisons  # noqa: E402
from generator.views import PROVIDER_LABELS  # noqa: E402


# Sample photos live in the repo under static/generator/demo/; the static
# demo references them there instead of duplicating binaries.
RAW_BASE = "https://raw.githubusercontent.com/durgaprasad-mr/ModelLens/main/static/generator/demo"


def _local_image(static_url: str) -> str:
    return f"{RAW_BASE}/{Path(static_url).name}"


def build() -> dict:
    samples = sample_comparisons()
    for example in samples.values():
        if "source_image" in example:
            example["source_image"] = _local_image(example["source_image"])
        for output in example["outputs"].values():
            if "images" in output:
                output["images"] = [_local_image(url) for url in output["images"]]

    models = []
    for key, model in MODEL_CATALOG.items():
        provider = model.get("provider", "replicate")
        models.append({
            "key": key,
            "name": model["name"],
            "description": model["description"],
            "category": model["category"],
            "developer": model_developer(model),
            "provider": provider,
            "provider_name": PROVIDER_LABELS[provider],
            "modes": [mode for mode in MODES if model_supports_mode(model, mode)],
            # False = explicitly labeled not live-verified in the catalog.
            # None = no label either way; the demo never claims verification.
            "live_verified": model.get("live_verified"),
            # Every supported mode gets an illustrative sample card in the demo.
            "has_sample": {mode: model_supports_mode(model, mode) for mode in MODES},
        })

    return {
        "note": "Illustrative samples only. This demo makes no provider calls and uses no credits.",
        "counts": {
            "total": len(models),
            **{mode: sum(mode in m["modes"] for m in models) for mode in MODES},
        },
        "models": models,
        "samples": samples,
    }


def main() -> None:
    demo_dir = ROOT / "demo"
    demo_dir.mkdir(parents=True, exist_ok=True)
    data = build()
    (demo_dir / "models.json").write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote demo/models.json: {data['counts']}")


if __name__ == "__main__":
    main()
