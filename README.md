# ModelLens

[![Django 5.2](https://img.shields.io/badge/Django-5.2-111111?logo=django&logoColor=F5C518)](https://www.djangoproject.com/)
[![106 models](https://img.shields.io/badge/models-106-F5C518?labelColor=111111)](#what-you-can-compare)
[![Live demo](https://img.shields.io/badge/demo-live-111111?labelColor=F5C518)](https://modellens-demo.vercel.app/)
[![MIT license](https://img.shields.io/badge/license-MIT-111111?labelColor=F5C518)](LICENSE)

**Compare AI models side by side.** Send one prompt to up to four models and see their image, text, or image-analysis results on one board.

**[Try the live demo](https://modellens-demo.vercel.app/)** — browse all 106 models with sample results, no sign-up or API key needed. To run your own prompts, [run it locally](#quick-start) with your provider keys.

![How ModelLens works: swipe through model cards, pick up to four, and compare their results side by side](docs/how-it-works.gif)

## What you can compare

| Mode | Models | Examples |
| --- | ---: | --- |
| Image generation | 63 | Nano Banana 3, GPT Image 2.6, FLUX 3, Seedream 5 Pro, Imagen 4, Ideogram 4.5, Kling V4, Wan 2.7, Recraft, Qwen Image |
| Text | 39 | GPT-5.4, Claude Fable 5.2, Claude Opus 5.5, Gemini 4 Carbon, DeepSeek V4.1 Flash, Qwen3 235B, Llama, GPT-OSS |
| Image analysis | 20 | Paste a public HTTPS image link and compare how each model answers your question about it |

That is **106 unique models** in total — some work in more than one mode, so the rows add up to more than 106. The full list lives in the [model catalog](generator/catalog.py).

## How it works

1. **Pick** a mode and up to four models.
2. **Send** one prompt — Django validates it and creates one job per model.
3. **Providers run it** — Replicate, DeepSeek, or Cloudflare Workers AI, with automatic retry if a provider rate-limits you.
4. **Compare** the results side by side. Your account keeps the history, and a failed model can be retried on its own.

For text and image-analysis runs, ModelLens also scores how much the answers agree (wording similarity and a consensus pick) — useful for spotting disagreement, not a correctness ranking. Details in [BENCHMARKS.md](BENCHMARKS.md).

On the hosted site, provider keys you add are stored encrypted on the server and history is private to your account. Locally, keys stay in your environment and history is stored in your local database.

## Quick start

Requires Python 3.12+.

```bash
git clone https://github.com/durgaprasad-mr/ModelLens.git
cd ModelLens
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

export DJANGO_DEBUG=1
# Add keys for the providers you want to call (or put them in a .env file):
export REPLICATE_API_TOKEN=your-replicate-key
export DEEPSEEK_API_TOKEN=your-deepseek-key
export CLOUDFLARE_ACCOUNT_ID=your-cloudflare-account-id
export CLOUDFLARE_API_TOKEN=your-cloudflare-token
python manage.py migrate
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. The local run is single-user: no account
to create, and keys come from the environment variables above —

- **Replicate** — image generation and most text / image-analysis models
- **Cloudflare Workers AI** — image and text within the daily free allowance
- **DeepSeek** — its own key for DeepSeek models

Accounts and the **Provider settings** page are part of the hosted
configuration; see the [deployment guide](DEPLOYMENT.md).

No keys yet? The app still runs — live comparisons will ask for a key instead of calling a provider. Providers may charge per request on your own account.

Run the tests (provider calls are mocked — no keys or network needed):

```bash
DJANGO_DEBUG=1 python manage.py test
```

Docker, Railway, and all environment settings: [deployment guide](DEPLOYMENT.md).

## Good to know

- The live demo shows **sample results**, not live model output — it makes no provider calls and uses no credits.
- The catalog was checked against provider listings on 22 Dec 2026; 57 models are labeled "Not live-verified yet" because their live prediction smoke test has not run yet.
- Only catalog models can run — arbitrary model IDs are not accepted.
- Image analysis needs a public HTTPS image link; local files and private URLs are rejected.
- Provider result links can expire, and AI outputs can be wrong — review before relying on them.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports and small, tested fixes are welcome — never paste a real provider key into an issue or pull request.

## License

MIT. See [LICENSE](LICENSE).
