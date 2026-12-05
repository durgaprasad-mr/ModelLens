# ModelLens

**[Visit ModelLens](https://modellens-production.up.railway.app/)**

Open the public demo on your phone or computer to compare sample outputs. The demo requires no account or API key.

## What you can compare

- **Image generation** has 26 models, including Nano Banana, GPT Image, FLUX, and Seedream.
- **Text** has 25 models, including Claude, Gemini, GPT, DeepSeek, and Llama.
- **Image analysis** has 18 models. Paste a public HTTPS image link to compare how models answer a question about it in a live run.

Open **Browse models** to search the current mode and select up to four models per comparison. Some models are available in more than one mode.

## Run your own prompts

Create an account and connect your keys in **Provider settings**. Cloudflare Workers AI can run image and text comparisons within the daily Workers Free allowance. Add your Account ID and Workers AI token and choose **Cloudflare only** in the model picker. [Cloudflare setup](https://developers.cloudflare.com/workers-ai/get-started/rest-api/) · [ModelLens provider settings](https://modellens-production.up.railway.app/account/replicate/#cloudflare-title)

Replicate powers image generation and most text and image analysis models. Add a DeepSeek key if you want to run DeepSeek. Providers may charge for live requests according to the plans on their accounts.

## Architecture

1. **Browser.** The public demo displays bundled samples. A signed-in live run sends your prompt, selected models, and any image link to Django.
2. **Django.** The app validates the request and creates a separate job for each model. Browser status checks advance the queue and collect results.
3. **Model providers.** Django sends the same prompt to each model through the selected provider. It waits before retrying a temporarily rate-limited model.
4. **Comparison board.** Results appear side by side. Your account keeps the run history, so you can retry a failed model and keep the other results.

Railway runs Django with Gunicorn and a persistent database. The hosted app stores personal provider keys encrypted on the server and limits access to run history by account.

## Development and deployment

See the local setup, Docker Compose, and environment settings in the [deployment guide](DEPLOYMENT.md).

The supported modes and provider model IDs are listed in the [model catalog](generator/catalog.py).

## License

MIT. See [LICENSE](LICENSE).
