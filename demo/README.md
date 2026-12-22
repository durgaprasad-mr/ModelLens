# ModelLens static demo

A no-credit live demo of the ModelLens comparison board. It lists every model
in the catalog and shows the bundled illustrative sample outputs from
`generator/demo.py` — it makes no provider calls and uses no API keys or
credits. Models without a bundled sample say so instead of showing an
invented output, and models labeled "Not live-verified yet" in the catalog
keep that label here.

`models.json` is generated from the Django catalog and samples:

```bash
python scripts/build_demo.py
```

The demo UI mirrors the Django app workspace exactly (same `app.css`,
valley backdrop, two-column comparison board, selected-models panel).
Sample photos and the valley backdrop are referenced from
`static/generator/` in this repository (raw GitHub URLs).

Deploy this folder as a static site (for example, a Vercel project with root
directory `demo`). For live comparisons with your own prompts and provider
keys, run the Django app — see the quick start in the repository README.
