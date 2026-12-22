import base64
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_variables

from .models import ProviderCredential


def _cipher(provider):
    key = salted_hmac(f"modellens.{provider}-key", "", algorithm="sha256").digest()
    return Fernet(base64.urlsafe_b64encode(key))


_PROVIDER_ENV_VARS = {
    "replicate": "REPLICATE_API_TOKEN",
    "deepseek": "DEEPSEEK_API_TOKEN",
    "cloudflare": "CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN",
}
_PROVIDER_NAMES = {"replicate": "Replicate", "deepseek": "DeepSeek", "cloudflare": "Cloudflare Workers AI"}


def missing_key_message(provider):
    """Tell the user where a missing provider key actually goes.

    The hosted app has a Provider settings page; the local single-user
    configuration has no account routes, so keys come from the environment.
    """
    name = _PROVIDER_NAMES[provider]
    if settings.MODELLENS_PUBLIC_ACCESS:
        return f"Add a {name} API key in Provider settings."
    return f"Set {_PROVIDER_ENV_VARS[provider]} in your environment to run {name} models."


def account_scope(user):
    if not settings.MODELLENS_PUBLIC_ACCESS:
        return None
    if not user.is_authenticated:
        raise PermissionDenied
    # The original owner keeps using the existing private deployment keys and history.
    return None if user.username == "owner" else user.pk


def get_environment_provider_token(provider):
    token = getattr(settings, f"{provider.upper()}_API_TOKEN")
    if provider == "cloudflare":
        return f"{settings.CLOUDFLARE_ACCOUNT_ID}:{token}" if token and settings.CLOUDFLARE_ACCOUNT_ID else ""
    return token


def get_provider_token(provider, account_id=None):
    if account_id is not None:
        encrypted = ProviderCredential.objects.filter(account_id=account_id, provider=provider).values_list(
            "encrypted_token", flat=True,
        ).first()
        if encrypted is None:
            return ""
        try:
            return _cipher(f"{provider}-account-{account_id}").decrypt(bytes(encrypted)).decode()
        except InvalidToken:
            return ""

    token = get_environment_provider_token(provider)
    if token:
        return token
    path = getattr(settings, f"{provider.upper()}_TOKEN_FILE", None)
    if path is None:
        return ""
    try:
        return _cipher(provider).decrypt(Path(path).read_bytes()).decode()
    except (FileNotFoundError, InvalidToken):
        return ""


def get_replicate_token():
    return get_provider_token("replicate")


@sensitive_variables("token")
def save_provider_token(provider, token, account_id=None):
    if account_id is not None:
        ProviderCredential.objects.update_or_create(
            account_id=account_id,
            provider=provider,
            defaults={"encrypted_token": _cipher(f"{provider}-account-{account_id}").encrypt(token.encode())},
        )
        return

    target = Path(getattr(settings, f"{provider.upper()}_TOKEN_FILE"))
    with NamedTemporaryFile(dir=target.parent, delete=False) as incoming:
        pending = Path(incoming.name)
        try:
            incoming.write(_cipher(provider).encrypt(token.encode()))
            incoming.flush()
            os.fsync(incoming.fileno())
            os.replace(pending, target)
        finally:
            pending.unlink(missing_ok=True)
