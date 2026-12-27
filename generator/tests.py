import json
import re
from base64 import b64decode
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache, caches
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from requests import Response

from .catalog import MODEL_CATALOG
from .credentials import get_provider_token, get_replicate_token
from .models import GenerationRequest, ModelGeneration, ProviderCredential
from .providers import CloudflareProvider, DeepSeekProvider, ProviderError, ProviderRateLimited, ProviderRequestRejected, ReplicateProvider
from .services import POLL_COOLDOWN_KEY, START_COOLDOWN_KEY, START_SLOT_KEY


class ReplicateProviderTests(TestCase):
    @override_settings(REPLICATE_API_TOKEN="test-token")
    @patch("generator.providers.requests.post")
    def test_create_prediction_uses_allowlisted_version_and_prompt(self, post):
        post.return_value.ok = True
        post.return_value.json.return_value = {"id": "prediction-123", "status": "starting", "output": None}
        result = ReplicateProvider().create_prediction("flux-pro", "A quiet mountain lake")
        self.assertEqual(result["id"], "prediction-123")
        self.assertEqual(result["status"], "starting")
        self.assertEqual(post.call_args.kwargs["json"], {
            "version": MODEL_CATALOG["flux-pro"]["version"],
            "input": {"prompt": "A quiet mountain lake"},
        })

    @override_settings(REPLICATE_API_TOKEN="")
    def test_missing_token_is_reported_without_network_call(self):
        with self.assertRaises(ProviderError):
            ReplicateProvider().create_prediction("flux-pro", "A quiet mountain lake")

    @override_settings(REPLICATE_API_TOKEN="test-token")
    @patch("generator.providers.requests.post")
    def test_official_catalog_models_use_model_endpoints(self, post):
        post.return_value.ok = True
        post.return_value.json.return_value = {"id": "prediction-123", "status": "starting"}
        models = {
            key: model for key, model in MODEL_CATALOG.items()
            if "version" not in model and model.get("provider", "replicate") == "replicate"
        }
        self.assertTrue(models)
        for key, model in models.items():
            with self.subTest(model=key):
                ReplicateProvider().create_prediction(key, "A cloudy mountain lake")
                self.assertEqual(post.call_args.args[0], f"{ReplicateProvider.API_ROOT}/models/{model['id']}/predictions")
                inputs = {**model.get("input_defaults", {}), model.get("prompt_field", "prompt"): "A cloudy mountain lake"}
                if "token_limit" in model:
                    inputs[model["token_limit"]] = 2048
                self.assertEqual(post.call_args.kwargs["json"], {"input": inputs})

    @patch("generator.providers.requests.post")
    def test_vision_inputs_match_each_provider_schema(self, post):
        image = "https://images.example/photo.jpg"
        prompt = "Describe this image"
        post.return_value.ok = True
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"id": "analysis", "status": "succeeded", "output": ["An", " image"]}
        replicate = ReplicateProvider(token="test-token")
        for key, field, value in (
            ("claude-sonnet-5", "image", image),
            ("gemini-4-carbon", "images", [image]),
            ("gpt-5-6-terra", "image_input", [image]),
        ):
            with self.subTest(key=key):
                result = replicate.create_prediction(key, prompt, image_url=image)
                self.assertEqual(post.call_args.kwargs["json"]["input"][field], value)
                self.assertEqual(result["output_text"], "An image")
                self.assertEqual(result["output_urls"], [])
        post.return_value.json.return_value = {"id": "analysis", "choices": [{"message": {"content": "A photo."}}]}
        DeepSeekProvider(token="test-token").create_prediction("deepseek-flash", prompt, image_url=image)
        self.assertEqual(post.call_args.kwargs["json"]["messages"], [{
            "role": "user", "content": [
                {"type": "image_url", "image_url": {"url": image}},
                {"type": "text", "text": prompt},
            ],
        }])

    @override_settings(REPLICATE_API_TOKEN="test-token")
    @patch("generator.providers.requests.post")
    def test_rate_limit_preserves_provider_wait(self, post):
        response = Response()
        response.status_code = 429
        response.headers["Retry-After"] = "6"
        response._content = b'{"detail":"Request was throttled. Your rate limit resets in ~30s."}'
        post.return_value = response
        with self.assertRaises(ProviderRateLimited) as error:
            ReplicateProvider().create_prediction("flux-pro", "A quiet mountain lake")
        self.assertEqual(error.exception.retry_after, 30)

    @override_settings(DEEPSEEK_API_TOKEN="test-deepseek-token")
    @patch("generator.providers.requests.post")
    def test_deepseek_uses_chat_completions_and_returns_final_answer(self, post):
        post.return_value.ok = True
        post.return_value.status_code = 200
        post.return_value.json.return_value = {
            "id": "chat-test",
            "choices": [{"message": {"content": "The answer", "reasoning_content": "Not part of the answer"}}],
        }
        result = DeepSeekProvider().create_prediction("deepseek-flash", "A prompt")
        self.assertEqual(result["output_text"], "The answer")
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(post.call_args.args[0], "https://api.deepseek.com/chat/completions")
        self.assertEqual(post.call_args.kwargs["json"]["model"], "deepseek-flash")

    def test_normalize_rejects_non_https_output_urls(self):
        result = ReplicateProvider._normalize({
            "id": "prediction-1", "status": "succeeded",
            "output": ["https://images.example/output.png", "http://unsafe.example/image.png", "javascript:alert(1)"],
        })
        self.assertEqual(result["output_urls"], ["https://images.example/output.png"])


class AllModelsComparisonTests(TestCase):
    """Every catalog model, in every mode it claims, through mock providers.

    Regression guard for comparison failures: a newly added model must
    route to the right provider endpoint with the right prompt/vision
    fields and produce a usable result, in provider calls and end to end
    through the comparison API queue.
    """

    def setUp(self):
        cache.clear()

    @staticmethod
    def _response(payload):
        response = Response()
        response.status_code = 200
        response._content = json.dumps(payload).encode()
        return response

    def _mock_post(self, url, **kwargs):
        if "api.deepseek.com" in url:
            return self._response({"id": "ds", "choices": [{"message": {"content": "DeepSeek answer"}}]})
        if "api.cloudflare.com" in url:
            if "flux" in url or "lucid" in url or "phoenix" in url:
                image = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jK4kAAAAASUVORK5CYII="
                return self._response({"success": True, "result": {"image": image}})
            return self._response({"success": True, "result": {"response": "Cloudflare answer"}})
        inputs = kwargs["json"]["input"]
        is_language = any(field in inputs for field in ("max_tokens", "max_completion_tokens", "max_output_tokens"))
        output = ["An ", "answer"] if is_language else ["https://images.example/result.png"]
        return self._response({"id": "pred", "status": "succeeded", "output": output})

    @patch("generator.providers.requests.post")
    def test_every_model_routes_correctly_in_every_supported_mode(self, post):
        from .catalog import MODES, model_supports_mode

        post.side_effect = self._mock_post
        providers = {
            "replicate": ReplicateProvider(token="test-token"),
            "deepseek": DeepSeekProvider(token="test-token"),
            "cloudflare": CloudflareProvider("a" * 32 + ":token"),
        }
        checked = 0
        for key, model in MODEL_CATALOG.items():
            for mode in MODES:
                if not model_supports_mode(model, mode):
                    continue
                checked += 1
                with self.subTest(model=key, mode=mode):
                    image_url = "https://images.example/photo.jpg" if mode == "vision" else ""
                    result = providers[model.get("provider", "replicate")].create_prediction(
                        key, "Describe the scene", image_url=image_url,
                    )
                    self.assertEqual(result["status"], "succeeded")
                    if mode == "image":
                        self.assertTrue(result["output_urls"] or result.get("image_bytes"))
                    else:
                        self.assertTrue(result["output_text"])
                    url, payload = post.call_args.args[0], post.call_args.kwargs["json"]
                    if model.get("provider", "replicate") == "replicate":
                        if "version" in model:
                            self.assertEqual(payload["version"], model["version"])
                        else:
                            self.assertIn(f"/models/{model['id']}/predictions", url)
                        inputs = payload["input"]
                        self.assertEqual(inputs[model.get("prompt_field", "prompt")], "Describe the scene")
                        if mode == "vision":
                            field = model["vision_input"]
                            expected = [image_url] if model.get("vision_list") else image_url
                            self.assertEqual(inputs[field], expected)
                    elif model.get("provider") == "deepseek":
                        self.assertEqual(payload["model"], model["id"])
                    else:
                        self.assertTrue(url.endswith(f"/ai/run/{model['id']}"))
        self.assertEqual(checked, 122)  # 63 image + 39 text + 20 vision

    @override_settings(
        REPLICATE_API_TOKEN="test-token", DEEPSEEK_API_TOKEN="test-token",
        CLOUDFLARE_ACCOUNT_ID="a" * 32, CLOUDFLARE_API_TOKEN="token", RATE_LIMIT_PER_HOUR=1000,
    )
    @patch("generator.providers.requests.post")
    def test_every_model_completes_through_comparison_api(self, post):
        from .catalog import MODES, model_supports_mode

        post.side_effect = self._mock_post
        slot_keys = [f"modellens:{name}-start-slot" for name in ("replicate", "deepseek", "cloudflare")]
        for mode in MODES:
            keys = [key for key, model in MODEL_CATALOG.items() if model_supports_mode(model, mode)]
            for start in range(0, len(keys), 4):
                batch = keys[start:start + 4]
                with self.subTest(mode=mode, models=batch):
                    cache.clear()
                    payload = {"kind": mode, "prompt": "Describe the scene in detail", "models": batch}
                    if mode == "vision":
                        payload["image_url"] = "https://images.example/photo.jpg"
                    created = self.client.post(
                        reverse("create_generation"), payload, content_type="application/json",
                    )
                    self.assertEqual(created.status_code, 201, created.content)
                    job = created.json()
                    status_url = reverse("generation_status", args=[job["id"]])
                    for _ in range(12):
                        if job["status"] in ("succeeded", "failed"):
                            break
                        cache.delete_many(slot_keys)
                        job = self.client.get(status_url).json()
                    self.assertEqual(job["status"], "succeeded", job)
                    for item in job["models"]:
                        self.assertEqual(item["status"], "succeeded", item)
                        self.assertTrue(item["images"] if mode == "image" else item["text"], item)

    def test_normalize_handles_dict_and_nested_outputs(self):
        cases = (
            ({"output": {"url": "https://images.example/a.png"}}, "image", ["https://images.example/a.png"], ""),
            ({"output": {"images": ["https://images.example/b.png"]}}, "image", ["https://images.example/b.png"], ""),
            ({"output": [{"url": "https://images.example/c.png"}]}, "image", ["https://images.example/c.png"], ""),
            ({"output": {"text": "Hello"}}, "text", [], "Hello"),
            ({"output": "Plain answer"}, "vision", [], "Plain answer"),
        )
        for payload, kind, urls, text in cases:
            with self.subTest(payload=payload):
                result = ReplicateProvider._normalize({"id": "p", "status": "succeeded", **payload}, kind)
                self.assertEqual(result["status"], "succeeded")
                self.assertEqual(result["output_urls"], urls)
                self.assertEqual(result["output_text"], text)

    @patch("generator.providers.requests.post")
    def test_validation_error_surfaces_provider_detail(self, post):
        response = Response()
        response.status_code = 422
        response._content = b'{"detail": "input.max_tokens is not a valid field"}'
        post.return_value = response
        with self.assertRaisesRegex(ProviderRequestRejected, "max_tokens is not a valid field"):
            ReplicateProvider(token="test-token").create_prediction("claude-haiku", "Explain snow")


class GenerationApiTests(TestCase):
    def setUp(self):
        cache.clear()

    @override_settings(STORAGES={"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
    def test_home_renders_the_model_catalog(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        catalog = re.search(r'<script id="model-catalog" type="application/json">(.*?)</script>', response.content.decode())
        self.assertIsNotNone(catalog)
        entries = {model["key"]: model for model in json.loads(catalog.group(1))}
        self.assertEqual(list(entries), list(MODEL_CATALOG))
        self.assertEqual(entries["claude-haiku"]["modes"], ["text", "vision"])
        self.assertEqual(entries["nano-banana-2-1"]["modes"], ["image"])

    @override_settings(REPLICATE_API_TOKEN="test-token", RATE_LIMIT_PER_HOUR=10)
    @patch("generator.views.start_generation")
    def test_create_validates_models_and_returns_async_job(self, start):
        start.side_effect = lambda record: None
        response = self.client.post(
            reverse("create_generation"),
            data='{"prompt":"A calm mountain lake at sunrise","models":["flux-pro","sdxl-lightning"]}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["status"], "queued")
        self.assertEqual(len(body["models"]), 2)
        self.assertTrue(GenerationRequest.objects.filter(public_id=body["id"]).exists())

    @override_settings(REPLICATE_API_TOKEN="test-token")
    def test_rejects_unlisted_models(self):
        response = self.client.post(
            reverse("create_generation"),
            data='{"prompt":"A calm mountain lake at sunrise","models":["attacker/model"]}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_latest_models_are_in_the_catalog(self):
        from .catalog import model_developer, model_supports_mode

        # Models whose Replicate endpoints were read live on 22 Dec 2026.
        # Entries that returned 404 that day (GPT-6.3 Astra, Grok 4.6/4.7,
        # Claude 5.5/5.6, Gemini 4 Neon/Hydrogen, Qwen4, Kimi K3, GLM-5.4,
        # MiniMax-M4, GPT-5 Mini/Nano, SD 3.5 Large) and Imagen 4 (410)
        # were removed; the replacements below were endpoint-checked.
        expected = {
            "claude-fable-5-2": ("Claude Fable 5.2", "Anthropic", "text"),
            "claude-opus-5-5": ("Claude Opus 5.5", "Anthropic", "text"),
            "gemini-4-carbon": ("Gemini 4 Carbon", "Google", "text"),
            "deepseek-flash": ("DeepSeek V4.1 Flash", "DeepSeek", "text"),
            "deepseek-v4-pro": ("DeepSeek V4 Pro", "DeepSeek", "text"),
            "gpt-5-4": ("GPT-5.4", "OpenAI", "text"),
            "gpt-5-2": ("GPT-5.2", "OpenAI", "text"),
            "gpt-4o": ("GPT-4o", "OpenAI", "text"),
            "qwen3-235b-a22b-instruct-2507": ("Qwen3 235B A22B Instruct", "Alibaba Qwen", "text"),
            "deepseek-v3-1-replicate": ("DeepSeek V3.1", "DeepSeek", "text"),
            "ideogram-4-5": ("Ideogram 4.5", "Ideogram", "image"),
            "gpt-image-2-6-sunburst": ("GPT Image 2.6 Sunburst", "OpenAI", "image"),
            "bria-image-3-2": ("Bria Image 3.2", "Bria", "image"),
            "kling-v4-image": ("Kling V4 Image", "Kuaishou Kling", "image"),
            "wan-2-7-image-pro": ("Wan 2.7 Image Pro", "Wan", "image"),
            "hunyuan-image-3": ("Hunyuan Image 3", "Tencent", "image"),
            "minimax-image-01": ("MiniMax Image-01", "MiniMax", "image"),
            "seedream-4": ("Seedream 4", "ByteDance", "image"),
            "qwen-image": ("Qwen Image", "Alibaba Qwen", "image"),
            "sdxl": ("SDXL", "Stability AI", "image"),
            "qwen2-vl-7b-instruct": ("Qwen2-VL 7B Instruct", "Alibaba Qwen", "vision"),
            "moondream2": ("Moondream2", "Moondream", "vision"),
            "llava-v1-6-mistral-7b": ("LLaVA v1.6 Mistral 7B", "LLaVA", "vision"),
        }
        for key, (name, developer, mode) in expected.items():
            with self.subTest(model=key):
                self.assertEqual(MODEL_CATALOG[key]["name"], name)
                self.assertEqual(model_developer(MODEL_CATALOG[key]), developer)
                self.assertTrue(model_supports_mode(MODEL_CATALOG[key], mode))
        for dead in ("gpt-6-3-astra", "grok-4-6", "grok-4-7", "claude-sonnet-5-5",
                     "gemini-4-neon", "qwen4-max", "kimi-k3-1-pro", "glm-5-4",
                     "minimax-m4", "gpt-5-mini", "gpt-5-nano", "sd-3-5-large",
                     "imagen-4", "seedream-5", "gpt-image-1-5", "ideogram-4-6"):
            self.assertNotIn(dead, MODEL_CATALOG)
        # DeepSeek V4 Pro is text-only; GPT-5.4 also accepts images.
        self.assertFalse(model_supports_mode(MODEL_CATALOG["deepseek-v4-pro"], "vision"))
        self.assertTrue(model_supports_mode(MODEL_CATALOG["gpt-5-4"], "vision"))
        # Vision-only replacements take their schema's image field.
        self.assertEqual(MODEL_CATALOG["qwen2-vl-7b-instruct"]["vision_input"], "media")
        self.assertEqual(MODEL_CATALOG["moondream2"]["vision_input"], "image")

    def test_new_models_are_labeled_not_live_verified(self):
        labeled = {
            key for key, model in MODEL_CATALOG.items()
            if model.get("live_verified") is False
        }
        # 32 endpoint-checked replacements + 11 existing new image models
        # whose smoke tests were blocked by Replicate credit (402) on
        # 22 Dec 2026 + DeepSeek V4 Pro + 13 Cloudflare entries.
        self.assertEqual(len(labeled), 57)
        for key in labeled:
            with self.subTest(model=key):
                self.assertIn("Not live-verified yet.", MODEL_CATALOG[key]["description"])

    def test_catalog_has_over_100_models_across_providers(self):
        from .catalog import model_developer, model_supports_mode

        self.assertEqual(len(MODEL_CATALOG), 106)
        developers = {model_developer(model) for model in MODEL_CATALOG.values()}
        for developer in ("OpenAI", "Anthropic", "Google", "DeepSeek", "xAI", "Meta",
                          "Alibaba Qwen", "Mistral AI", "MiniMax", "Tencent", "Wan"):
            self.assertIn(developer, developers)
        for mode, expected_count in (("image", 63), ("text", 39), ("vision", 20)):
            count = sum(model_supports_mode(m, mode) for m in MODEL_CATALOG.values())
            self.assertEqual(count, expected_count, mode)

    def test_legacy_form_models_exist_in_the_catalog(self):
        from .catalog import model_supports_mode
        from .forms import MODEL_CHOICES

        for key, _label in MODEL_CHOICES:
            with self.subTest(model=key):
                self.assertIn(key, MODEL_CATALOG)
                self.assertEqual(MODEL_CATALOG[key].get("provider", "replicate"), "replicate")
                self.assertTrue(model_supports_mode(MODEL_CATALOG[key], "image"))

    @override_settings(REPLICATE_API_TOKEN="test-token")
    @patch("generator.services.sleep")
    @patch("generator.services.ReplicateProvider")
    def test_legacy_generation_polls_until_the_prediction_finishes(self, provider_class, _sleep):
        from .services import generate_model_images

        provider = provider_class.return_value
        provider.create_prediction.return_value = {
            "id": "legacy-1", "status": "processing", "output_urls": [], "error": "",
        }
        provider.get_prediction.return_value = {
            "id": "legacy-1", "status": "succeeded",
            "output_urls": ["https://images.example/one.png", "https://images.example/two.png"],
            "error": "",
        }
        generated = generate_model_images("A quiet mountain lake", ["flux-pro"], image_count=1)
        self.assertEqual(generated, [{
            "model_name": MODEL_CATALOG["flux-pro"]["name"],
            "image_path": "https://images.example/one.png",
            "image_url": "https://images.example/one.png",
        }])
        provider.get_prediction.assert_called_once_with("legacy-1", kind="image")

    @override_settings(REPLICATE_API_TOKEN="")
    def test_legacy_generation_without_a_key_returns_503(self):
        response = self.client.post(reverse("generate"), {
            "prompt": "A quiet mountain lake at sunrise",
            "selected_models": ["flux-pro"],
            "image_count": 1,
        })
        self.assertEqual(response.status_code, 503)
        self.assertFalse(GenerationRequest.objects.exists())

    @patch("generator.providers.requests.post")
    def test_cloudflare_only_rejects_a_mixed_provider_run(self, post):
        response = self.client.post(reverse("create_generation"), {
            "provider": "cloudflare", "prompt": "A quiet mountain lake", "models": ["cloudflare-flux-schnell", "flux-pro"],
        }, content_type="application/json")
        self.assertEqual(response.status_code, 400)
        post.assert_not_called()

    @patch("generator.providers.requests.post")
    def test_cloudflare_text_response_and_daily_limit(self, post):
        provider = CloudflareProvider("a" * 32 + ":" + "c" * 40)
        post.return_value = self._provider_response({"success": True, "result": {"response": "Cloudflare answer"}})
        result = provider.create_prediction("cloudflare-llama-3-3", "Explain how snow forms.")
        self.assertEqual(result["output_text"], "Cloudflare answer")
        self.assertTrue(post.call_args.args[0].endswith("/ai/run/@cf/meta/llama-3.3-70b-instruct-fp8-fast"))
        self.assertEqual(post.call_args.kwargs["json"], {"prompt": "Explain how snow forms.", "max_tokens": 768})
        limited = self._provider_response({"success": False, "errors": [{"code": 3036}]})
        limited.status_code = 429
        post.return_value = limited
        with self.assertRaisesRegex(ProviderRequestRejected, "daily allowance is used up"):
            provider.create_prediction("cloudflare-llama-3-3", "Explain how snow forms.")

    @override_settings(REPLICATE_API_TOKEN="")
    def test_requires_server_provider_configuration(self):
        response = self.client.post(
            reverse("create_generation"),
            data='{"prompt":"A calm mountain lake at sunrise","models":["flux-pro"]}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 503)

    @override_settings(REPLICATE_API_TOKEN="test-token", DEEPSEEK_API_TOKEN="")
    def test_rejects_mismatched_modes_and_identifies_the_missing_provider(self):
        url = reverse("create_generation")
        for kind, keys, status in (
            ("image", ["claude-haiku"], 400),
            ("text", ["flux-pro", "claude-haiku"], 400),
            ("text", ["deepseek-flash"], 503),
        ):
            with self.subTest(kind=kind, keys=keys):
                result = self.client.post(url, {"kind": kind, "prompt": "Explain the water cycle", "models": keys},
                                          content_type="application/json")
                self.assertEqual(result.status_code, status)
        self.assertIn("DeepSeek", result.json()["error"])
        self.assertFalse(GenerationRequest.objects.exists())

    @override_settings(REPLICATE_API_TOKEN="test-token")
    @patch("generator.providers.requests.post")
    def test_vision_rejects_invalid_links_and_models_before_calling_provider(self, post):
        url = reverse("create_generation")
        for image in ("", "http://images.example/photo.jpg", "https://127.0.0.1/a.jpg",
                      "https://service.internal/a.jpg", "https://user:password@images.example/a.jpg"):
            with self.subTest(image=image):
                payload = {"kind": "vision", "prompt": "Describe the image", "models": ["claude-haiku"], "image_url": image}
                result = self.client.post(url, payload, content_type="application/json")
                self.assertEqual(result.status_code, 400)
        result = self.client.post(url, {
            "kind": "vision", "prompt": "Describe the image", "models": ["flux-pro"],
            "image_url": "https://images.example/photo.jpg",
        }, content_type="application/json")
        self.assertEqual(result.status_code, 400)
        self.assertFalse(GenerationRequest.objects.exists())
        post.assert_not_called()

    @override_settings(REPLICATE_API_TOKEN="test-token")
    @patch("generator.providers.requests.get")
    @patch("generator.providers.requests.post")
    def test_vision_polls_and_saves_answers_for_both_models(self, post, get):
        post.side_effect = [
            self._provider_response({"id": "claude", "status": "processing"}),
            self._provider_response({"id": "gemini", "status": "succeeded", "output": ["Gemini", " answer"]}),
        ]
        get.return_value = self._provider_response({"id": "claude", "status": "succeeded", "output": ["Claude", " answer"]})
        image = "https://images.example/lunar.jpg?key=test"
        created = self.client.post(reverse("create_generation"), {
            "kind": "vision", "image_url": image, "prompt": "Describe the image", "models": ["claude-haiku", "gemini-flash"],
        }, content_type="application/json")
        self.assertEqual(created.status_code, 201)
        record = GenerationRequest.objects.get(public_id=created.json()["id"])
        self.assertEqual(record.image_url, image)
        status_url = reverse("generation_status", args=[record.public_id])
        cache.delete(START_SLOT_KEY)
        self.client.get(status_url)
        result = self.client.get(status_url).json()
        self.assertEqual(result["kind"], "vision")
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual([model["text"] for model in result["models"]], ["Claude answer", "Gemini answer"])
        self.assertEqual([model["images"] for model in result["models"]], [[], []])
        self.assertEqual(post.call_args_list[0].kwargs["json"]["input"]["image"], image)
        self.assertEqual(post.call_args_list[1].kwargs["json"]["input"]["images"], [image])
        self.assertNotIn(image, self.client.get(reverse("generation_history")).content.decode())

    @override_settings(REPLICATE_API_TOKEN="test-token", DEEPSEEK_API_TOKEN="test-deepseek-token")
    @patch("generator.providers.requests.get")
    @patch("generator.providers.requests.post")
    def test_text_answer_is_saved_for_models_from_both_providers(self, post, get):
        post.side_effect = [
            self._provider_response({"id": "claude", "status": "processing"}),
            self._provider_response({"id": "deepseek", "choices": [{"message": {"content": "DeepSeek answer"}}]}),
        ]
        get.return_value = self._provider_response({"id": "claude", "status": "succeeded", "output": ["One", " answer."]})
        created = self.client.post(reverse("create_generation"), {
            "kind": "text", "prompt": "Explain the water cycle", "models": ["claude-haiku", "deepseek-flash"],
        }, content_type="application/json").json()
        url = reverse("generation_status", args=[created["id"]])
        self.client.get(url)
        result = self.client.get(url).json()
        self.assertEqual(result["kind"], "text")
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual([item["text"] for item in result["models"]], ["One answer.", "DeepSeek answer"])
        self.assertEqual(self.client.get(reverse("generation_history")).json()["items"], [result])

    @staticmethod
    def _provider_response(payload):
        response = Response()
        response.status_code = 200
        response._content = json.dumps(payload).encode()
        return response

    @override_settings(REPLICATE_API_TOKEN="test-token")
    @patch("generator.services.ReplicateProvider.get_prediction")
    @patch("generator.services.ReplicateProvider.create_prediction")
    def test_two_models_survive_start_and_status_throttling(self, create, poll):
        image = "https://images.example/generated.png"
        create.side_effect = [
            ProviderRateLimited(30),
            {"id": "original", "status": "processing", "output_urls": [], "error": ""},
            {"id": "second", "status": "succeeded", "output_urls": [image], "error": ""},
        ]
        poll.side_effect = [
            ProviderRateLimited(10),
            {"id": "original", "status": "succeeded", "output_urls": [image], "error": ""},
        ]
        response = self.client.post(reverse("create_generation"), {
            "prompt": "A quiet mountain lake", "models": ["flux-pro", "sdxl-lightning"],
        }, content_type="application/json")
        job = response.json()
        url = reverse("generation_status", args=[job["id"]])
        self.assertEqual([item["status"] for item in job["models"]], ["queued", "queued"])
        self.assertIn("retry automatically", job["models"][0]["error"])
        self.client.get(url)
        create.assert_called_once()

        models = ModelGeneration.objects.filter(request__public_id=job["id"])
        models.filter(model_key="flux-pro").update(retry_at=timezone.now() - timedelta(seconds=1))
        cache.delete_many([START_COOLDOWN_KEY, START_SLOT_KEY])
        self.client.get(url)
        cache.delete(START_SLOT_KEY)
        self.client.get(url)
        self.assertEqual(create.call_count, 3)

        processing = self.client.get(url).json()
        self.assertEqual(processing["models"][0]["status"], "processing")
        self.assertEqual(models.get(model_key="flux-pro").prediction_id, "original")
        self.client.get(url)
        poll.assert_called_once_with("original", kind="image")
        models.filter(model_key="flux-pro").update(retry_at=timezone.now() - timedelta(seconds=1))
        cache.delete(POLL_COOLDOWN_KEY)
        final = self.client.get(url).json()
        self.assertEqual(final["status"], "succeeded")
        self.assertEqual([item["images"] for item in final["models"]], [[image], [image]])
        self.assertEqual(create.call_count, 3)

    def test_history_does_not_expose_provider_prediction_ids(self):
        record = GenerationRequest.objects.create(prompt="A mountain scene", selected_models=["flux-pro"])
        ModelGeneration.objects.create(
            request=record, model_key="flux-pro", model_name="FLUX 1.1 Pro", prediction_id="secret-provider-id"
        )
        response = self.client.get(reverse("generation_history"))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("secret-provider-id", response.content.decode())

    @override_settings(REPLICATE_API_TOKEN="test-token", RATE_LIMIT_PER_HOUR=1)
    @patch("generator.views.start_generation")
    def test_only_valid_comparisons_reach_the_provider_and_count_against_the_limit(self, start):
        url = reverse("create_generation")
        for payload in ([1, 2], {"prompt": "A quiet mountain lake", "models": [{"key": "flux-pro"}]}):
            with self.subTest(payload=payload):
                response = self.client.post(url, json.dumps(payload), content_type="application/json")
                self.assertEqual(response.status_code, 400)
        self.assertFalse(GenerationRequest.objects.exists())

        valid = {"prompt": "A quiet mountain lake", "models": ["flux-pro"]}
        self.assertEqual(self.client.post(url, valid, content_type="application/json").status_code, 201)
        self.assertEqual(self.client.post(url, valid, content_type="application/json").status_code, 429)
        start.assert_called_once()

    @override_settings(REPLICATE_API_TOKEN="test-token")
    @patch("generator.services.ReplicateProvider.get_prediction")
    @patch("generator.services.ReplicateProvider.create_prediction")
    def test_comparison_starts_polls_and_appears_in_history(self, create, poll):
        create.return_value = {"id": "prediction-123", "status": "starting", "output_urls": [], "error": ""}
        poll.return_value = {
            "id": "prediction-123", "status": "succeeded", "output_urls": ["https://images.example/result.png"], "error": "",
        }
        response = self.client.post(
            reverse("create_generation"),
            {"prompt": "A quiet mountain lake", "models": ["flux-pro"]},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        job = response.json()
        self.assertEqual(job["status"], "processing")
        result = self.client.get(reverse("generation_status", args=[job["id"]])).json()
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(result["models"][0]["images"], poll.return_value["output_urls"])
        self.assertEqual(self.client.get(reverse("generation_history")).json(), {"items": [result]})

    @override_settings(REPLICATE_API_TOKEN="test-token")
    @patch("generator.services.ReplicateProvider.get_prediction")
    @patch("generator.services.ReplicateProvider.create_prediction")
    def test_retry_replaces_only_the_failed_prediction(self, create, poll):
        prompt = "An alpine observatory beneath the aurora"
        flux_image = "https://images.example/flux.png"

        def first_attempt(model, prompt):
            if model == "sdxl-lightning":
                raise ProviderError("Replicate rate limited this model.")
            return {"id": "original-flux", "status": "succeeded", "output_urls": [flux_image], "error": ""}

        create.side_effect = first_attempt
        created = self.client.post(reverse("create_generation"), {"prompt": prompt, "models": ["sdxl-lightning", "flux-pro"]}, content_type="application/json")
        self.assertEqual(created.status_code, 201)
        job = created.json()
        cache.delete(START_SLOT_KEY)
        job = self.client.get(reverse("generation_status", args=[job["id"]])).json()
        self.assertTrue(job["models"][0]["can_retry"])
        self.assertFalse(job["models"][1]["can_retry"])

        create.reset_mock(side_effect=True)
        create.return_value = {"id": "retry-sdxl", "status": "starting", "output_urls": [], "error": ""}
        cache.delete(START_SLOT_KEY)
        retry_url = reverse("retry_model", args=[job["id"], "sdxl-lightning"])
        retried = self.client.post(retry_url)
        self.assertEqual(retried.status_code, 200)
        self.assertEqual(retried.json()["status"], "processing")
        self.assertEqual(retried.json()["models"][1]["images"], [flux_image])
        self.assertEqual(self.client.post(retry_url).status_code, 409)
        create.assert_called_once_with("sdxl-lightning", prompt)

        poll.return_value = {"id": "retry-sdxl", "status": "succeeded", "output_urls": ["https://images.example/retry.png"], "error": ""}
        finished = self.client.get(reverse("generation_status", args=[job["id"]])).json()
        self.assertEqual(finished["status"], "succeeded")
        self.assertEqual([model["images"] for model in finished["models"]], [poll.return_value["output_urls"], [flux_image]])
        poll.assert_called_once_with("retry-sdxl", kind="image")
        self.assertEqual(GenerationRequest.objects.count(), 1)

    @override_settings(REPLICATE_API_TOKEN="test-token")
    @patch("generator.services.ReplicateProvider.get_prediction")
    def test_slow_poll_cannot_revert_a_finished_model(self, poll):
        record = GenerationRequest.objects.create(prompt="An alpine observatory", status="processing")
        item = ModelGeneration.objects.create(request=record, model_key="flux-pro", model_name="FLUX", prediction_id="flux", status="starting")
        image = "https://images.example/flux.png"

        def late_poll(prediction_id, kind):
            ModelGeneration.objects.filter(pk=item.pk).update(status="succeeded", output_urls=[image])
            return {"id": prediction_id, "status": "processing", "output_urls": [], "error": ""}

        poll.side_effect = late_poll
        result = self.client.get(reverse("generation_status", args=[record.public_id])).json()
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(result["models"][0]["images"], [image])

    @override_settings(REPLICATE_API_TOKEN="test-token")
    @patch("generator.providers.requests.get")
    def test_provider_key_rejection_stops_polling_and_explains_how_to_fix_it(self, get):
        get.return_value = Response()
        get.return_value.status_code = 401
        record = GenerationRequest.objects.create(prompt="An alpine observatory", status="processing")
        ModelGeneration.objects.create(
            request=record, model_key="flux-pro", model_name="FLUX", prediction_id="flux", status="processing",
        )
        url = reverse("generation_status", args=[record.public_id])
        result = self.client.get(url).json()
        self.assertEqual(result["status"], "failed")
        self.assertIn("Check the key and try again.", result["models"][0]["error"])
        self.assertTrue(result["models"][0]["can_retry"])
        self.client.get(url)
        get.assert_called_once()

    @override_settings(REPLICATE_API_TOKEN="test-token")
    @patch("generator.providers.requests.post")
    def test_replicate_billing_error_is_identified_in_saved_results(self, post):
        payment_required = Response()
        payment_required.status_code = 402
        post.side_effect = [
            payment_required,
            self._provider_response({
                "id": "finished", "status": "succeeded", "output": ["https://images.example/output.png"],
            }),
        ]
        response = self.client.post(reverse("create_generation"), {
            "prompt": "A quiet mountain lake", "models": ["sdxl-lightning", "flux-pro"],
        }, content_type="application/json")
        self.assertEqual(response.status_code, 201)
        comparison = response.json()
        self.assertTrue(comparison["models"][0]["replicate_billing_required"])
        cache.delete(START_SLOT_KEY)
        result = self.client.get(reverse("generation_status", args=[comparison["id"]])).json()
        self.assertEqual(result["status"], "succeeded")
        self.assertTrue(result["models"][0]["can_retry"])
        self.assertFalse(result["models"][1]["replicate_billing_required"])
        self.assertEqual(self.client.get(reverse("generation_history")).json()["items"], [result])


@override_settings(
    ROOT_URLCONF="model_lens_project.hosted_urls",
    LOGIN_URL="login",
    MIDDLEWARE=[*settings.MIDDLEWARE, "django.contrib.auth.middleware.LoginRequiredMiddleware"],
    STORAGES={"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}},
    MODELLENS_OWNER_SETUP_HASH=sha256(b"one-time-test-code").hexdigest(),
    MODELLENS_PUBLIC_ACCESS=True,
    REPLICATE_API_TOKEN="",
    DEEPSEEK_API_TOKEN="",
)
class HostedAccessTests(TestCase):
    def setUp(self):
        cache.clear()

    @override_settings(MODELLENS_CONTACT_EMAIL="contact+modellens@example.com")
    def test_visitors_can_read_terms_and_find_project_links_before_signing_in(self):
        for route in ("login", "terms"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertContains(response, "https://github.com/durgaprasad-mr")
                self.assertContains(response, "https://github.com/durgaprasad-mr/ModelLens")
                self.assertContains(response, 'href="mailto:contact%2Bmodellens@example.com"')
                self.assertContains(response, 'href="/terms/"')
        self.assertContains(self.client.get(reverse("terms")), "Prompts, history, and provider charges")
        self.assertEqual(self.client.post(reverse("terms")).status_code, 405)

    def test_public_can_try_the_demo_but_private_routes_require_sign_in(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, 'id="demo-examples"')
        self.assertContains(response, "Run sample comparison")
        self.assertNotContains(response, 'id="history-list"')
        for route in ("generation_history", "create_generation", "provider_settings", "generate"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(reverse("login")))
        self.assertEqual(self.client.get(reverse("health")).status_code, 200)
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
        self.assertEqual(self.client.get(reverse("signup")).status_code, 200)
        response = self.client.post(reverse("retry_model", args=[uuid4(), "flux-pro"]))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_public_registration_reserves_owner_and_creates_a_regular_user(self):
        url = reverse("signup")
        credentials = {"password1": "paper-trail-coast-71", "password2": "paper-trail-coast-71"}
        self.assertContains(self.client.post(url, {"username": "Owner", **credentials}), "Choose a different username.")
        self.assertFalse(get_user_model().objects.exists())
        self.assertRedirects(
            self.client.post(url, {"username": "visitor", **credentials}),
            reverse("provider_settings"), fetch_redirect_response=False,
        )
        user = get_user_model().objects.get(username="visitor")
        self.assertTrue(user.check_password(credentials["password1"]))
        self.assertFalse(user.is_staff or user.is_superuser)
        self.assertNotContains(self.client.get(reverse("home")), 'id="demo-examples"')

    @override_settings(REPLICATE_API_TOKEN="owner-environment-token")
    @patch("generator.providers.requests.post")
    def test_visitor_needs_a_personal_key_and_uses_it_for_live_runs(self, post):
        user = get_user_model().objects.create_user(username="visitor")
        self.client.force_login(user)
        url = reverse("create_generation")
        run = {"prompt": "Observe the lunar surface", "models": ["flux-pro"]}
        self.assertEqual(self.client.post(url, run, content_type="application/json").status_code, 503)
        post.assert_not_called()

        personal_key = "r8_" + "v" * 40
        provider = reverse("provider_settings")
        self.assertRedirects(self.client.post(provider, {"token": personal_key}), provider)
        credential = ProviderCredential.objects.get(account=user, provider="replicate")
        self.assertNotIn(personal_key.encode(), bytes(credential.encrypted_token))
        self.assertNotContains(self.client.get(provider), personal_key)
        post.return_value = GenerationApiTests._provider_response({
            "id": "visitor-model", "status": "succeeded", "output": "https://images.example/visitor.png",
        })
        created = self.client.post(url, run, content_type="application/json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], f"Bearer {personal_key}")
        self.assertEqual(GenerationRequest.objects.get(public_id=created.json()["id"]).account_id, user.pk)
        self.assertEqual(get_replicate_token(), "owner-environment-token")

    @patch("generator.providers.requests.post")
    def test_cloudflare_image_run_uses_a_private_token_and_expires(self, post):
        user = get_user_model().objects.create_user(username="cloudflare-visitor")
        self.client.force_login(user)
        account = "a" * 32
        token = "c" * 40
        provider_url = reverse("provider_settings")
        self.assertRedirects(self.client.post(provider_url, {
            "provider": "cloudflare", "cloudflare-account_id": account, "cloudflare-token": token,
        }), provider_url)
        self.assertEqual(get_provider_token("cloudflare", user.pk), f"{account}:{token}")
        self.assertNotContains(self.client.get(provider_url), token)

        image_data = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jK4kAAAAASUVORK5CYII="
        post.return_value = GenerationApiTests._provider_response({"success": True, "result": {"image": image_data}})
        response = self.client.post(reverse("create_generation"), {
            "provider": "cloudflare", "prompt": "A quiet mountain lake", "models": ["cloudflare-lucid-origin"],
        }, content_type="application/json")
        self.assertEqual(response.status_code, 201)
        comparison = response.json()
        self.assertEqual(comparison["status"], "succeeded")
        self.assertTrue(post.call_args.args[0].endswith(f"/{account}/ai/run/@cf/leonardo/lucid-origin"))
        self.assertEqual(post.call_args.kwargs["json"], {
            "width": 512, "height": 512, "num_steps": 12, "prompt": "A quiet mountain lake",
        })
        image_path = comparison["models"][0]["images"][0]
        image = self.client.get(image_path)
        self.assertEqual(image["Content-Type"], "image/png")
        self.assertEqual(image.content, b64decode(image_data))

        visitor = Client()
        self.assertEqual(visitor.get(image_path).status_code, 302)
        visitor.force_login(get_user_model().objects.create_user(username="other-visitor"))
        self.assertEqual(visitor.get(image_path).status_code, 404)
        caches["comparison_images"].delete(image_path)
        self.assertEqual(self.client.get(image_path).status_code, 410)

    def test_history_pages_remain_stable_when_a_new_run_arrives(self):
        alice = get_user_model().objects.create_user(username="alice")
        self.client.force_login(alice)
        records = GenerationRequest.objects.bulk_create([
            GenerationRequest(account=alice, prompt=f"Run {index}") for index in range(21)
        ])
        # Force ties to exercise the secondary ordering at the page boundary.
        GenerationRequest.objects.filter(account=alice).update(created_at=timezone.now())
        url = reverse("generation_history")
        first = self.client.get(url).json()
        self.assertEqual([item["id"] for item in first["items"]],
                         [str(record.public_id) for record in reversed(records[1:])])
        GenerationRequest.objects.create(account=alice, prompt="New run")
        second = self.client.get(url, {"before": first["next_before"]}).json()
        self.assertEqual([item["id"] for item in second["items"]], [str(records[0].public_id)])
        self.assertNotIn("next_before", second)
        self.assertEqual(self.client.get(url, {"before": "invalid"}).status_code, 400)
        self.client.force_login(get_user_model().objects.create_user(username="bob"))
        self.assertEqual(self.client.get(url, {"before": first["next_before"]}).status_code, 404)

    def test_history_status_retry_and_legacy_results_are_account_scoped(self):
        User = get_user_model()
        owner = User.objects.create_user(username="owner")
        alice = User.objects.create_user(username="alice")
        bob = User.objects.create_user(username="bob")
        legacy = GenerationRequest.objects.create(prompt="Owner's saved run", status="failed")
        personal = GenerationRequest.objects.create(account=alice, prompt="Alice's saved run", status="failed")
        for record in (legacy, personal):
            ModelGeneration.objects.create(request=record, model_key="flux-pro", model_name="FLUX", status="failed")
        for user, allowed in ((owner, legacy), (alice, personal), (bob, None)):
            with self.subTest(user=user.username):
                client = Client()
                client.force_login(user)
                runs = client.get(reverse("generation_history")).json()["items"]
                self.assertEqual([run["id"] for run in runs], [str(allowed.public_id)] if allowed else [])
                for record in (legacy, personal):
                    detail = reverse("generation_status", args=[record.public_id])
                    self.assertEqual(client.get(detail).status_code, 200 if record == allowed else 404)
                    self.assertEqual(client.get(reverse("results", args=[record.pk])).status_code,
                                     200 if record == allowed else 404)
                    if record != allowed:
                        retry = reverse("retry_model", args=[record.public_id, "flux-pro"])
                        self.assertEqual(client.post(retry).status_code, 404)

    def test_one_time_owner_setup_and_private_provider_key(self):
        setup = reverse("setup_owner")
        provider = reverse("provider_settings")
        credentials = {"new_password1": "tree-candle-fog-fence-12", "new_password2": "tree-candle-fog-fence-12"}
        self.assertEqual(self.client.post(setup, {**credentials, "setup_code": "wrong"}).status_code, 200)
        self.assertRedirects(
            self.client.post(setup, {**credentials, "setup_code": "one-time-test-code"}),
            provider, fetch_redirect_response=False,
        )
        self.assertRedirects(self.client.get(setup), reverse("login"), fetch_redirect_response=False)

        with TemporaryDirectory() as data_dir:
            token_file = Path(data_dir) / "replicate.enc"
            token = "r8_" + "a" * 40
            deepseek_file = Path(data_dir) / "deepseek.enc"
            deepseek_token = "sk-" + "b" * 32
            with self.settings(REPLICATE_TOKEN_FILE=token_file, DEEPSEEK_TOKEN_FILE=deepseek_file):
                self.assertRedirects(self.client.post(provider, {"token": token}), provider)
                self.assertEqual(get_replicate_token(), token)
                self.assertNotIn(token.encode(), token_file.read_bytes())
                self.assertNotContains(self.client.get(provider), token)
                self.assertRedirects(self.client.post(provider, {"provider": "deepseek", "deepseek-token": deepseek_token}), provider)
                self.assertEqual(get_provider_token("deepseek"), deepseek_token)
                self.assertNotIn(deepseek_token.encode(), deepseek_file.read_bytes())
                self.assertNotContains(self.client.get(provider), deepseek_token)
                self.client.post(reverse("logout"))
                self.assertEqual(self.client.get(provider).status_code, 302)


@override_settings(STORAGES={"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class AuditFixTests(TestCase):
    @override_settings(REPLICATE_API_TOKEN="", MODELLENS_PUBLIC_ACCESS=False)
    def test_missing_key_message_names_the_environment_variable_locally(self):
        response = self.client.post(
            reverse("create_generation"),
            {"prompt": "A quiet mountain lake", "models": ["flux-pro"]},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 503)
        self.assertIn("REPLICATE_API_TOKEN", response.json()["error"])
        self.assertNotIn("Provider settings", response.json()["error"])

    @override_settings(MODELLENS_PUBLIC_ACCESS=True)
    def test_missing_key_message_points_to_provider_settings_when_hosted(self):
        from .credentials import missing_key_message

        self.assertIn("Provider settings", missing_key_message("replicate"))
        with override_settings(MODELLENS_PUBLIC_ACCESS=False):
            self.assertIn("CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN", missing_key_message("cloudflare"))

    def test_home_page_has_analysis_panel_and_renderer(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, 'id="analysis-panel"')
        app_js = (Path(settings.BASE_DIR) / "static/generator/app.js").read_text(encoding="utf-8")
        self.assertIn("renderAnalysis", app_js)
        self.assertIn("analysis.mean_pairwise_cosine", app_js)


@override_settings(
    ROOT_URLCONF="model_lens_project.hosted_urls",
    MODELLENS_PUBLIC_ACCESS=True,
    MODELLENS_OWNER_SETUP_HASH=sha256(b"one-time-test-code").hexdigest(),
    STORAGES={"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}},
)
class OwnerSetupRateLimitTests(TestCase):
    def test_owner_setup_attempts_are_rate_limited(self):
        cache.clear()
        setup = reverse("setup_owner")
        credentials = {"new_password1": "tree-candle-fog-fence-12", "new_password2": "tree-candle-fog-fence-12"}
        for _ in range(10):
            self.assertEqual(
                self.client.post(setup, {**credentials, "setup_code": "wrong"}).status_code, 200,
            )
        self.assertEqual(
            self.client.post(setup, {**credentials, "setup_code": "one-time-test-code"}).status_code, 429,
        )
        cache.clear()


class StaticDemoTests(TestCase):
    @override_settings(STORAGES={"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
    def test_demo_models_json_matches_catalog_and_samples(self):
        from .catalog import MODES, model_supports_mode
        from .demo import sample_comparisons

        demo_dir = Path(settings.BASE_DIR) / "demo"
        data = json.loads((demo_dir / "models.json").read_text(encoding="utf-8"))
        self.assertEqual(data["counts"]["total"], len(MODEL_CATALOG))
        self.assertEqual({m["key"] for m in data["models"]}, set(MODEL_CATALOG))
        for mode in MODES:
            expected = sum(model_supports_mode(m, mode) for m in MODEL_CATALOG.values())
            self.assertEqual(data["counts"][mode], expected)
            self.assertEqual(set(data["samples"][mode]["outputs"]), set(sample_comparisons()[mode]["outputs"]))
        for entry in data["models"]:
            self.assertEqual(entry["live_verified"], MODEL_CATALOG[entry["key"]].get("live_verified"))
        for output in data["samples"]["image"]["outputs"].values():
            for image in output["images"]:
                name = image.rsplit("/", 1)[-1]
                self.assertTrue((Path(settings.BASE_DIR) / "static/generator/demo" / name).is_file(), image)
        # Every model gets an illustrative sample card in each supported mode.
        for entry in data["models"]:
            for mode in MODES:
                self.assertEqual(entry["has_sample"][mode], mode in entry["modes"])
        app_js = (demo_dir / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("No bundled sample", app_js)
        index = (demo_dir / "index.html").read_text(encoding="utf-8")
        self.assertIn("Cards marked Live are real outputs", index)
        self.assertIn("Cards marked Sample are illustrative", index)
        self.assertIn("never stored, logged, or included in share links", index)
        # BYOK live runs: replicate models carry their provider call shape.
        replicate_entries = [e for e in data["models"] if e["provider"] == "replicate"]
        self.assertTrue(replicate_entries)
        self.assertTrue(all(e["replicate_id"] for e in replicate_entries))
        self.assertTrue((demo_dir / "api" / "run.js").exists())
