# ModelLens deployment

## Hosted site on Railway

The hosted app serves a public sample demo and signed-in live comparisons. Open [ModelLens on Railway](https://modellens-production.up.railway.app/).

Railway builds [Dockerfile.railway](Dockerfile.railway) and runs the [startup script](deploy/railway.sh). The script loads the hosted settings, applies migrations, and starts Gunicorn. The attached volume holds the SQLite database and the original owner's encrypted key files. Visitor accounts, encrypted provider keys, and comparison history are stored in the database.

For an equivalent Railway deployment:

- Attach a data volume before starting the service.
- Set a strong `DJANGO_SECRET_KEY` and keep it stable so stored provider credentials can be decrypted.
- Use `/health/` as the health-check path.
- For additional domains, configure Django's allowed hosts and trusted CSRF origins.

## Run locally

Run these commands on your development computer with Python 3.12 or newer.

1. Create a virtual environment and install dependencies.

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

   On Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`.

2. Enable local development and set the keys for any providers you want to call.

   ```bash
   export DJANGO_DEBUG=1
   export REPLICATE_API_TOKEN="your-replicate-token"
   # Include this when you want to run DeepSeek
   export DEEPSEEK_API_TOKEN="your-deepseek-token"
   # Include these when you want to run Cloudflare Workers AI
   export CLOUDFLARE_ACCOUNT_ID="your-cloudflare-account-id"
   export CLOUDFLARE_API_TOKEN="your-cloudflare-token"
   ```

   The same variables can go in a `.env` file beside `manage.py` instead;
   real environment variables take precedence over the file.

   In PowerShell, use `$env:DJANGO_DEBUG="1"` and the same `$env:` syntax for the provider keys.

3. Apply migrations and start Django.

   ```bash
   python manage.py migrate
   python manage.py runserver
   ```

   On the computer running Django, enter `http://127.0.0.1:8000/` in the browser. To use the hosted app from a phone, open [ModelLens on Railway](https://modellens-production.up.railway.app/).

## Self-host with Docker Compose

Compose runs Gunicorn, PostgreSQL, and Redis using the default single-user settings. Use the hosted settings when offering public signup and account-owned history.

```bash
cp .env.example .env
# Set the required values in .env before starting Compose
docker compose up --build -d
curl --fail http://127.0.0.1:8000/health/
```

Set `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, and `REDIS_PASSWORD` in `.env`. For browser access, put the app behind an HTTPS reverse proxy. Configure the proxy to overwrite `X-Forwarded-Proto`, set `DJANGO_TRUST_PROXY_SSL_HEADER=1`, and restrict the application port to the proxy. Keep the database and cache on the private network. Set up database backups and monitor provider costs.

## Environment settings

- `REPLICATE_API_TOKEN` and `DEEPSEEK_API_TOKEN` are blank in the example file. Add a key for each provider you want to use when self-hosting. On the hosted site, users add keys under **Provider settings**.
- `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` enable Cloudflare Workers AI when self-hosting. On the hosted site, users can enter both under **Provider settings**. [Cloudflare REST API setup](https://developers.cloudflare.com/workers-ai/get-started/rest-api/)
- `DJANGO_SECRET_KEY` is required with debug mode off. With `DJANGO_DEBUG=1`, local development can use the built-in development value.
- `DJANGO_ALLOWED_HOSTS` defaults to localhost addresses. Set your service's hostnames when self-hosting.
- `RATE_LIMIT_PER_HOUR` defaults to 10 run starts or retries. It applies per account for visitors on the hosted site and per IP for the local configuration and original owner.
- `REDIS_URL` configures a shared cache for multi-worker deployments. A single worker can use Django's in-process cache.

## Code and tests

- The [catalog](generator/catalog.py) lists the supported models and their input settings.
- The [provider adapters](generator/providers.py) send requests and normalize results. The [run services](generator/services.py) manage the queue, polling, and retries.
- The [account views](generator/account.py) and [data models](generator/models.py) handle sign-in, key settings, and history. Image links from providers can expire.
- Cloudflare image results are served through an account-scoped route from a short-lived cache. They are available for up to one hour and can expire earlier after cache eviction or a restart of the in-process cache.

```bash
DJANGO_DEBUG=1 python manage.py test
DJANGO_DEBUG=1 python manage.py check
```
