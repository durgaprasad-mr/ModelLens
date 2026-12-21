# ModelLens

[![Django 5.1](https://img.shields.io/badge/Django-5.1-111111?logo=django&logoColor=F5C518)](https://www.djangoproject.com/)
[![Model comparison](https://img.shields.io/badge/model-comparison-F5C518?labelColor=111111)](generator/catalog.py)
[![Replicate](https://img.shields.io/badge/Replicate-provider-111111?labelColor=F5C518)](https://replicate.com/)
[![Text-to-image](https://img.shields.io/badge/text--to--image-26_models-F5C518?labelColor=111111)](#what-you-can-compare)
[![MIT license](https://img.shields.io/badge/license-MIT-111111?labelColor=F5C518)](LICENSE)

Compare image-generation, text, and image-analysis models side by side in a Django app with account history and encrypted provider keys.

**[Visit the live demo](https://modellens-production.up.railway.app/)** — the public demo compares bundled sample outputs and needs no account or API key.

![How ModelLens works: swipe through model cards, pick up to four, and compare their results side by side](docs/how-it-works.gif)

## What you can compare

Pick a mode, choose up to four models, and send them all the same prompt:

- **Image generation** — 26 models, including Nano Banana, GPT Image, FLUX, and Seedream.
- **Text** — 25 models, including Claude, Gemini, GPT, DeepSeek, and Llama.
- **Image analysis** — 18 models. Paste a public HTTPS image link and compare how each model answers your question about it.

Open **Browse models** to search the current mode. Some models work in more than one mode. The full allowlist of models and provider IDs lives in the [model catalog](generator/catalog.py).

## How it works

1. **Browser.** The public demo shows bundled samples. A signed-in live run sends your prompt, selected models, and any image link to Django.
2. **Django.** The app validates the request (prompt length, model/mode match, public HTTPS image links) and creates one job per model. Browser status checks advance the queue and poll providers — there is no separate worker process.
3. **Providers.** Django sends the same prompt to each model through Replicate, DeepSeek, or Cloudflare Workers AI. If a provider rate-limits a model, ModelLens waits for the provider's retry delay and tries again automatically.
4. **Comparison board.** Results appear side by side. Your account keeps the run history, and a failed or canceled model can be retried without rerunning the others.

Provider keys you add under **Provider settings** are stored encrypted on the server (Fernet, keyed from the Django secret), and run history is scoped to your account. Runs are rate-limited per account (10 starts or retries per hour by default).

## Run your own prompts

Create an account on the hosted app and connect your keys in **Provider settings**:

- **Cloudflare Workers AI** can run image and text comparisons within the daily Workers Free allowance. Add your Account ID and Workers AI token, then choose **Cloudflare only** in the model picker. [Cloudflare setup](https://developers.cloudflare.com/workers-ai/get-started/rest-api/) · [ModelLens provider settings](https://modellens-production.up.railway.app/account/replicate/#cloudflare-title)
- **Replicate** powers image generation and most text and image-analysis models.
- **DeepSeek** needs its own key to run the DeepSeek model.

Providers may charge for live requests according to the plan on your account.

## Quickstart (local)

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
