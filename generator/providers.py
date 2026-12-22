from __future__ import annotations

import base64
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from math import ceil, isfinite
from typing import Any
from urllib.parse import urlparse

import requests

from .catalog import MODEL_CATALOG
from .credentials import get_provider_token, get_replicate_token

REPLICATE_BILLING_MESSAGE = "Replicate requires credits or billing to run this model. Check your Replicate account."
MAX_IMAGE_BYTES = 2 * 1024 * 1024


class ProviderError(Exception):
    """A safe, user-displayable provider failure."""


class ProviderRequestRejected(ProviderError):
    """A provider response that requires a change before another attempt."""


def _catalog_model(model_key: str) -> dict[str, Any]:
    model = MODEL_CATALOG.get(model_key)
    if model is None:
        raise ProviderRequestRejected("That model is not in the ModelLens catalog. Choose another model.")
    return model


class ProviderRateLimited(ProviderError):
    def __init__(self, retry_after: int, provider: str = "Replicate"):
        self.retry_after = retry_after
        self.provider = provider
        super().__init__(f"{provider} is still rate limiting requests. Wait a moment and retry this model.")


class ReplicateProvider:
    API_ROOT = "https://api.replicate.com/v1"
    API_URL = f"{API_ROOT}/predictions"

    def __init__(self, token: str | None = None, timeout: int = 25):
        self.token = get_replicate_token() if token is None else token
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        if not self.token:
            raise ProviderRequestRejected("Add a Replicate API key in Provider settings to run comparisons.")
        return {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}

    def create_prediction(self, model_key: str, prompt: str, *, image_url: str = "") -> dict[str, Any]:
        model = _catalog_model(model_key)
        inputs = {**model.get("input_defaults", {}), model.get("prompt_field", "prompt"): prompt}
        if "token_limit" in model:
            inputs[model["token_limit"]] = 2048
        if image_url:
            vision_input = model.get("vision_input")
            if not vision_input:
                raise ProviderRequestRejected("This model does not accept an image for analysis.")
            inputs[vision_input] = [image_url] if model.get("vision_list") else image_url
        payload = {"input": inputs}
        if "version" in model:
            url = self.API_URL
            payload["version"] = model["version"]
        else:
            url = f"{self.API_ROOT}/models/{model['id']}/predictions"
        try:
            response = requests.post(
                url,
                headers={**self._headers(), "Prefer": "wait=1"},
                json=payload,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise ProviderError("Could not reach Replicate. Please try again.") from exc
        if not response.ok:
            self._raise_provider_error(response)
        payload = self._response_payload(response)
        if not payload.get("id"):
            raise ProviderError("The provider returned an invalid prediction response.")
        return self._normalize(payload, model.get("kind", "image"))

    def get_prediction(self, prediction_id: str, kind: str = "image") -> dict[str, Any]:
        try:
            response = requests.get(
                f"{self.API_URL}/{prediction_id}",
                headers=self._headers(),
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise ProviderError("The generation status is temporarily unavailable.") from exc
        if not response.ok:
            self._raise_provider_error(response)
        return self._normalize(self._response_payload(response), kind)

    @staticmethod
    def _response_payload(response: requests.Response) -> dict[str, Any]:
        try:
            payload = response.json()
        except ValueError as exc:
            raise ProviderError("Replicate returned an invalid prediction response.") from exc
        if not isinstance(payload, dict):
            raise ProviderError("Replicate returned an invalid prediction response.")
        return payload

    @classmethod
    def _raise_provider_error(cls, response: requests.Response) -> None:
        if response.status_code == 429:
            raise ProviderRateLimited(cls._retry_delay(response))
        if response.status_code in (401, 403):
            raise ProviderRequestRejected("Replicate rejected the API key or its permissions. Check the key in Provider settings.")
        if response.status_code == 402:
            raise ProviderRequestRejected(REPLICATE_BILLING_MESSAGE)
        if response.status_code in (404, 410):
            raise ProviderRequestRejected("Replicate could not find this model or prediction. Try another model or retry this run.")
        # Surface the provider's validation detail (e.g. an input a model
        # schema rejects) instead of a bare HTTP code, so a comparison
        # failure is diagnosable. Truncated and never echoes credentials.
        detail = ""
        try:
            data = response.json()
        except ValueError:
            data = None
        if isinstance(data, dict):
            raw = data.get("detail") or data.get("title") or ""
            if isinstance(raw, str):
                detail = " ".join(raw.split())[:240]
        if response.status_code in (400, 422) and detail:
            raise ProviderRequestRejected(f"Replicate rejected this model's inputs: {detail}")
        raise ProviderError(
            f"Replicate could not process this request (HTTP {response.status_code})"
            + (f": {detail}" if detail else ".")
        )

    @staticmethod
    def _retry_delay(response: requests.Response) -> int:
        def seconds(value: Any) -> int | None:
            try:
                delay = float(value)
            except (ValueError, TypeError):
                return None
            return max(1, ceil(delay)) if isfinite(delay) and 0 <= delay <= 86400 else None

        header = response.headers.get("Retry-After")
        header_delay = seconds(header)
        if header and header_delay is None:
            try:
                retry_time = parsedate_to_datetime(header)
                header_delay = seconds((retry_time - datetime.now(timezone.utc)).total_seconds())
            except (TypeError, ValueError, OverflowError):
                pass
        try:
            data = response.json()
        except ValueError:
            data = None
        body_delay = seconds(data.get("retry_after")) if isinstance(data, dict) else None
        detail = data.get("detail") if isinstance(data, dict) else None
        detail_match = re.search(r"\bin\s+~?(\d+)\s*(?:s\b|sec(?:ond)?s?\b)", detail, re.IGNORECASE) if isinstance(detail, str) else None
        detail_delay = seconds(detail_match.group(1)) if detail_match else None
        return max(header_delay or 0, body_delay or 0, detail_delay or 0) or 30

    @staticmethod
    def _output_strings(raw_output: Any) -> list[str]:
        """Flatten the output shapes Replicate models actually return.

        Plain string, list of strings, and dict/nested forms such as
        {"url": ...}, {"image": ...}, {"images": [...]}, {"text": ...}
        or [{"url": ...}] all occur across the catalog; dropping the
        dict forms made succeeded predictions look like empty failures.
        """
        if isinstance(raw_output, str):
            return [raw_output]
        if isinstance(raw_output, list):
            strings: list[str] = []
            for item in raw_output:
                strings.extend(ReplicateProvider._output_strings(item))
            return strings
        if isinstance(raw_output, dict):
            for field in ("url", "image", "images", "output", "text", "content"):
                if field in raw_output:
                    return ReplicateProvider._output_strings(raw_output[field])
        return []

    @staticmethod
    def _normalize(payload: dict[str, Any], kind: str = "image") -> dict[str, Any]:
        strings = ReplicateProvider._output_strings(payload.get("output"))
        urls = []
        output_text = ""
        if kind in ("text", "vision"):
            output_text = "".join(strings).strip()
        else:
            for candidate in strings:
                try:
                    parsed = urlparse(candidate)
                except ValueError:
                    continue
                if parsed.scheme == "https" and parsed.netloc:
                    urls.append(candidate)
        status = payload.get("status", "processing")
        if status not in ("starting", "processing", "succeeded", "failed", "canceled"):
            status = "processing"
        error = ""
        if status in ("failed", "canceled"):
            raw_error = payload.get("error")
            detail = " ".join(raw_error.split())[:240] if isinstance(raw_error, str) else ""
            error = detail or f"Replicate reported that this model {'failed' if status == 'failed' else 'was canceled'}."
        if status == "succeeded" and not (urls or output_text):
            status, error = "failed", "The model returned no usable output."
        return {
            "id": str(payload.get("id", "")),
            "status": status,
            "output_urls": urls,
            "output_text": output_text,
            "error": error,
        }


class DeepSeekProvider:
    API_URL = "https://api.deepseek.com/chat/completions"

    def __init__(self, token: str | None = None):
        self.token = get_provider_token("deepseek") if token is None else token

    def create_prediction(self, model_key: str, prompt: str, *, image_url: str = "") -> dict[str, Any]:
        if not self.token:
            raise ProviderError("Add a DeepSeek API key in Provider settings to run this model.")
        content: str | list[dict[str, Any]] = prompt
        if image_url:
            content = [
                {"type": "image_url", "image_url": {"url": image_url}},
                {"type": "text", "text": prompt},
            ]
        try:
            response = requests.post(
                self.API_URL,
                headers={"Authorization": f"Bearer {self.token}"},
                json={
                    "model": _catalog_model(model_key)["id"],
                    "messages": [{"role": "user", "content": content}],
                    "thinking": {"type": "disabled"},
                    "max_tokens": 2048,
                },
                timeout=25,
            )
        except requests.RequestException as exc:
            raise ProviderError("Could not complete the DeepSeek request. Please try again.") from exc
        if response.status_code == 429:
            raise ProviderRateLimited(ReplicateProvider._retry_delay(response), provider="DeepSeek")
        if response.status_code in (401, 403):
            raise ProviderError("DeepSeek rejected the server's API key.")
        if response.status_code == 402:
            raise ProviderError("DeepSeek requires credits to run this model.")
        if not response.ok:
            raise ProviderError(f"DeepSeek could not process this request (HTTP {response.status_code}).")
        try:
            payload = response.json()
            content = payload["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderError("DeepSeek returned an invalid response.") from exc
        if isinstance(content, list):  # OpenAI-style content parts
            content = "".join(
                part.get("text", "") for part in content if isinstance(part, dict)
            )
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("DeepSeek returned no usable answer.")
        return {
            "id": str(payload.get("id", "")),
            "status": "succeeded",
            "output_urls": [],
            "output_text": content.strip(),
            "error": "",
        }


class CloudflareProvider:
    API_ROOT = "https://api.cloudflare.com/client/v4/accounts"

    def __init__(self, token: str):
        self.account_id, _, self.api_token = token.partition(":")

    def create_prediction(self, model_key: str, prompt: str, *, image_url: str = "") -> dict[str, Any]:
        if image_url:
            raise ProviderRequestRejected("Cloudflare models in ModelLens do not accept an image for analysis.")
        if not re.fullmatch(r"[a-fA-F0-9]{32}", self.account_id) or not self.api_token:
            raise ProviderRequestRejected("Add your Cloudflare Account ID and Workers AI token in Provider settings.")
        model = _catalog_model(model_key)
        inputs = {**model.get("input_defaults", {}), "prompt": prompt}
        if "token_limit" in model:
            inputs[model["token_limit"]] = 768
        try:
            response = requests.post(
                f"{self.API_ROOT}/{self.account_id}/ai/run/{model['id']}",
                headers={"Authorization": f"Bearer {self.api_token}"},
                json=inputs,
                timeout=(6, 40),
            )
        except requests.RequestException as exc:
            raise ProviderError("Cloudflare did not finish the request. Please try again.") from exc

        try:
            payload = response.json()
        except ValueError:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        if not response.ok or payload.get("success") is False:
            self._raise_error(response, payload)
        result = payload.get("result", payload)
        if not isinstance(result, dict):
            raise ProviderError("Cloudflare returned an invalid response.")

        prediction = {"id": "", "status": "succeeded", "output_urls": [], "error": ""}
        if model.get("kind", "image") == "image":
            image, content_type = self._decode_image(result.get("image"))
            return {**prediction, "image_bytes": image, "image_content_type": content_type}
        answer = result.get("response")
        if not isinstance(answer, str):
            try:
                answer = result["choices"][0]["message"]["content"]
            except (TypeError, KeyError, IndexError):
                answer = None
        if isinstance(answer, list):
            answer = "".join(part.get("text", "") for part in answer if isinstance(part, dict))
        if not isinstance(answer, str) or not answer.strip():
            raise ProviderError("Cloudflare returned no usable text.")
        return {**prediction, "output_text": answer.strip()}

    @staticmethod
    def _raise_error(response: requests.Response, payload: dict[str, Any]) -> None:
        errors = payload.get("errors")
        codes = [str(error.get("code")) for error in errors if isinstance(error, dict)] if isinstance(errors, list) else []
        if "3036" in codes:
            raise ProviderRequestRejected("Cloudflare’s free daily allowance is used up. Try again after midnight UTC.")
        if "5035" in codes or response.status_code == 402:
            raise ProviderRequestRejected("Cloudflare says this model requires a paid plan. Choose another Cloudflare model.")
        if "5016" in codes:
            raise ProviderRequestRejected("Cloudflare requires you to accept this model’s terms in your account.")
        if response.status_code in (401, 403):
            raise ProviderRequestRejected("Cloudflare rejected the account or token. Check the Workers AI permissions in Provider settings.")
        if response.status_code == 429:
            raise ProviderRateLimited(ReplicateProvider._retry_delay(response), provider="Cloudflare")
        raise ProviderError(f"Cloudflare could not run this model (HTTP {response.status_code}).")

    @staticmethod
    def _decode_image(encoded: Any) -> tuple[bytes, str]:
        message = "Cloudflare returned an unsupported image or the image was too large."
        if not isinstance(encoded, str) or len(encoded) > 4 * ((MAX_IMAGE_BYTES + 2) // 3):
            raise ProviderError(message)
        try:
            image = base64.b64decode(encoded, validate=True)
        except ValueError as exc:
            raise ProviderError(message) from exc
        if len(image) > MAX_IMAGE_BYTES:
            raise ProviderError(message)
        if image.startswith(b"\xff\xd8\xff"):
            return image, "image/jpeg"
        if image.startswith(b"\x89PNG\r\n\x1a\n"):
            return image, "image/png"
        if image[:4] == b"RIFF" and image[8:12] == b"WEBP":
            return image, "image/webp"
        raise ProviderError(message)
