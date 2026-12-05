from __future__ import annotations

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


class ProviderError(Exception):
    """A safe, user-displayable provider failure."""


class ProviderRequestRejected(ProviderError):
    """A provider response that requires a change before another attempt."""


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
        model = MODEL_CATALOG[model_key]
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
        raise ProviderError(f"Replicate could not process this request (HTTP {response.status_code}).")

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
    def _normalize(payload: dict[str, Any], kind: str = "image") -> dict[str, Any]:
        raw_output = payload.get("output")
        candidates = raw_output if isinstance(raw_output, list) else ([raw_output] if raw_output else [])
        strings = [value for value in candidates if isinstance(value, str)]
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
        error = "Replicate reported that this model failed." if status == "failed" else ""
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
                    "model": MODEL_CATALOG[model_key]["id"],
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
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("DeepSeek returned no usable answer.")
        return {
            "id": str(payload.get("id", "")),
            "status": "succeeded",
            "output_urls": [],
            "output_text": content.strip(),
            "error": "",
        }
