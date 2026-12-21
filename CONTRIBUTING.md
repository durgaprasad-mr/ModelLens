# Contributing to ModelLens

Thanks for helping. Small, tested changes are the easiest to review and merge.

## Set up

Requires Python 3.12 or newer.

```bash
git clone https://github.com/durgaprasad-mr/ModelLens.git
cd ModelLens
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
export DJANGO_DEBUG=1
python manage.py migrate
python manage.py runserver
```

You do not need any provider API key to develop or run the tests — provider calls are mocked in the test suite. If you want to try live runs locally, set `REPLICATE_API_TOKEN`, `DEEPSEEK_API_TOKEN`, or the Cloudflare variables in your shell (see [DEPLOYMENT.md](DEPLOYMENT.md)). Never commit a real key, and never paste one into an issue or pull request.

## Run the checks

Before opening a pull request, make sure all of these pass:

```bash
DJANGO_DEBUG=1 python manage.py test
DJANGO_DEBUG=1 python manage.py check
DJANGO_DEBUG=1 python manage.py makemigrations --check --dry-run
```

CI runs the same checks on every push and pull request.

## Where things live

- `generator/catalog.py` — the allowlist of models, their provider IDs, modes, and input settings. Adding a model means adding a catalog entry here; nothing outside the catalog can run.
- `generator/providers.py` — Replicate, DeepSeek, and Cloudflare adapters. They normalize results and turn provider errors into safe, user-displayable messages.
- `generator/services.py` — the run queue, polling, rate-limit retries, and result serialization.
- `generator/views.py` — request validation, rate limiting, history, and account-scoped result access.
- `generator/account.py` and `generator/credentials.py` — signup, provider-key settings, and encrypted key storage.
- `generator/tests.py` — the test suite. New behavior needs a test; mock provider HTTP calls instead of hitting real APIs.

## Pull requests

- Keep each pull request to one change, and say what you tested in the description.
- Add or update tests for behavior changes, especially around validation, polling, retries, rate limits, history scoping, and encrypted keys.
- If you add a model, include its catalog entry and make sure the mode counts in the README still match.
- Do not weaken the request validation (prompt limits, model allowlist, public HTTPS image links) or the account scoping of history and keys.

## Reporting bugs

Open an issue with what you did, what you expected, and what happened instead. Include the mode and model names if a comparison misbehaved, but remove any API keys, prompts you consider private, and image links you do not want public.
