from typing import Any

ModelSpec = dict[str, Any]
MODES = ("image", "text", "vision")

DEVELOPERS = {
    "anthropic": "Anthropic",
    "black-forest-labs": "Black Forest Labs",
    "bytedance": "ByteDance",
    "deepseek": "DeepSeek",
    "google": "Google",
    "ibm-granite": "IBM",
    "ideogram-ai": "Ideogram",
    "krea": "Krea",
    "leonardo": "Leonardo",
    "meta": "Meta",
    "openai": "OpenAI",
    "recraft-ai": "Recraft",
    "sourceful": "Sourceful",
    "stability-ai": "Stability AI",
    "xai": "xAI",
    "qwen": "Alibaba Qwen",
    "moonshotai": "Moonshot AI",
    "minimax": "MiniMax",
    "zai": "Z.ai",
    "zai-org": "Z.ai",
    "amazon": "Amazon",
    "nvidia": "NVIDIA",
    "mistralai": "Mistral AI",
    "deepseek-ai": "DeepSeek",
    "bria": "Bria",
    "kwaivgi": "Kuaishou Kling",
    "wan-video": "Wan",
    "tencent": "Tencent",
    "prunaai": "Pruna AI",
    "leonardoai": "Leonardo",
}


def _image(name: str, model_id: str, category: str, description: str, **options: Any) -> ModelSpec:
    return {"name": name, "id": model_id, "category": category, "description": description, **options}


def _language(name: str, model_id: str, token_limit: str, description: str, **options: Any) -> ModelSpec:
    developer = DEVELOPERS[model_id.removeprefix("@cf/").partition("/")[0]]
    return {
        "name": name,
        "id": model_id,
        "kind": "text",
        "category": developer,
        "description": description,
        "token_limit": token_limit,
        **options,
    }


# Each allowlisted model uses either a pinned version or Replicate's official model endpoint.
MODEL_CATALOG: dict[str, ModelSpec] = {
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
        "description": "Explore how Google's Gemini image model interprets layered instructions and visual concepts.",
        "category": "General",
    },
    "claude-haiku": {
        "vision_input": "image",
        "name": "Claude Haiku 4.5",
        "id": "anthropic/claude-4.5-haiku",
        "kind": "text",
        "description": "A fast Claude model for summaries and explanations.",
        "category": "Anthropic",
        "token_limit": "max_tokens",
    },
    "gemini-flash": {
        "vision_input": "images",
        "vision_list": True,
        "name": "Gemini 3 Flash",
        "id": "google/gemini-3-flash",
        "kind": "text",
        "description": "Compare how Gemini follows detailed instructions and explains decisions.",
        "category": "Google",
        "token_limit": "max_output_tokens",
    },
    "deepseek-flash": {
        "vision_input": "image_url",
        "name": "DeepSeek V4.1 Flash",
        "id": "deepseek-flash",
        "kind": "text",
        "provider": "deepseek",
        "description": "Compare DeepSeek on writing and structured answers.",
        "category": "DeepSeek",
    },
    "claude-sonnet": {
        "vision_input": "image",
        "name": "Claude Sonnet 4.6",
        "id": "anthropic/claude-sonnet-4.6",
        "kind": "text",
        "description": "Try longer writing, code explanations, and multi-step instructions.",
        "category": "Anthropic",
        "token_limit": "max_tokens",
    },
    "gpt-4-1-mini": {
        "vision_input": "image_input",
        "vision_list": True,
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

MODEL_CATALOG.update({
    "nano-banana-2-1": _image(
        "Nano Banana 2.1", "google/nano-banana-2.1", "General",
        "Google's Gemini image model for precise instructions and sharp text rendering.",
        input_defaults={"aspect_ratio": "1:1"},
    ),
    "nano-banana-2": _image(
        "Nano Banana 2", "google/nano-banana-2", "Fast",
        "A Gemini image model for quick composition and character studies.",
        input_defaults={"aspect_ratio": "1:1"},
    ),
    "nano-banana-pro": _image(
        "Nano Banana Pro", "google/nano-banana-pro", "Design",
        "Google's Gemini image model for layouts, diagrams, and complex visual directions.",
        input_defaults={"aspect_ratio": "1:1"},
    ),
    "gpt-image-flare": _image(
        "GPT Image 2.6 Flare", "openai/gpt-image-2.6-flare", "Fast",
        "OpenAI's ChatGPT image family for fast generation and clear visual instructions.",
        input_defaults={"number_of_images": 1},
    ),
    "gpt-image-2": _image(
        "GPT Image 2", "openai/gpt-image-2", "General",
        "An OpenAI ChatGPT image model for exact layouts, text, and detailed scenes.",
        input_defaults={"number_of_images": 1},
    ),
    "recraft-v4": _image(
        "Recraft V4", "recraft-ai/recraft-v4", "Design",
        "Compare editorial illustrations, brand concepts, and graphic compositions.",
    ),
    "recraft-v4-pro": _image(
        "Recraft V4 Pro", "recraft-ai/recraft-v4-pro", "Design",
        "A higher-resolution Recraft option for material textures and fine graphic detail.",
    ),
    "grok-imagine": _image(
        "Grok Imagine", "xai/grok-imagine-image", "General",
        "xAI's image model for photographic and stylized scenes.",
    ),
    "flux-2-flex": _image(
        "FLUX.2 Flex", "black-forest-labs/flux-2-flex", "Typography",
        "Compare detailed scenes, lettering, and intricate patterns.",
    ),
    "flux-2-max": _image(
        "FLUX.2 Max", "black-forest-labs/flux-2-max", "Photoreal",
        "A higher-fidelity FLUX option for complex scenes and material studies.",
    ),
    "seedream-5-lite": _image(
        "Seedream 5 Lite", "bytedance/seedream-5-lite", "Design",
        "ByteDance's reasoning-assisted image model for structured prompts.",
        input_defaults={"max_images": 1, "sequential_image_generation": "disabled"},
    ),
    "krea-2-medium": _image(
        "Krea 2 Medium", "krea/krea-2-medium", "Illustration",
        "Compare painterly textures, illustration, and expressive art directions.",
    ),
    "krea-2-large": _image(
        "Krea 2 Large", "krea/krea-2-large", "Photoreal",
        "An option for photorealism and expressive artistic styles.",
    ),
    "ideogram-v3-balanced": _image(
        "Ideogram 3.0 Balanced", "ideogram-ai/ideogram-v3-balanced", "Typography",
        "Compare a second Ideogram tier on posters, signage, and graphics.",
    ),
    "riverflow-2-pro": _image(
        "Riverflow 2.0 Pro", "sourceful/riverflow-2.0-pro", "Design",
        "Sourceful's model for precise typography and design briefs.",
        prompt_field="instruction",
    ),
    "claude-sonnet-5": _language(
        "Claude Sonnet 5", "anthropic/claude-sonnet-5", "max_tokens",
        "Anthropic's Sonnet model for coding, writing, and visual reasoning.", vision_input="image",
    ),
    "claude-opus-5-5": _language(
        "Claude Opus 5.5", "anthropic/claude-opus-5.5", "max_tokens",
        "An Anthropic model for complex analysis and longer instructions.", vision_input="image",
    ),
    "claude-fable-5-2": _language(
        "Claude Fable 5.2", "anthropic/claude-fable-5.2", "max_tokens",
        "An Anthropic option for demanding reasoning and detailed visual tasks.", vision_input="image",
        input_defaults={"effort": "low"},
    ),
    "gemini-3-pro": _language(
        "Gemini 3 Pro", "google/gemini-3-pro", "max_output_tokens",
        "Compare Google's Gemini Pro on complex prompts and image questions.", vision_input="images", vision_list=True,
    ),
    "gemini-4-carbon": _language(
        "Gemini 4 Carbon", "google/gemini-4-carbon", "max_output_tokens",
        "Google's reasoning model for complex coding, science, and image questions.", vision_input="images", vision_list=True,
        input_defaults={"thinking_level": "low"},
    ),
    "gpt-4-1": _language(
        "GPT-4.1", "openai/gpt-4.1", "max_completion_tokens",
        "Compare an OpenAI ChatGPT-family model on instruction following and image questions.",
        vision_input="image_input", vision_list=True,
    ),
    "gpt-4o-mini": _language(
        "GPT-4o mini", "openai/gpt-4o-mini", "max_completion_tokens",
        "A compact ChatGPT-family option for short answers and visual analysis.",
        vision_input="image_input", vision_list=True,
    ),
    "gpt-5-6-luna": _language(
        "GPT-5.6 Luna", "openai/gpt-5.6-luna", "max_completion_tokens",
        "OpenAI's ChatGPT family for quick answers and high-volume tasks.",
        vision_input="image_input", vision_list=True,
    ),
    "gpt-5-6-terra": _language(
        "GPT-5.6 Terra", "openai/gpt-5.6-terra", "max_completion_tokens",
        "A balanced ChatGPT-family model for everyday text and vision tasks.",
        vision_input="image_input", vision_list=True,
    ),
    "gpt-5-6-sol": _language(
        "GPT-5.6 Sol", "openai/gpt-5.6-sol", "max_completion_tokens",
        "An OpenAI ChatGPT-family option for complex reasoning and code.",
        vision_input="image_input", vision_list=True,
    ),
    "gpt-oss-120b": _language(
        "GPT-OSS 120B", "openai/gpt-oss-120b", "max_tokens",
        "A larger open-weight OpenAI model for reasoning and instruction following.",
    ),
    "llama-3-70b": _language(
        "Llama 3 70B Instruct", "meta/meta-llama-3-70b-instruct", "max_tokens",
        "A larger Meta Llama baseline for explanations and longer answers.",
    ),
    "granite-4-1": _language(
        "Granite 4.1 8B", "ibm-granite/granite-4.1-8b", "max_tokens",
        "An IBM open-weight option for writing and structured outputs.",
    ),
    "deepseek-v4-pro": {
        "name": "DeepSeek V4 Pro",
        "id": "deepseek-v4-pro",
        "kind": "text",
        "provider": "deepseek",
        "description": "DeepSeek's frontier Pro model for hard reasoning and coding. Text only; V4.1 Pro is not released yet. Not live-verified yet.",
        "category": "DeepSeek",
        "live_verified": False,
    },
    "granite-vision-4-1": _language(
        "Granite Vision 4.1", "ibm-granite/granite-vision-4.1-4b", "max_tokens",
        "IBM's vision model for extracting information from charts, tables, and documents.",
        kind="vision", vision_input="images", vision_list=True,
    ),
})

MODEL_CATALOG.update({
    "cloudflare-flux-schnell": _image(
        "FLUX.1 Schnell", "@cf/black-forest-labs/flux-1-schnell", "Fast",
        "Black Forest Labs image generation using Cloudflare Workers AI.",
        provider="cloudflare", input_defaults={"steps": 4},
    ),
    "cloudflare-lucid-origin": _image(
        "Lucid Origin", "@cf/leonardo/lucid-origin", "Design",
        "Leonardo's image model for illustration, design, and text in images.",
        provider="cloudflare", input_defaults={"width": 512, "height": 512, "num_steps": 12},
    ),
    "cloudflare-gemma-4": _language(
        "Gemma 4 26B", "@cf/google/gemma-4-26b-a4b-it", "max_completion_tokens",
        "Google's open-weight model for text responses and explanations.",
        provider="cloudflare",
    ),
    "cloudflare-llama-3-3": _language(
        "Llama 3.3 70B", "@cf/meta/llama-3.3-70b-instruct-fp8-fast", "max_tokens",
        "Meta's model for text answers, writing, and instruction following.",
        provider="cloudflare",
    ),
})

# Added 22 Dec 2026: latest models across providers. Every entry below is
# labeled not live-verified; routing is covered by mocked tests only.
MODEL_CATALOG.update({
    "flux-3-image": _image(
        "FLUX 3 Image", "black-forest-labs/flux-3-image", "Photoreal",
        "Black Forest Labs' FLUX 3 text-to-image and editing model. Not live-verified yet.", live_verified=False,
    ),
    "flux-3-1-image": _image(
        "FLUX 3.1 Image", "black-forest-labs/flux-3.1-image", "Fast",
        "Black Forest Labs' fast FLUX 3.1 image model. Not live-verified yet.", live_verified=False,
    ),
    "flux-2-klein-9b": _image(
        "FLUX.2 Klein 9B", "black-forest-labs/flux-2-klein-9b", "Fast",
        "A compact FLUX.2 model for generation and editing. Not live-verified yet.", live_verified=False,
    ),
    "flux-2-klein-4b": _image(
        "FLUX.2 Klein 4B", "black-forest-labs/flux-2-klein-4b", "Fast",
        "A very fast FLUX.2 model for quick iteration. Not live-verified yet.", live_verified=False,
    ),
    "flux-2-dev": _image(
        "FLUX.2 Dev", "black-forest-labs/flux-2-dev", "General",
        "The open FLUX.2 development model. Not live-verified yet.", live_verified=False,
    ),
    "seedream-5-pro": _image(
        "Seedream 5 Pro", "bytedance/seedream-5-pro", "Design",
        "ByteDance's flagship Seedream 5 image model. Not live-verified yet.", live_verified=False,
    ),
    "nano-banana-3": _image(
        "Nano Banana 3", "google/nano-banana-3", "General",
        "Google's latest Gemini image model. Not live-verified yet.", live_verified=False,
    ),
    "imagen-4-ultra": _image(
        "Imagen 4 Ultra", "google/imagen-4-ultra", "Photoreal",
        "Google's highest-detail Imagen model. Not live-verified yet.", live_verified=False,
    ),
    "imagen-4-fast": _image(
        "Imagen 4 Fast", "google/imagen-4-fast", "Fast",
        "Google's fast Imagen model for quick iteration. Not live-verified yet.", live_verified=False,
    ),
    "recraft-v4-1": _image(
        "Recraft V4.1", "recraft-ai/recraft-v4.1", "Design",
        "Recraft's design-first model with integrated text rendering. Not live-verified yet.", live_verified=False,
    ),
    "recraft-v4-svg": _image(
        "Recraft V4 SVG", "recraft-ai/recraft-v4-svg", "Design",
        "Recraft's model for native editable SVG vector output. Not live-verified yet.", live_verified=False,
    ),
    "cloudflare-llama-4-scout": _language(
        "Llama 4 Scout 17B", "@cf/meta/llama-4-scout-17b-16e-instruct", "max_tokens",
        "Meta's Llama 4 Scout on Cloudflare Workers AI. Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-qwen3-8-27b": _language(
        "Qwen3.8 27B", "@cf/qwen/qwen3.8-27b", "max_tokens",
        "Alibaba's Qwen3.8 on Cloudflare Workers AI. Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-mistral-small-3-1": _language(
        "Mistral Small 3.1 24B", "@cf/mistralai/mistral-small-3.1-24b-instruct", "max_tokens",
        "Mistral Small on Cloudflare Workers AI. Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-gpt-oss-120b": _language(
        "GPT-OSS 120B", "@cf/openai/gpt-oss-120b", "max_tokens",
        "OpenAI's open-weight GPT-OSS on Cloudflare Workers AI. Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-deepseek-v4-1-flash": _language(
        "DeepSeek V4.1 Flash", "@cf/deepseek-ai/deepseek-v4.1-flash-1214", "max_tokens",
        "DeepSeek V4.1 Flash on Cloudflare Workers AI. Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-granite-4-micro": _language(
        "Granite 4.0 H Micro", "@cf/ibm-granite/granite-4.0-h-micro", "max_tokens",
        "IBM's compact Granite model on Cloudflare Workers AI. Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-glm-5-3": _language(
        "GLM-5.3", "@cf/zai-org/glm-5.3", "max_tokens",
        "Z.ai's flagship GLM model on Cloudflare Workers AI. Endpoint listed in Cloudflare's official model catalog (checked 22 Dec 2026). Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-gpt-oss-20b": _language(
        "GPT-OSS 20B", "@cf/openai/gpt-oss-20b", "max_tokens",
        "OpenAI's smaller open-weight GPT-OSS on Cloudflare Workers AI. Endpoint listed in Cloudflare's official model catalog (checked 22 Dec 2026). Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-flux-2-klein-9b": _image(
        "FLUX.2 Klein 9B", "@cf/black-forest-labs/flux-2-klein-9b", "Fast",
        "Black Forest Labs FLUX.2 Klein 9B on Cloudflare Workers AI. Endpoint listed in Cloudflare's official model catalog (checked 22 Dec 2026). Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-phoenix-1-0": _image(
        "Phoenix 1.0", "@cf/leonardo/phoenix-1.0", "Design",
        "Leonardo's Phoenix image model on Cloudflare Workers AI. Endpoint listed in Cloudflare's official model catalog (checked 22 Dec 2026). Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-qwen2-5-coder": _language(
        "Qwen2.5-Coder 32B", "@cf/qwen/qwen2.5-coder-32b-instruct", "max_tokens",
        "Alibaba's coding model on Cloudflare Workers AI. Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-flux-2-dev": _image(
        "FLUX.2 Dev", "@cf/black-forest-labs/flux-2-dev", "General",
        "Black Forest Labs FLUX.2 Dev on Cloudflare Workers AI. Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-flux-2-klein": _image(
        "FLUX.2 Klein", "@cf/black-forest-labs/flux-2-klein-4b", "Fast",
        "Black Forest Labs FLUX.2 Klein on Cloudflare Workers AI. Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
})

# Live Replicate check, 22 Dec 2026: every Replicate catalog ID was read
# with GET /v1/models/<id>. 36 IDs returned 404 and Imagen 4 predictions
# returned 410 (gone), so those 37 entries were removed. The 32 models
# below replace them: each endpoint was read live (200) with its input
# schema checked that day. Prediction smoke tests were blocked by 402
# (insufficient Replicate credit), so they stay not live-verified until a
# smoke prediction succeeds. The 11 pre-existing new image models whose
# endpoints exist (FLUX 3/3.1, FLUX.2 Klein/Dev, Seedream 5 Pro, Nano
# Banana 3, Imagen 4 Ultra/Fast, Recraft V4.1/SVG) carry the same label.
MODEL_CATALOG.update({
    "ideogram-4-5": _image(
        "Ideogram 4.5", "ideogram-ai/ideogram-4-5", "Typography",
        "Ideogram's model for graphic design and legible text. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "ideogram-v3-quality": _image(
        "Ideogram 3.0 Quality", "ideogram-ai/ideogram-v3-quality", "Typography",
        "Ideogram's quality tier for posters, signage, and graphics. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "gpt-image-2-6-sunburst": _image(
        "GPT Image 2.6 Sunburst", "openai/gpt-image-2.6-sunburst", "General",
        "OpenAI's ChatGPT image model for detailed scenes and readable text. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "bria-image-3-2": _image(
        "Bria Image 3.2", "bria/image-3.2", "General",
        "Bria's commercial-ready model trained on licensed data. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "bria-fibo": _image(
        "Bria FIBO", "bria/fibo", "General",
        "Bria's image model for controlled, structured generation. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "kling-v4-image": _image(
        "Kling V4 Image", "kwaivgi/kling-v4-image", "Photoreal",
        "Kuaishou's Kling image model for photographic scenes. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "wan-2-7-image": _image(
        "Wan 2.7 Image", "wan-video/wan-2.7-image", "General",
        "Wan's image model for detailed visual briefs. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "wan-2-7-image-pro": _image(
        "Wan 2.7 Image Pro", "wan-video/wan-2.7-image-pro", "Photoreal",
        "Wan's higher-quality image model. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "krea-3": _image(
        "Krea 3", "krea/krea-3", "Illustration",
        "Krea's model for expressive styles and illustration. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "lucid-origin": _image(
        "Lucid Origin", "leonardoai/lucid-origin", "Design",
        "Leonardo's image model for illustration, design, and text in images. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "hunyuan-image-3": _image(
        "Hunyuan Image 3", "tencent/hunyuan-image-3", "General",
        "Tencent's Hunyuan image generation model. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "minimax-image-01": _image(
        "MiniMax Image-01", "minimax/image-01", "General",
        "MiniMax's image generation model. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "seedream-4": _image(
        "Seedream 4", "bytedance/seedream-4", "Design",
        "ByteDance's Seedream image model for structured scenes. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "seedream-3": _image(
        "Seedream 3", "bytedance/seedream-3", "Design",
        "ByteDance's earlier Seedream image model. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "qwen-image": _image(
        "Qwen Image", "qwen/qwen-image", "Typography",
        "Alibaba's Qwen image model with strong text rendering. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "sana-sprint-1-6b": _image(
        "SANA Sprint 1.6B", "nvidia/sana-sprint-1.6b", "Fast",
        "NVIDIA's fast, compact SANA image model. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "z-image-turbo": _image(
        "Z-Image Turbo", "prunaai/z-image-turbo", "Fast",
        "Pruna AI's fast Z-Image model for quick iteration. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "p-image": _image(
        "P-Image", "prunaai/p-image", "General",
        "Pruna AI's image generation model. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "hidream-l1-fast": _image(
        "HiDream L1 Fast", "prunaai/hidream-l1-fast", "Fast",
        "Pruna AI's fast HiDream image model. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "recraft-v4-pro-svg": _image(
        "Recraft V4 Pro SVG", "recraft-ai/recraft-v4-pro-svg", "Design",
        "Recraft's pro model for native editable SVG vector output. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "flux-1-1-pro-ultra": _image(
        "FLUX 1.1 Pro Ultra", "black-forest-labs/flux-1.1-pro-ultra", "Photoreal",
        "Black Forest Labs' high-resolution FLUX option. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "flux-dev": _image(
        "FLUX.1 Dev", "black-forest-labs/flux-dev", "General",
        "The open FLUX.1 development model. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "sdxl": _image(
        "SDXL", "stability-ai/sdxl", "Open weights",
        "Stability AI's open SDXL image model. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "gpt-4o": _language(
        "GPT-4o", "openai/gpt-4o", "max_completion_tokens",
        "OpenAI's GPT-4o for writing and structured answers. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "gpt-5-2": _language(
        "GPT-5.2", "openai/gpt-5.2", "max_completion_tokens",
        "OpenAI's GPT-5.2 for reasoning, coding, and writing. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "gpt-5-4": _language(
        "GPT-5.4", "openai/gpt-5.4", "max_completion_tokens",
        "OpenAI's GPT-5.4 for reasoning, coding, and image questions. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", vision_input="image_input", vision_list=True, live_verified=False,
    ),
    "qwen3-235b-a22b-instruct-2507": _language(
        "Qwen3 235B A22B Instruct", "qwen/qwen3-235b-a22b-instruct-2507", "max_tokens",
        "Alibaba's large open-weight Qwen3 instruction model. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "deepseek-v3-1-replicate": _language(
        "DeepSeek V3.1", "deepseek-ai/deepseek-v3.1", "max_tokens",
        "DeepSeek's V3.1 model on Replicate for reasoning and coding. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "deepseek-v3-replicate": _language(
        "DeepSeek V3", "deepseek-ai/deepseek-v3", "max_tokens",
        "DeepSeek's V3 model on Replicate for writing and coding. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", live_verified=False,
    ),
    "qwen2-vl-7b-instruct": {"name": "Qwen2-VL 7B Instruct", "id": "lucataco/qwen2-vl-7b-instruct", "kind": "vision", "category": "Alibaba Qwen",
        "description": "Alibaba's Qwen2-VL vision-language model for image questions. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", "vision_input": "media", "live_verified": False},
    "moondream2": {"name": "Moondream2", "id": "lucataco/moondream2", "kind": "vision", "category": "Moondream",
        "description": "A compact vision-language model for describing images. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", "vision_input": "image", "live_verified": False},
    "llava-v1-6-mistral-7b": {"name": "LLaVA v1.6 Mistral 7B", "id": "yorickvp/llava-v1.6-mistral-7b", "kind": "vision", "category": "LLaVA",
        "description": "The LLaVA vision-language model for image questions. Endpoint exists on Replicate (checked 22 Dec 2026); prediction smoke test blocked by insufficient credit. Not live-verified yet.", "vision_input": "image", "live_verified": False},
})


def model_supports_mode(model: ModelSpec, mode: str) -> bool:
    return bool(model.get("vision_input")) if mode == "vision" else model.get("kind", "image") == mode


def model_developer(model: ModelSpec) -> str:
    owner = model["id"].removeprefix("@cf/").partition("/")[0]
    return DEVELOPERS.get(owner, model["category"])
