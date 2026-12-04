import json
import re
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from .credentials import get_replicate_token
from .models import GenerationRequest, ModelGeneration
from .providers import MODEL_CATALOG, ProviderError, ReplicateProvider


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
        models = {key: model for key, model in MODEL_CATALOG.items() if "version" not in model}
        self.assertTrue(models)
        for key, model in models.items():
            with self.subTest(model=key):
                ReplicateProvider().create_prediction(key, "A cloudy mountain lake")
                self.assertEqual(post.call_args.args[0], f"{ReplicateProvider.API_ROOT}/models/{model['id']}/predictions")
                self.assertEqual(post.call_args.kwargs["json"], {"input": {"prompt": "A cloudy mountain lake"}})

    def test_normalize_rejects_non_https_output_urls(self):
        result = ReplicateProvider._normalize({
            "id": "prediction-1", "status": "succeeded",
            "output": ["https://images.example/output.png", "http://unsafe.example/image.png", "javascript:alert(1)"],
        })
        self.assertEqual(result["output_urls"], ["https://images.example/output.png"])


class GenerationApiTests(TestCase):
    def setUp(self):
        cache.clear()

    @override_settings(STORAGES={"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
    def test_home_renders_the_model_catalog(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        catalog = re.search(r'<script id="model-catalog" type="application/json">(.*?)</script>', response.content.decode())
        self.assertIsNotNone(catalog)
        self.assertEqual([model["key"] for model in json.loads(catalog.group(1))], list(MODEL_CATALOG))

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

    @override_settings(REPLICATE_API_TOKEN="")
    def test_requires_server_provider_configuration(self):
        response = self.client.post(
            reverse("create_generation"),
            data='{"prompt":"A calm mountain lake at sunrise","models":["flux-pro"]}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 503)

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
        self.assertTrue(job["models"][0]["can_retry"])
        self.assertFalse(job["models"][1]["can_retry"])

        create.reset_mock(side_effect=True)
        create.return_value = {"id": "retry-sdxl", "status": "starting", "output_urls": [], "error": ""}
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
        poll.assert_called_once_with("retry-sdxl")
        self.assertEqual(GenerationRequest.objects.count(), 1)

    @override_settings(REPLICATE_API_TOKEN="test-token")
    @patch("generator.services.ReplicateProvider.get_prediction")
    def test_slow_poll_cannot_revert_a_finished_model(self, poll):
        record = GenerationRequest.objects.create(prompt="An alpine observatory", status="processing")
        item = ModelGeneration.objects.create(request=record, model_key="flux-pro", model_name="FLUX", prediction_id="flux", status="starting")
        image = "https://images.example/flux.png"

        def late_poll(prediction_id):
            ModelGeneration.objects.filter(pk=item.pk).update(status="succeeded", output_urls=[image])
            return {"id": prediction_id, "status": "processing", "output_urls": [], "error": ""}

        poll.side_effect = late_poll
        result = self.client.get(reverse("generation_status", args=[record.public_id])).json()
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(result["models"][0]["images"], [image])


@override_settings(
    ROOT_URLCONF="model_lens_project.hosted_urls",
    LOGIN_URL="login",
    MIDDLEWARE=[*settings.MIDDLEWARE, "django.contrib.auth.middleware.LoginRequiredMiddleware"],
    STORAGES={"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}},
    MODELLENS_OWNER_SETUP_HASH=sha256(b"one-time-test-code").hexdigest(),
    REPLICATE_API_TOKEN="",
)
class HostedAccessTests(TestCase):
    def test_public_requests_are_blocked_except_for_health_and_login(self):
        for route in ("home", "generation_history", "create_generation", "provider_settings"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(reverse("login")))
        self.assertEqual(self.client.get(reverse("health")).status_code, 200)
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
        response = self.client.post(reverse("retry_model", args=[uuid4(), "flux-pro"]))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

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
            with self.settings(REPLICATE_TOKEN_FILE=token_file):
                self.assertRedirects(self.client.post(provider, {"token": token}), provider)
                self.assertEqual(get_replicate_token(), token)
                self.assertNotIn(token.encode(), token_file.read_bytes())
                self.assertNotContains(self.client.get(provider), token)
                self.client.post(reverse("logout"))
                self.assertEqual(self.client.get(provider).status_code, 302)
