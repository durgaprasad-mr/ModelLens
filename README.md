# ModelLens

**[Open the hosted ModelLens demo](https://modellens-production.up.railway.app/)**

ModelLens gives the same prompt to up to four AI models and displays their results side by side. The hosted demo works in mobile and desktop browsers, with sample comparisons for all three modes available without signing in.

| Mode | What you can compare |
| --- | --- |
| Image | Text-to-image outputs from 24 models, including Google's Nano Banana family, GPT Image, FLUX, Grok Imagine, Seedream, Recraft, Krea, and Ideogram. |
| Text | Answers from 23 models, including Claude, Gemini, OpenAI GPT, DeepSeek, Llama, and Granite. |
| Image analysis | Written answers about the same image from 18 models. Paste a public HTTPS image link and ask Claude, Gemini, GPT, DeepSeek, or Granite Vision a question about it. |

The categories share some models. The searchable picker shows the full catalog for the active mode. Image prompts can include textures, layouts, lighting, and other details. The optional **Seamless material texture** example is under **Prompt examples**.

## Hosted demo and live runs

- **Try the demo** to view sample results, search the catalogs, and test blind comparisons with sample models.
- **Create an account** for live runs and saved history. Add your own API keys in **Provider settings**. Replicate powers image generation and most text and image analysis models. DeepSeek uses a separate DeepSeek API key.
- The providers may charge the account associated with each configured key. The hosted app stores personal keys encrypted on the server and scopes comparison history to the signed-in account.

[Open ModelLens](https://modellens-production.up.railway.app/) · [Replicate API keys](https://replicate.com/account/api-tokens) · [DeepSeek API keys](https://platform.deepseek.com/api_keys)

## Architecture

```mermaid
flowchart TD
    Browser["ModelLens in your browser"]
    Demo["Public demo · sample results"]
    Django["Django · validate and queue"]
    Data["Database · accounts and runs"]
    Replicate["Replicate · start and poll"]
    DeepSeek["DeepSeek · chat completion"]
    Board["Comparison board"]
    Browser --> Demo --> Board
    Browser -->|Signed-in live run| Django
    Django <-->|Save and read| Data
    Django <-->|Paced submissions| Replicate
    Django <-->|Text and image analysis| DeepSeek
    Django -->|Status and saved outputs| Board
```

A live comparison creates one database record and one job per chosen model. As the browser checks status, Django submits queued predictions at a paced rate and checks running predictions. Temporary provider throttling delays retries. Each result or error is saved independently, so retrying a failed model keeps the other results.

- [Catalog](generator/catalog.py) lists provider model IDs, supported modes, and input settings.
- [Provider adapters](generator/providers.py) translate prompts and image links into each API's request format and normalize results.
- [Run services](generator/services.py) manage prediction starts, polling, retries, and status aggregation.
- [Account views](generator/account.py) and [data models](generator/models.py) handle sign-in, provider key settings, and per-account history.

The hosted Railway service runs Django and Gunicorn with persistent storage. Docker Compose provides a separate PostgreSQL and Redis setup. See the [deployment guide](DEPLOYMENT.md).

## Run locally

Use this setup if you want to develop ModelLens on your computer. The link at the top of this page opens the hosted version from your phone.

1. Create a Python 3.12+ virtual environment and install dependencies.

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

   On Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`.

2. Configure local development and set a key for any provider you want to call.

   ```bash
   export DJANGO_DEBUG=1
   export REPLICATE_API_TOKEN="your-replicate-token"
   # Optional for DeepSeek
   export DEEPSEEK_API_TOKEN="your-deepseek-token"
   ```

   In PowerShell, use `$env:DJANGO_DEBUG="1"` and the same `$env:` syntax for provider keys.

3. Start Django.

   ```bash
   python manage.py migrate
   python manage.py runserver
   ```

4. On the computer running Django, open the local address `http://127.0.0.1:8000/`.

### Environment settings

- `REPLICATE_API_TOKEN` and `DEEPSEEK_API_TOKEN` configure providers for self-hosting. A blank value means that provider still needs a key for live runs. On the hosted site, visitors enter their own keys in **Provider settings**.
- `DJANGO_SECRET_KEY` is required when debug mode is off. Local development with `DJANGO_DEBUG=1` can use the built-in development value.
- `DJANGO_ALLOWED_HOSTS` defaults to localhost addresses. Set your service's hostnames when self-hosting.
- `RATE_LIMIT_PER_HOUR` defaults to 10 run starts or retries per account on the hosted app, with an IP-based limit for the local configuration and original owner.
- `REDIS_URL` configures a shared cache for multi-worker deployments. With a single worker, Django can use its in-process cache.

Keep real keys and deployment credentials in your local environment, your hosting platform's secret settings, or the hosted app's private **Provider settings**.

## Tests

```bash
DJANGO_DEBUG=1 python manage.py test
DJANGO_DEBUG=1 python manage.py check
```

## License

MIT. See [LICENSE](LICENSE).
