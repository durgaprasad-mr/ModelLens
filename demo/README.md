# ModelLens demo

Comparison board for the full ModelLens catalog (106 models), with two
honest modes:

- **Live (BYOK):** paste your own Replicate token and Run executes the
  selected Replicate models (87 of 106) for real, side by side, on your
  credits. Cards show Live/Failed plus latency. The token is kept in page
  memory only, forwarded by `api/run.js` to Replicate for that one run,
  and never stored, logged, or included in history/share links.
  Cloudflare/DeepSeek catalog models show labelled samples here.
- **Sample:** without a token, Run shows illustrative sample cards
  (bundled samples from `generator/demo.py`, rotated for models without
  their own), clearly marked Sample — not live outputs.

Extra features: editable prompts, blind comparison, run history saved in
the browser (localStorage, no token), and share links encoding the
prompt, models, and result summary. Models labelled "Not live-verified
yet" keep that label until a real run succeeds for that exact model.

`models.json` is generated from the Django catalog and samples:

```bash
python scripts/build_demo.py
```

Deploy this folder on Vercel (root directory `demo`); `api/run.js` is a
serverless function. Tests: `node --test demo/tests/run.test.mjs`.
