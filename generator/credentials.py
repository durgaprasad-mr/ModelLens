import base64
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.utils.crypto import salted_hmac


def _cipher(provider):
    key = salted_hmac(f"modellens.{provider}-key", "", algorithm="sha256").digest()
    return Fernet(base64.urlsafe_b64encode(key))


def get_provider_token(provider):
    token = getattr(settings, f"{provider.upper()}_API_TOKEN")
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


def save_provider_token(provider, token):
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
