# ModelLens

[![Django 5.1](https://img.shields.io/badge/Django-5.1-111111?logo=django&logoColor=F5C518)](https://www.djangoproject.com/)
[![Model comparison](https://img.shields.io/badge/model-comparison-F5C518?labelColor=111111)](generator/catalog.py)
[![Replicate](https://img.shields.io/badge/Replicate-provider-111111?labelColor=F5C518)](https://replicate.com/)
[![Text-to-image](https://img.shields.io/badge/text--to--image-63_models-F5C518?labelColor=111111)](#what-you-can-compare)
[![MIT license](https://img.shields.io/badge/license-MIT-111111?labelColor=F5C518)](LICENSE)

Compare 106 image-generation, text, and image-analysis models side by side in a Django app with account history and encrypted provider keys.

**[Live demo](https://modellens-demo.vercel.app/)** — browse all 106 catalog models and compare the bundled sample outputs in your browser. The demo uses illustrative samples only: it makes no provider calls and uses no credits, and models without a bundled sample say so. **Run it locally** — follow the [quick start](#quick-start-local) below; live comparisons use your own provider keys.

![How ModelLens works: swipe through model cards, pick up to four, and compare their results side by side](docs/how-it-works.gif)

## What you can compare

Pick a mode, choose up to four models, and send them all the same prompt:

- **Image generation** — 63 models, including Nano Banana 3, GPT Image 2.6 Sunburst, FLUX 3, Seedream 5 Pro, Imagen 4 Ultra/Fast, Ideogram 4.5, Kling V4, Wan 2.7, Recraft, and Qwen Image.
- **Text** — 39 models, including GPT-5.4 / 5.2, Claude Fable 5.2 and Opus 5.5, Gemini 4 Carbon, DeepSeek V4.1 Flash / V4 Pro / V3.1, Qwen3 235B, Llama, Granite, and GPT-OSS.
- **Image analysis** — 20 models. Paste a public HTTPS image link and compare how each model answers your question about it.

Latest-model note (live-checked 22 Dec 2026): every Replicate catalog ID was read live with a Replicate key. 36 IDs returned 404 — including GPT-6.3 Astra, Grok 4.6/4.7, Claude Sonnet/Haiku 5.5 and Opus/Sonnet 5.6, Gemini 4 Neon/Hydrogen, Gemini Helium, Qwen4, Kimi K3/K3.1 Pro, Mistral 5/Large 4, GLM-5.3/5.4, MiniMax-M4, Amazon Ergo, and the older GPT-5 Mini/Nano and Stable Diffusion 3.5 Large entries — and Imagen 4 predictions returned 410 (no longer available). Those 37 entries were removed and replaced with 32 models whose Replicate endpoints were read live (200) with input schemas checked the same day, so all 87 Replicate IDs in the catalog now exist on Replicate. DeepSeek runs through DeepSeek's own API (V4.1 Flash and V4 Pro; V4.1 Pro has no release date yet, so it is not listed), DeepSeek's two API IDs (`deepseek-flash`, `deepseek-v4-pro`) and the Cloudflare Workers AI IDs were checked against provider model catalogs on 22 Dec 2026: 13 of 14 Cloudflare IDs were listed, the retired Llama 3.2 3B entry was replaced with GLM-5.3, DeepSeek on Cloudflare was updated to V4.1 Flash 1214, and GPT-OSS 20B, FLUX.2 Klein 9B, and Phoenix 1.0 were added, for 17 Cloudflare entries and 106 models total.

**Not live-verified yet:** 57 models are labeled "Not live-verified yet" in the catalog. Their endpoints exist (or, for Cloudflare/DeepSeek, are wired from provider docs), but prediction smoke tests on 22 Dec 2026 were blocked by Replicate 402 (insufficient credit), so no model was marked live-verified from that check. Add Replicate credit and rerun the smoke tests to verify them.

Open **Browse models** to search the current mode. Some models work in more than one mode. The full allowlist of models and provider IDs lives in the [model catalog](generator/catalog.py).

## How it works

1. **Browser.** The sample demo shows bundled samples. A signed-in live run sends your prompt, selected models, and any image link to Django.
2. **Django.** The app validates the request (prompt length, model/mode match, public HTTPS image links) and creates one job per model. Browser status checks advance the queue and poll providers — there is no separate worker process.
3. **Providers.** Django sends the same prompt to each model through Replicate, DeepSeek, or Cloudflare Workers AI. If a provider rate-limits a model, ModelLens waits for the provider's retry delay and tries again automatically.
4. **Comparison board.** Results appear side by side. Your account keeps the run history, and a failed or canceled model can be retried without rerunning the others.

Provider keys you add under **Provider settings** are stored encrypted on the server (Fernet, keyed from the Django secret), and run history is scoped to your account. Runs are rate-limited per account (10 starts or retries per hour by default).

## Answer analysis (text and image-analysis runs)

When at least two models in a text or image-analysis run succeed, the
comparison response includes an `analysis` block computed locally in
[`generator/analysis.py`](generator/analysis.py): per-model word/sentence
counts, lexical diversity, Flesch reading ease, pairwise term-frequency
cosine and Jaccard similarity, and a consensus score (mean similarity to
the other answers) naming the most consensus and most divergent answers.

Limits: this is **lexical** similarity — it measures whether models
used similar wording, not whether any answer is correct. Two models can
agree on a wrong answer and score high; a correct answer phrased
differently scores low. Use it to spot disagreement worth reading, not as
a quality ranking. Image runs and single-answer runs omit the block.

Local performance is measured in [BENCHMARKS.md](BENCHMARKS.md)
(`python benchmarks/bench_analysis.py`): analyzing four ~500-word answers
took a median 3.71 ms on the benchmark machine — provider latency, not
analysis, dominates a live run.

## Run your own prompts

Run the app locally (see [quick start](#quick-start-local)), create an account, and connect your keys in **Provider settings**:

- **Cloudflare Workers AI** can run image and text comparisons within the daily Workers Free allowance. Add your Account ID and Workers AI token in **Provider settings**, then choose **Cloudflare only** in the model picker. [Cloudflare setup](https://developers.cloudflare.com/workers-ai/get-started/rest-api/)
- **Replicate** powers image generation and most text and image-analysis models.
- **DeepSeek** needs its own key to run the DeepSeek model.

Providers may charge for live requests according to the plan on your account.

## Quick start (local)

Requires Python 3.12 or newer.

```bash
git clone https://github.com/durgaprasad-mr/ModelLens.git
cd ModelLens
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

export DJANGO_DEBUG=1
export REPLICATE_API_TOKEN=your-token   # optional; add keys for providers you want to call
# export DEEPSEEK_API_TOKEN=your-token  # optional, for DeepSeek

python manage.py migrate
python manage.py runserver
```

Then open `http://127.0.0.1:8000/`. Without provider keys the app still runs; live comparisons ask for a key instead of calling a provider.

Run the tests (provider calls are mocked, so no keys or network are needed):

```bash
DJANGO_DEBUG=1 python manage.py test
DJANGO_DEBUG=1 python manage.py check
python benchmarks/bench_analysis.py
```

For Docker Compose, Railway, and every environment setting, see the [deployment guide](DEPLOYMENT.md).

## Limitations

- Live runs use your own provider keys, and providers may charge per request. Cloudflare's free allowance and Replicate/DeepSeek credits are outside ModelLens's control.
- Only models in the [catalog](generator/catalog.py) can run — there is no way to type in an arbitrary model ID.
- Image analysis needs a public HTTPS image link; local files and private or login-walled URLs are rejected.
- Result image links from providers can expire. Cloudflare image results are cached server-side for up to one hour and can expire sooner.
- The queue advances while a browser tab polls for status; closing the tab pauses progress on unfinished models until you open the comparison again.
- AI-generated answers and images can be inaccurate. Review them before relying on or sharing them.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports and small, tested fixes are welcome — please never paste a real provider key into an issue or pull request.

## License

MIT. See [LICENSE](LICENSE).
