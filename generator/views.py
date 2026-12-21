import json
import time
from ipaddress import ip_address
from urllib.parse import urlsplit
from uuid import UUID

from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.core.cache import cache, caches
from django.core.exceptions import RequestDataTooBig, ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Q
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_safe

from .catalog import MODEL_CATALOG, MODES, model_developer, model_supports_mode
from .credentials import account_scope, get_provider_token
from .demo import sample_comparisons
from .forms import GenerationForm
from .models import GeneratedImage, GenerationRequest, ModelGeneration
from .services import (
    RETRYABLE_STATES,
    TERMINAL_STATES,
    generate_model_images,
    rate_limit_per_hour,
    refresh_generation,
    serialize_generation,
    start_generation,
)

validate_https_url = URLValidator(schemes=["https"])
PROVIDER_LABELS = {"replicate": "Replicate", "deepseek": "DeepSeek", "cloudflare": "Cloudflare Workers AI"}


def _public_image_url(value: object) -> str:
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 2048:
        return ""
    url = value.strip()
    try:
        validate_https_url(url)
        parsed = urlsplit(url)
        if parsed.username is not None or parsed.password is not None or parsed.port not in (None, 443):
            return ""
    except (ValidationError, ValueError):
        return ""

    host = (parsed.hostname or "").rstrip(".").lower()
    try:
        return url if ip_address(host).is_global else ""
    except ValueError:
        return url if "." in host and not host.endswith((".internal", ".localhost", ".local")) else ""


def _render_home(request: HttpRequest, **context) -> HttpResponse:
    demo = sample_comparisons() if settings.MODELLENS_PUBLIC_ACCESS and not request.user.is_authenticated else None
    account_id = None if demo else account_scope(request.user)
    configured = {provider: not demo and bool(get_provider_token(provider, account_id)) for provider in PROVIDER_LABELS}
    models = []
    for key, model in MODEL_CATALOG.items():
        modes = [mode for mode in MODES if model_supports_mode(model, mode)]
        provider = model.get("provider", "replicate")
        if demo:
            available_modes = [mode for mode in modes if key in demo[mode]["outputs"]]
        else:
            available_modes = modes if provider == "replicate" or configured[provider] else []
        models.append({
            "key": key,
            "name": model["name"],
            "description": model["description"],
            "category": model["category"],
            "developer": model_developer(model),
            "provider": provider,
            "provider_name": PROVIDER_LABELS[provider],
            "modes": modes,
            "available_modes": available_modes,
        })
    return render(request, "generator/home.html", {
        "model_catalog": models,
        "demo_examples": demo,
        "replicate_configured": configured["replicate"],
        "cloudflare_configured": configured["cloudflare"],
        "cloudflare_only": not demo and (configured["cloudflare"] or request.GET.get("provider") == "cloudflare"),
        **context,
    })


@login_not_required
@never_cache
@require_safe
def home(request: HttpRequest) -> HttpResponse:
    return _render_home(request)


def _missing_provider(models: list[str], account_id: int | None) -> str | None:
    providers = dict.fromkeys(MODEL_CATALOG[key].get("provider", "replicate") for key in models)
    for provider in providers:
        if not get_provider_token(provider, account_id):
            return PROVIDER_LABELS[provider]
    return None


@login_not_required
def health(request: HttpRequest) -> JsonResponse:
    return JsonResponse({"status": "ok"})


@login_not_required
@require_safe
def terms(request: HttpRequest) -> HttpResponse:
    return render(request, "generator/terms.html")


def _consume_generation_slot(request: HttpRequest, account_id: int | None) -> bool:
    actor = f"account-{account_id}" if account_id is not None else request.META.get("REMOTE_ADDR", "unknown")
    hour = int(time.time() // 3600)
    key = f"modellens:generation-rate:{actor}:{hour}"
    if cache.add(key, 1, timeout=3700):
        return True
    try:
        count = cache.incr(key)
    except ValueError:
        # The key can expire or be evicted between add() and incr().
        if cache.add(key, 1, timeout=3700):
            return True
        count = cache.incr(key)
    return count <= rate_limit_per_hour()


@never_cache
@require_POST
def create_generation(request: HttpRequest) -> JsonResponse:
    account_id = account_scope(request.user)
    try:
        payload = json.loads(request.body)
    except RequestDataTooBig:
        return JsonResponse({"error": "Request body is too large."}, status=413)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "Request body must be valid JSON."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "Request body must be a JSON object."}, status=400)

    kind = payload.get("kind", "image")
    if kind not in MODES:
        return JsonResponse({"error": "Choose image generation, text, or image analysis."}, status=400)
    prompt = payload.get("prompt")
    if not isinstance(prompt, str) or not 5 <= len(prompt.strip()) <= 2000:
        return JsonResponse({"error": "Prompt must contain between 5 and 2,000 characters."}, status=400)
    selected_models = payload.get("models")
    if not isinstance(selected_models, list) or not 1 <= len(selected_models) <= 4:
        return JsonResponse({"error": "Select between 1 and 4 models."}, status=400)
    if any(not isinstance(key, str) or key not in MODEL_CATALOG for key in selected_models):
        return JsonResponse({"error": "One or more selected models are invalid."}, status=400)
    if any(not model_supports_mode(MODEL_CATALOG[key], kind) for key in selected_models):
        return JsonResponse({"error": "Choose models that match the comparison type."}, status=400)
    if payload.get("provider") == "cloudflare" and any(
        MODEL_CATALOG[key].get("provider") != "cloudflare" for key in selected_models
    ):
        return JsonResponse({"error": "Choose Cloudflare models when Cloudflare only is selected."}, status=400)
    if len(set(selected_models)) != len(selected_models):
        return JsonResponse({"error": "Select each model only once."}, status=400)
    image_url = _public_image_url(payload.get("image_url")) if kind == "vision" else ""
    if kind == "vision" and not image_url:
        return JsonResponse({"error": "Enter a public HTTPS link to an image for analysis."}, status=400)
    missing_provider = _missing_provider(selected_models, account_id)
    if missing_provider:
        return JsonResponse({"error": f"Add a {missing_provider} API key in Provider settings."}, status=503)

    if not _consume_generation_slot(request, account_id):
        limit = rate_limit_per_hour()
        return JsonResponse({"error": f"Rate limit reached ({limit} generations per hour). Try again later."}, status=429)

    with transaction.atomic():
        record = GenerationRequest.objects.create(
            account_id=account_id, prompt=prompt.strip(), kind=kind, selected_models=selected_models,
            image_count=1, image_url=image_url,
        )
        ModelGeneration.objects.bulk_create([
            ModelGeneration(request=record, model_key=key, model_name=MODEL_CATALOG[key]["name"])
            for key in selected_models
        ])
    start_generation(record)
    return JsonResponse(serialize_generation(record), status=201)


@never_cache
@require_POST
def retry_model(request: HttpRequest, public_id: UUID, model_key: str) -> JsonResponse:
    account_id = account_scope(request.user)
    item = get_object_or_404(
        ModelGeneration.objects.select_related("request"),
        request__public_id=public_id,
        request__account_id=account_id,
        model_key=model_key,
    )
    record = item.request
    if record.status not in TERMINAL_STATES or item.status not in RETRYABLE_STATES or model_key not in MODEL_CATALOG:
        return JsonResponse({"error": "Only a failed or canceled model in a finished comparison can be retried."}, status=409)
    missing_provider = _missing_provider([model_key], account_id)
    if missing_provider:
        return JsonResponse({"error": f"Add a {missing_provider} API key in Provider settings."}, status=503)
    if not _consume_generation_slot(request, account_id):
        limit = rate_limit_per_hour()
        return JsonResponse({"error": f"Rate limit reached ({limit} generations per hour). Try again later."}, status=429)

    claimed = record.model_generations.filter(pk=item.pk, status=item.status, updated_at=item.updated_at).update(
        status="queued", prediction_id="", output_urls=[], output_text="", error="",
        retry_at=None, start_attempts=0, updated_at=timezone.now(),
    )
    if not claimed:
        return JsonResponse({"error": "This model has already been updated. Open the comparison again to see its status."}, status=409)

    start_generation(record)
    return JsonResponse(serialize_generation(record))


@never_cache
@require_GET
def generation_status(request: HttpRequest, public_id: UUID) -> JsonResponse:
    record = get_object_or_404(GenerationRequest, public_id=public_id, account_id=account_scope(request.user))
    if record.status not in TERMINAL_STATES:
        refresh_generation(record)
    return JsonResponse(serialize_generation(record))


@never_cache
@require_GET
def history(request: HttpRequest) -> JsonResponse:
    records = GenerationRequest.objects.filter(account_id=account_scope(request.user))
    if "before" in request.GET:
        try:
            before = UUID(request.GET["before"])
        except ValueError:
            return JsonResponse({"error": "Invalid history cursor."}, status=400)
        cursor = get_object_or_404(records.only("created_at", "id"), public_id=before)
        records = records.filter(
            Q(created_at__lt=cursor.created_at) | Q(created_at=cursor.created_at, id__lt=cursor.id)
        )

    page_size = 20
    page = list(records.order_by("-created_at", "-id").prefetch_related("model_generations")[:page_size + 1])
    data = {"items": [serialize_generation(record) for record in page[:page_size]]}
    if len(page) > page_size:
        data["next_before"] = str(page[page_size - 1].public_id)
    return JsonResponse(data)


@never_cache
@require_safe
def comparison_image(request: HttpRequest, public_id: UUID, model_key: str, image_id: UUID) -> HttpResponse:
    item = get_object_or_404(
        ModelGeneration, request__public_id=public_id, request__account_id=account_scope(request.user), model_key=model_key,
    )
    path = reverse("comparison_image", args=[public_id, model_key, image_id])
    if path not in item.output_urls:
        raise Http404
    cached = caches["comparison_images"].get(path)
    if cached is None:
        return HttpResponse(status=410)
    image, content_type = cached
    return HttpResponse(image, content_type=content_type)


@never_cache
@require_POST
def generate(request: HttpRequest) -> HttpResponse:
    account_id = account_scope(request.user)
    form = GenerationForm(request.POST)
    if not form.is_valid():
        return _render_home(request, form=form, errors=form.errors)

    prompt = form.cleaned_data["prompt"]
    selected_models = form.cleaned_data["selected_models"] or ["sdxl-lightning", "flux-pro"]
    image_count = form.cleaned_data["image_count"]
    if not get_provider_token("replicate", account_id):
        return HttpResponse("Add a Replicate API key in Provider settings.", status=503)
    if not _consume_generation_slot(request, account_id):
        return HttpResponse("Rate limit reached. Try again later.", status=429)

    request_record = GenerationRequest.objects.create(
        account_id=account_id,
        prompt=prompt,
        selected_models=selected_models,
        image_count=image_count,
    )

    generated = generate_model_images(prompt, selected_models, image_count, account_id=account_id)
    for item in generated:
        GeneratedImage.objects.create(
            request=request_record,
            model_name=item["model_name"],
            image_path=item["image_path"],
            image_url=item["image_url"],
        )

    images = request_record.images.all().order_by("model_name", "created_at")
    return render(request, "generator/results.html", {"record": request_record, "images": images})


@never_cache
@require_safe
def results(request: HttpRequest, request_id: int) -> HttpResponse:
    record = get_object_or_404(GenerationRequest, pk=request_id, account_id=account_scope(request.user))
    images = record.images.all().order_by("model_name", "created_at")
    return render(request, "generator/results.html", {"record": record, "images": images})
