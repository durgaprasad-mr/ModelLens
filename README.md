# ModelLens

**ModelLens** is a multi-model text-to-image comparison workbench. Submit one prompt to several image models in parallel, follow each prediction independently, and inspect the outputs in a side-by-side board.

> ModelLens is an independent project. ModelLens is not affiliated with or endorsed by MIRAGE or the authors of the linked research project. This implementation follows its own Django-based architecture and does not copy MIRAGE's source code or model catalog wholesale.

## What works

- Real Replicate prediction creation and status polling; the API token stays on the server.
- Nine allowlisted models and up to four per comparison.
- Prompt experiments for lettering, spatial instructions, materials, and visual storytelling.
- Blind comparison with shuffled results and a button to reveal model names.
- Parallel model starts and independent per-model success/failure states.
- Retry a failed model from the comparison board and keep the completed results.
- Persisted prompt/comparison history in Django's database.
- Responsive comparison board, image lightbox, and recent-run browsing.
- Prompt validation, per-IP hourly request throttling, HTTPS-only output URLs, and request-size limits.
- Django admin for inspecting runs and provider states.

## Stack

- Python 3.12+, Django 5.1, Requests
- Replicate predictions API
- SQLite for development; configure PostgreSQL and a shared cache for production
- Docker / Docker Compose

## How a comparison works

```mermaid
flowchart TD
    Prompt["One prompt and up to four selected models"] --> Create["Django saves the new comparison"]
    Create --> Predict["Replicate runs one prediction per model in parallel"]
    Predict --> Poll["Django fetches prediction status when the browser polls"]
    Poll --> Results["The browser displays model outputs side by side"]
    Poll --> History["Django saves statuses and image URLs in the comparison history"]
```

## Run locally

1. Create a Replicate API token at [Replicate](https://replicate.com/account/api-tokens).
2. Create and activate a virtual environment, then install dependencies:

   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
   pip install -r requirements.txt
   ```
3. Set configuration (do not commit secrets):

   ```bash
   export REPLICATE_API_TOKEN="your-token"
   export DJANGO_SECRET_KEY="replace-with-a-long-random-secret"
   export DJANGO_DEBUG=1
   ```
4. Apply migrations and run the development server:

   ```bash
   python manage.py migrate
   python manage.py runserver
   ```
5. Visit http://127.0.0.1:8000/.

On Windows PowerShell, use `$env:REPLICATE_API_TOKEN="your-token"`, `$env:DJANGO_SECRET_KEY="..."`, and `$env:DJANGO_DEBUG="1"`.

## Docker

Copy `.env.example` to `.env` and fill in `REPLICATE_API_TOKEN`, `DJANGO_SECRET_KEY`, and the database and Redis passwords. Then run:

```bash
docker compose up --build
```

Compose runs Gunicorn with PostgreSQL and Redis. See [deployment setup](DEPLOYMENT.md) for the health check and HTTPS configuration.

## Configuration

| Variable | Purpose | Default |
| --- | --- | --- |
| `REPLICATE_API_TOKEN` | Server-side Replicate credential (required for generation) | unset |
| `DJANGO_SECRET_KEY` | Django signing secret | development-only value |
| `DJANGO_DEBUG` | Django debug mode | `0` |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hosts | localhost addresses |
| `RATE_LIMIT_PER_HOUR` | Soft per-IP generation start limit | `10` |
| `REDIS_URL` | Shared cache for the generation rate limit | unset |

Never expose the Replicate token in browser JavaScript or commit it to the repository. Each selected model incurs provider usage/cost. The app warns users about provider costs; deployment owners should set billing limits and operate a shared cache (such as Redis) for effective rate limiting across processes. The default local-memory cache is not a distributed limiter.

## Models

The model catalog lives in `generator/providers.py`. Four entries use pinned Replicate versions and five use Replicate's official model endpoints. ModelLens sends the same `prompt` to each model and uses the provider's default settings. Official endpoints can change versions over time.

## Architecture

- `generator/providers.py`: provider API client, model allowlist, response normalization.
- `generator/services.py`: concurrent prediction starts, polling updates, request status aggregation.
- `generator/views.py`: JSON endpoints, validation, throttling, history.
- `generator/models.py`: persisted comparison and per-model generation records.
- `static/generator/`: accessible, responsive UI and asynchronous polling client.

Generation is asynchronous at the provider level: the POST endpoint starts predictions and returns their current state, while the browser polls the status endpoint. The web server does not hold a request open while diffusion runs. The current version polls from the client rather than running a separate worker; production-scale deployments should move polling/webhooks to a durable queue and use a shared database/cache.

## Production checklist

- Set `DJANGO_DEBUG=0`, a strong `DJANGO_SECRET_KEY`, and exact `DJANGO_ALLOWED_HOSTS`.
- Use PostgreSQL, HTTPS, secure cookies, a shared Redis cache, and a production WSGI server.
- Configure static/media storage and retention policies; provider output URLs may be temporary.
- Add authentication/ownership controls before exposing private prompt history to multiple users. Current history is shared by design for a single-user demo and should not be treated as private.
- Set provider budget limits and monitor provider failures, latency, and usage.
- Consider provider webhooks or a durable worker for robust long-running prediction updates.

## Tests

```bash
DJANGO_DEBUG=1 python manage.py test
DJANGO_DEBUG=1 python manage.py check
```

## License

MIT. See [LICENSE](LICENSE).
