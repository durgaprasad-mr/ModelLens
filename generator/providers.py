from __future__ import annotations

import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from math import ceil, isfinite
from typing import Any
from urllib.parse import urlparse

import requests

from .credentials import get_provider_token, get_replicate_token


class ProviderError(Exception):
    """A safe, user-displayable provider failure."""


class ProviderRequestRejected(ProviderError):
    """A provider response that requires a change before another attempt."""


class ProviderRateLimited(ProviderError):
    def __init__(self, retry_after: int, provider: str = "Replicate"):
        self.retry_after = retry_after
        self.provider = provider
        super().__init__(f"{provider} is still rate limiting requests. Wait a moment and retry this model.")


# Each allowlisted model uses either a pinned version or Replicate's official model endpoint.
MODEL_CATALOG: dict[str, dict[str, str]] = {
    "sdxl-lightning": {
        "name": "SDXL Lightning 4-Step",
        "id": "bytedance/sdxl-lightning-4step",
        "version": "5f24084160c9089501c1b3545d9be3c27883ae2239b6f412990e82d4a6210f8f",
        "description": "Fast SDXL image generation for rapid prompt comparisons.",
        "category": "Fast",
    },
    "flux-pro": {
        "name": "FLUX 1.1 Pro",
        "id": "black-forest-labs/flux-1.1-pro",
        "version": "609793a667ed94b210242837d3c3c9fc9a64ae93685f15d75002ba0ed9a97f2b",
        "description": "High-fidelity generation with strong prompt comprehension.",
        "category": "Photoreal",
    },
    "recraft-v3": {
        "name": "Recraft V3",
        "id": "recraft-ai/recraft-v3",
        "version": "9507e61ddace8b3a238371b17a61be203747c5081ea6070fecd3c40d27318922",
        "description": "Versatile image generation, including graphic and text-heavy styles.",
        "category": "Design",
    },
    "sd-3-5-large": {
        "name": "Stable Diffusion 3.5 Large",
        "id": "stability-ai/stable-diffusion-3.5-large",
        "version": "2fdf9488b53c1e0fd3aef7b477def1c00d1856a38466733711f9c769942598f5",
        "description": "Detailed outputs with strong composition and typography.",
        "category": "Open weights",
    },
    "flux-schnell": {
        "name": "FLUX.1 Schnell",
        "id": "black-forest-labs/flux-schnell",
        "description": "A fast FLUX model for testing early compositions and prompt variations.",
        "category": "Fast",
    },
    "flux-2-pro": {
        "name": "FLUX.2 Pro",
        "id": "black-forest-labs/flux-2-pro",
        "description": "Detailed scenes with multiple subjects and precise color instructions.",
        "category": "Photoreal",
    },
    "ideogram-v3-turbo": {
        "name": "Ideogram 3.0 Turbo",
        "id": "ideogram-ai/ideogram-v3-turbo",
        "description": "Compare lettering, posters, and layouts that depend on legible text.",
        "category": "Typography",
    },
    "seedream-4-5": {
        "name": "Seedream 4.5",
        "id": "bytedance/seedream-4.5",
        "description": "Compare structured scenes, editorial images, and detailed visual briefs.",
        "category": "Design",
    },
    "nano-banana": {
        "name": "Nano Banana",
        "id": "google/nano-banana",
        "description": "Explore how Google's model interprets layered instructions and visual concepts.",
        "category": "General",
    },
    "gpt-5-mini": {
        "name": "GPT-5 mini",
        "id": "openai/gpt-5-mini",
        "kind": "text",
        "description": "Compare OpenAI's ChatGPT model family on writing and structured answers.",
        "category": "OpenAI",
        "token_limit": "max_completion_tokens",
    },
    "claude-haiku": {
        "name": "Claude Haiku 4.5",
        "id": "anthropic/claude-4.5-haiku",
        "kind": "text",
        "description": "A fast Claude model for summaries and explanations.",
        "category": "Anthropic",
        "token_limit": "max_tokens",
    },
    "gemini-flash": {
        "name": "Gemini 3 Flash",
        "id": "google/gemini-3-flash",
        "kind": "text",
        "description": "Compare how Gemini follows detailed instructions and explains decisions.",
        "category": "Google",
        "token_limit": "max_output_tokens",
    },
    "deepseek-flash": {
        "name": "DeepSeek V4.1 Flash",
        "id": "deepseek-flash",
        "kind": "text",
        "provider": "deepseek",
        "description": "Compare DeepSeek on writing and structured answers.",
        "category": "DeepSeek",
    },
    "claude-sonnet": {
        "name": "Claude Sonnet 4.6",
        "id": "anthropic/claude-sonnet-4.6",
        "kind": "text",
        "description": "Try longer writing, code explanations, and multi-step instructions.",
        "category": "Anthropic",
        "token_limit": "max_tokens",
    },
    "gpt-4-1-mini": {
        "name": "GPT-4.1 mini",
        "id": "openai/gpt-4.1-mini",
        "kind": "text",
        "description": "A smaller ChatGPT-family model for concise and structured writing.",
        "category": "OpenAI",
        "token_limit": "max_completion_tokens",
    },
    "llama-3": {
        "name": "Llama 3 8B Instruct",
        "id": "meta/meta-llama-3-8b-instruct",
        "kind": "text",
        "description": "An open-weight baseline for short writing and instruction following.",
        "category": "Meta",
        "token_limit": "max_tokens",
    },
    "granite-3-3": {
        "name": "Granite 3.3 8B Instruct",
        "id": "ibm-granite/granite-3.3-8b-instruct",
        "kind": "text",
        "description": "Compare IBM's open-weight model on structured answers and summaries.",
        "category": "IBM",
        "token_limit": "max_tokens",
    },
    "gpt-oss-20b": {
        "name": "GPT-OSS 20B",
        "id": "openai/gpt-oss-20b",
        "kind": "text",
        "description": "An OpenAI open-weight option for reasoning and instruction following.",
        "category": "OpenAI",
        "token_limit": "max_tokens",
    },
}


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

    def create_prediction(self, model_key: str, prompt: str) -> dict[str, Any]:
        model = MODEL_CATALOG[model_key]
        inputs: dict[str, Any] = {"prompt": prompt}
        if "token_limit" in model:
            inputs[model["token_limit"]] = 2048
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
            raise ProviderRequestRejected("Replicate requires credits or billing to run this model. Check your Replicate account.")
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
        if kind == "text":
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

    def create_prediction(self, model_key: str, prompt: str) -> dict[str, Any]:
        if not self.token:
            raise ProviderError("Add a DeepSeek API key in Provider settings to run this model.")
        try:
            response = requests.post(
                self.API_URL,
                headers={"Authorization": f"Bearer {self.token}"},
                json={
                    "model": MODEL_CATALOG[model_key]["id"],
                    "messages": [{"role": "user", "content": prompt}],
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
