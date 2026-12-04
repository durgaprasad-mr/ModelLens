import base64
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.utils.crypto import salted_hmac


def _cipher():
    key = salted_hmac("modellens.replicate-key", "", algorithm="sha256").digest()
    return Fernet(base64.urlsafe_b64encode(key))


def get_replicate_token():
    if settings.REPLICATE_API_TOKEN:
        return settings.REPLICATE_API_TOKEN
    path = getattr(settings, "REPLICATE_TOKEN_FILE", None)
    if path is None:
        return ""
    try:
        return _cipher().decrypt(Path(path).read_bytes()).decode()
    except (FileNotFoundError, InvalidToken):
        return ""


def save_replicate_token(token):
    target = Path(settings.REPLICATE_TOKEN_FILE)
    with NamedTemporaryFile(dir=target.parent, delete=False) as incoming:
        pending = Path(incoming.name)
        try:
            incoming.write(_cipher().encrypt(token.encode()))
            incoming.flush()
            os.fsync(incoming.fileno())
            os.replace(pending, target)
        finally:
            pending.unlink(missing_ok=True)
