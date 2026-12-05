# ModelLens deployment

## Hosted site on Railway

The public demo, account signup, and private live comparisons are served by the hosted ModelLens application. Open [ModelLens on Railway](https://modellens-production.up.railway.app/).

Railway builds `Dockerfile.railway` and runs `deploy/railway.sh`. The startup script switches to `model_lens_project.hosted_settings`, applies migrations, and starts Gunicorn. It uses the attached Railway volume for SQLite and the original owner’s encrypted key files. Visitor accounts, encrypted provider keys, and comparison records are stored in the database.

For an equivalent Railway deployment:

- Attach a data volume before starting the service.
- Set a strong `DJANGO_SECRET_KEY` in Railway. Keep that key stable so stored provider credentials can be decrypted.
- Use `/health/` as the health-check path.
- For additional domains, configure Django's allowed hosts and trusted CSRF origins for the deployed service.

## Self-host with Docker Compose

The Compose configuration runs Gunicorn, PostgreSQL, and Redis using the default single-user settings. For a public multi-user deployment, use the hosted settings with authentication and account-owned history.

```bash
cp .env.example .env
docker compose up --build -d
curl --fail http://127.0.0.1:8000/health/
```

Before starting Compose, fill in `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, and `REDIS_PASSWORD` in `.env`. Set `REPLICATE_API_TOKEN` for Replicate-backed models and `DEEPSEEK_API_TOKEN` for DeepSeek. A blank provider token keeps that provider unconfigured.

Put the app behind an HTTPS reverse proxy for browser access. Configure the proxy to overwrite `X-Forwarded-Proto`, set `DJANGO_TRUST_PROXY_SSL_HEADER=1`, and restrict the application port to the proxy. Keep the database and cache on the private network. Set up database backups and monitor provider costs.

## Prediction lifecycle

Browser status checks advance the queue. Each selected model starts independently, and ModelLens retries temporary rate limits after the provider's wait. Completed outputs stay in history as text or provider image links. Provider image links can expire. The public demo uses bundled samples and performs no provider calls.
