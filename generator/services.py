from __future__ import annotations

from datetime import datetime, timedelta
from time import sleep
from typing import Any
from uuid import uuid4

from django.conf import settings
from django.core.cache import cache, caches
from django.db.models import Case, Exists, F, OuterRef, Q, Value, When
from django.urls import reverse
from django.utils import timezone

from .analysis import analyze_outputs
from .catalog import MODEL_CATALOG, model_supports_mode
from .credentials import get_provider_token
from .models import GenerationRequest, ModelGeneration
from .providers import (
    REPLICATE_BILLING_MESSAGE,
    CloudflareProvider,
    DeepSeekProvider,
    ProviderError,
    ProviderRateLimited,
    ProviderRequestRejected,
    ReplicateProvider,
)

TERMINAL_STATES = {"succeeded", "failed", "canceled"}
RETRYABLE_STATES = {"failed", "canceled"}
START_SLOT_KEY = "modellens:replicate-start-slot"
START_COOLDOWN_KEY = "modellens:replicate-start-cooldown"
POLL_COOLDOWN_KEY = "modellens:replicate-poll-cooldown"
PROVIDER_STARTS = {
    "replicate": (START_SLOT_KEY, START_COOLDOWN_KEY, ReplicateProvider),
    "deepseek": ("modellens:deepseek-start-slot", "modellens:deepseek-start-cooldown", DeepSeekProvider),
    "cloudflare": ("modellens:cloudflare-start-slot", "modellens:cloudflare-start-cooldown", CloudflareProvider),
}
PROVIDER_MODELS = {
    provider: [key for key, model in MODEL_CATALOG.items() if model.get("provider", "replicate") == provider]
    for provider in PROVIDER_STARTS
}
MAX_START_ATTEMPTS = 4
WAITING_FOR_PROVIDER = "{provider} asked us to wait. ModelLens will retry automatically."


def generate_model_images(
    prompt: str, selected_models: list[str], image_count: int = 3, *, account_id: int | None = None,
) -> list[dict[str, str]]:
    """Compatibility helper for the legacy form-based generation flow.

    This keeps the older Django views working while still using the same
    allowlisted Replicate provider logic used elsewhere in the app.
    """
    provider = ReplicateProvider(token=get_provider_token("replicate", account_id))
    generated: list[dict[str, str]] = []

    for model_key in selected_models:
        model_entry = MODEL_CATALOG.get(model_key, {})
        if not model_entry or model_entry.get("provider", "replicate") != "replicate" or not model_supports_mode(model_entry, "image"):
            continue
        try:
            prediction = provider.create_prediction(model_key, prompt)
            # Predictions usually start asynchronously; poll until the model
            # finishes instead of dropping a still-running result.
            for _ in range(30):
                if prediction.get("status") in TERMINAL_STATES or not prediction.get("id"):
                    break
                sleep(2)
                prediction = provider.get_prediction(prediction["id"], kind="image")
        except ProviderError:
            continue

        for url in (prediction.get("output_urls") or [])[:max(1, image_count)]:
            generated.append({
                "model_name": model_entry.get("name", model_key),
                "image_path": url,
                "image_url": url,
            })

    return generated


def _cooldown(key: str, retry_after: int) -> datetime:
    until = timezone.now() + timedelta(seconds=retry_after)
    cache.set(key, until, timeout=retry_after)
    return until


def _account_cache_key(key: str, record: GenerationRequest) -> str:
    return key if record.account_id is None else f"{key}:account:{record.account_id}"


def _prediction_result(prediction: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": prediction["status"],
        "output_urls": prediction["output_urls"],
        "output_text": prediction.get("output_text", ""),
        "error": prediction["error"],
        "retry_at": None,
    }


def _start_next_prediction(record: GenerationRequest) -> bool:
    # Browser status checks drive the queue without holding workers during a cooldown.
    now = timezone.now()
    queued = record.model_generations.filter(status="queued", prediction_id="")
    ready = queued.filter(Q(retry_at__isnull=True) | Q(retry_at__lte=now))
    for provider_name, (_, cooldown, _) in PROVIDER_STARTS.items():
        if cache.get(_account_cache_key(cooldown, record)):
            ready = ready.exclude(model_key__in=PROVIDER_MODELS[provider_name])
    item = ready.first()
    if item is None:
        return False
    provider_name = MODEL_CATALOG.get(item.model_key, {}).get("provider", "replicate")
    slot, cooldown, provider_class = PROVIDER_STARTS[provider_name]
    slot_key = _account_cache_key(slot, record)
    cooldown_key = _account_cache_key(cooldown, record)
    if not cache.add(slot_key, True, timeout=2):
        return False
    claim = queued.filter(pk=item.pk, updated_at=item.updated_at)
    if not claim.update(status="starting", start_attempts=F("start_attempts") + 1, updated_at=now):
        return False
    try:
        provider = provider_class(token=get_provider_token(provider_name, record.account_id))
        inputs = {"image_url": record.image_url} if record.kind == "vision" else {}
        prediction = provider.create_prediction(item.model_key, record.prompt, **inputs)
        values = {"prediction_id": prediction["id"], **_prediction_result(prediction)}
        if image := prediction.get("image_bytes"):
            path = reverse("comparison_image", args=[record.public_id, item.model_key, uuid4()])
            caches["comparison_images"].set(path, (image, prediction["image_content_type"]))
            values["output_urls"] = [path]
    except ProviderRateLimited as exc:
        retry_at = _cooldown(cooldown_key, exc.retry_after)
        if item.start_attempts + 1 < MAX_START_ATTEMPTS:
            values = {
                "status": "queued",
                "error": WAITING_FOR_PROVIDER.format(provider=exc.provider),
                "retry_at": retry_at,
            }
        else:
            values = {"status": "failed", "error": str(exc), "retry_at": None}
    except ProviderError as exc:
        values = {"status": "failed", "error": str(exc), "retry_at": None}
    except Exception:
        values = {"status": "failed", "error": "Unexpected error starting this model. Please retry.", "retry_at": None}
    record.model_generations.filter(pk=item.pk, status="starting", updated_at=now).update(
        **values, updated_at=timezone.now(),
    )
    return True


def start_generation(record: GenerationRequest) -> None:
    _start_next_prediction(record)
    refresh_request_status(record)


def refresh_generation(record: GenerationRequest) -> None:
    now = timezone.now()
    record.model_generations.filter(
        status="starting", prediction_id="", updated_at__lt=now - timedelta(seconds=90),
    ).update(status="failed", error="The request was interrupted while starting. You can retry this model.", updated_at=now)
    if _start_next_prediction(record):
        refresh_request_status(record)
        return
    item = record.model_generations.exclude(status__in=TERMINAL_STATES).exclude(prediction_id="").filter(
        Q(retry_at__isnull=True) | Q(retry_at__lte=now),
    ).order_by("updated_at", "id").first()
    cooldown_key = _account_cache_key(POLL_COOLDOWN_KEY, record)
    if item is not None and not cache.get(cooldown_key):
        try:
            provider = ReplicateProvider(token=get_provider_token("replicate", record.account_id))
            prediction = provider.get_prediction(item.prediction_id, kind=record.kind)
        except ProviderRateLimited as exc:
            values = {
                "error": WAITING_FOR_PROVIDER.format(provider=exc.provider),
                "retry_at": _cooldown(cooldown_key, exc.retry_after),
            }
        except ProviderRequestRejected as exc:
            values = {"status": "failed", "error": str(exc), "retry_at": None}
        except ProviderError as exc:
            values = {"error": str(exc), "retry_at": now + timedelta(seconds=5)}
        except Exception:
            values = {"error": "Generation status is temporarily unavailable; retrying.", "retry_at": now + timedelta(seconds=5)}
        else:
            values = _prediction_result(prediction)
        # A slower poll cannot undo a newer result or update a replacement prediction.
        record.model_generations.filter(pk=item.pk, prediction_id=item.prediction_id, updated_at=item.updated_at).exclude(
            status__in=TERMINAL_STATES
        ).update(**values, updated_at=timezone.now())
    refresh_request_status(record)


def refresh_request_status(record: GenerationRequest) -> None:
    models = ModelGeneration.objects.filter(request_id=OuterRef("pk"))
    GenerationRequest.objects.filter(pk=record.pk).update(status=Case(
        When(Exists(models.exclude(status__in=TERMINAL_STATES)), then=Value("processing")),
        When(Exists(models.filter(status="succeeded")), then=Value("succeeded")),
        default=Value("failed"),
    ))
    record.refresh_from_db(fields=["status"])


def serialize_generation(record: GenerationRequest) -> dict[str, Any]:
    items = list(record.model_generations.all())
    return {
        "id": str(record.public_id),
        "status": record.status,
        "kind": record.kind,
        "prompt": record.prompt,
        "created_at": record.created_at.isoformat(),
        "models": [
            {
                "key": item.model_key,
                "name": item.model_name,
                "status": item.status,
                "images": item.output_urls,
                "text": item.output_text,
                "error": item.error,
                "replicate_billing_required": item.error == REPLICATE_BILLING_MESSAGE,
                "can_retry": item.status in RETRYABLE_STATES and item.model_key in MODEL_CATALOG,
            }
            for item in items
        ],
        # Lexical comparison of succeeded text/vision answers; None for
        # image runs or fewer than two usable outputs. Never raises: a
        # metrics bug must not break status polling for a finished run.
        "analysis": _safe_analysis(items),
    }


def _safe_analysis(items: list[ModelGeneration]) -> dict[str, Any] | None:
    try:
        return analyze_outputs(
            {"key": item.model_key, "name": item.model_name, "text": item.output_text}
            for item in items if item.status == "succeeded"
        )
    except Exception:
        return None


def rate_limit_per_hour() -> int:
    return max(1, int(getattr(settings, "RATE_LIMIT_PER_HOUR", 10)))
