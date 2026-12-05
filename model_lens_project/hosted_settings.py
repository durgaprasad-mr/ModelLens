from pathlib import Path
import os

from .settings import *


ROOT_URLCONF = "model_lens_project.hosted_urls"
AUTH_MIDDLEWARE = "django.contrib.auth.middleware.AuthenticationMiddleware"
auth_position = MIDDLEWARE.index(AUTH_MIDDLEWARE) + 1
MIDDLEWARE = MIDDLEWARE[:auth_position] + ["django.contrib.auth.middleware.LoginRequiredMiddleware"] + MIDDLEWARE[auth_position:]
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"

MODELLENS_PUBLIC_ACCESS = True
MODELLENS_OWNER_SETUP_HASH = os.environ.get("MODELLENS_OWNER_SETUP_HASH", "")
private_data = Path(os.environ["MODELLENS_DATA_DIR"])
REPLICATE_TOKEN_FILE = private_data / "replicate.enc"
DEEPSEEK_TOKEN_FILE = private_data / "deepseek.enc"
CLOUDFLARE_TOKEN_FILE = private_data / "cloudflare.enc"
if not DATABASE_URL:
    DATABASES["default"]["NAME"] = private_data / "modellens.sqlite3"

railway_domain = os.environ.get("RAILWAY_PUBLIC_DOMAIN")
ALLOWED_HOSTS = [*ALLOWED_HOSTS, "healthcheck.railway.app"]
if railway_domain:
    ALLOWED_HOSTS.append(railway_domain)
    CSRF_TRUSTED_ORIGINS = [f"https://{railway_domain}"]
