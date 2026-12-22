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
    "amazon": "Amazon",
    "nvidia": "NVIDIA",
    "mistralai": "Mistral AI",
    "deepseek-ai": "DeepSeek",
    "bria": "Bria",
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
        "description": "Explore how Google's Gemini image model interprets layered instructions and visual concepts.",
        "category": "General",
    },
    "gpt-5-mini": {
        "vision_input": "image_input",
        "vision_list": True,
        "name": "GPT-5 mini",
        "id": "openai/gpt-5-mini",
        "kind": "text",
        "description": "Compare OpenAI's ChatGPT model family on writing and structured answers.",
        "category": "OpenAI",
        "token_limit": "max_completion_tokens",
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
    "gpt-5-nano": _language(
        "GPT-5 nano", "openai/gpt-5-nano", "max_completion_tokens",
        "A small ChatGPT-family model for quick classification and summaries.",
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
    "gpt-6-3-astra": _language(
        "GPT-6.3 Astra", "openai/gpt-6.3-astra", "max_completion_tokens",
        "OpenAI's flagship ChatGPT model (API: gpt-6.3-astra) for complex reasoning, coding, and image questions. Not live-verified yet.",
        vision_input="image_input", vision_list=True, live_verified=False,
    ),
    "claude-sonnet-5-5": _language(
        "Claude Sonnet 5.5", "anthropic/claude-sonnet-5.5", "max_tokens",
        "Anthropic's balanced Sonnet model for coding, writing, and visual reasoning. Not live-verified yet.", vision_input="image", live_verified=False,
    ),
    "claude-haiku-5-5": _language(
        "Claude Haiku 5.5", "anthropic/claude-haiku-5.5", "max_tokens",
        "Anthropic's fast Haiku model for summaries, classification, and explanations. Not live-verified yet.", vision_input="image", live_verified=False,
    ),
    "gemini-4-neon": _language(
        "Gemini 4 Neon", "google/gemini-4-neon", "max_output_tokens",
        "Google's balanced Gemini 4 model for coding, analysis, and image questions. Not live-verified yet.",
        vision_input="images", vision_list=True, input_defaults={"thinking_level": "low"}, live_verified=False,
    ),
    "gemini-4-hydrogen": _language(
        "Gemini 4 Hydrogen", "google/gemini-4-hydrogen", "max_output_tokens",
        "Google's fast Gemini 4 model for everyday tasks and image questions. Not live-verified yet.",
        vision_input="images", vision_list=True, input_defaults={"thinking_level": "low"}, live_verified=False,
    ),
    "gemini-helium": _language(
        "Gemini Helium", "google/gemini-helium", "max_output_tokens",
        "Google's newest fast Gemini model, successor to Gemini 4 Hydrogen. Not live-verified yet.",
        vision_input="images", vision_list=True, input_defaults={"thinking_level": "low"}, live_verified=False,
    ),
    "grok-4-6": _language(
        "Grok 4.6", "xai/grok-4.6", "max_tokens",
        "xAI's Grok model for coding, knowledge work, and image questions. Not live-verified yet.", vision_input="image", live_verified=False,
    ),
    "grok-4-7": _language(
        "Grok 4.7", "xai/grok-4.7", "max_tokens",
        "xAI's frontier Grok model for coding, agentic tasks, and image questions. Not live-verified yet.", vision_input="image", live_verified=False,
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
    "claude-opus-5-6": _language(
        "Claude Opus 5.6", "anthropic/claude-opus-5.6", "max_tokens",
        "Anthropic's latest Opus for coding, vision, and agent tasks. Not live-verified yet.", vision_input="image", live_verified=False,
    ),
    "claude-sonnet-5-6": _language(
        "Claude Sonnet 5.6", "anthropic/claude-sonnet-5.6", "max_tokens",
        "Anthropic's latest Sonnet for coding and everyday work. Not live-verified yet.", vision_input="image", live_verified=False,
    ),
    "gpt-6-2-sol": _language(
        "GPT-6.2 Sol", "openai/gpt-6.2-sol", "max_completion_tokens",
        "OpenAI's fast ChatGPT model for everyday coding and agents. Not live-verified yet.", vision_input="image_input", vision_list=True, live_verified=False,
    ),
    "muse-glimmer-1-5": _language(
        "Muse Glimmer 1.5", "meta/muse-glimmer-1.5", "max_tokens",
        "Meta's open-weight multimodal model for local agents and coding. Not live-verified yet.", vision_input="image", live_verified=False,
    ),
    "mistral-5-flash": _language(
        "Mistral 5 Flash", "mistralai/mistral-5-flash", "max_tokens",
        "Mistral's fast open-weight model with image input. Not live-verified yet.", vision_input="image", live_verified=False,
    ),
    "mistral-5-nano": _language(
        "Mistral 5 Nano", "mistralai/mistral-5-nano", "max_tokens",
        "Mistral's smaller open-weight model for quick tasks. Not live-verified yet.", vision_input="image", live_verified=False,
    ),
    "mistral-large-4": _language(
        "Mistral Large 4", "mistralai/mistral-large-4", "max_tokens",
        "Mistral's flagship open-weight model for reasoning and coding. Not live-verified yet.", vision_input="image", live_verified=False,
    ),
    "qwen4-max": _language(
        "Qwen4-Max", "qwen/qwen4-max", "max_tokens",
        "Alibaba's Qwen4 flagship with native vision. Not live-verified yet.", vision_input="images", vision_list=True, live_verified=False,
    ),
    "qwen4-35b-a3b": _language(
        "Qwen4 35B-A3B", "qwen/qwen4-35b-a3b", "max_tokens",
        "Alibaba's open-weight Qwen4 mixture-of-experts model. Not live-verified yet.", vision_input="images", vision_list=True, live_verified=False,
    ),
    "qwen3-8-flash-next": _language(
        "Qwen3.8 Flash Next", "qwen/qwen3.8-flash-next", "max_tokens",
        "Alibaba's fast Qwen model with image and video input. Not live-verified yet.", vision_input="images", vision_list=True, live_verified=False,
    ),
    "kimi-k3-1-pro": _language(
        "Kimi K3.1 Pro", "moonshotai/kimi-k3.1-pro", "max_tokens",
        "Moonshot's flagship Kimi for coding, agents, and research. Not live-verified yet.", vision_input="image", live_verified=False,
    ),
    "kimi-k3": _language(
        "Kimi K3", "moonshotai/kimi-k3", "max_tokens",
        "Moonshot's Kimi model for long-context coding and analysis. Not live-verified yet.", vision_input="image", live_verified=False,
    ),
    "kimi-k2-7-code": _language(
        "Kimi K2.7 Code", "moonshotai/kimi-k2.7-code", "max_tokens",
        "Moonshot's coding-focused Kimi model. Not live-verified yet.", vision_input="image", live_verified=False,
    ),
    "minimax-m4": _language(
        "MiniMax-M4", "minimax/minimax-m4", "max_tokens",
        "MiniMax's natively multimodal flagship model. Not live-verified yet.", vision_input="image", live_verified=False,
    ),
    "glm-5-4": _language(
        "GLM-5.4", "zai/glm-5.4", "max_tokens",
        "Z.ai's GLM flagship for reasoning and coding. Not live-verified yet.", live_verified=False,
    ),
    "glm-5-3": _language(
        "GLM-5.3", "zai/glm-5.3", "max_tokens",
        "Z.ai's open-weight GLM model for reasoning and coding. Not live-verified yet.", live_verified=False,
    ),
    "glm-5-3-flash": _language(
        "GLM-5.3-Flash", "zai/glm-5.3-flash", "max_tokens",
        "Z.ai's fast open-weight GLM model. Not live-verified yet.", live_verified=False,
    ),
    "amazon-ergo": _language(
        "Amazon Ergo", "amazon/ergo", "max_tokens",
        "Amazon's open-weight model for software engineering and agents. Text only. Not live-verified yet.", live_verified=False,
    ),
    "nemotron-cascade-3": _language(
        "Nemotron Cascade 3 30B-A3B", "nvidia/nemotron-cascade-3-30b-a3b", "max_tokens",
        "NVIDIA's open-weight Nemotron model for reasoning. Not live-verified yet.", live_verified=False,
    ),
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
    "seedream-5": _image(
        "Seedream 5", "bytedance/seedream-5", "Photoreal",
        "ByteDance's cinematic Seedream 5 image model. Not live-verified yet.", live_verified=False,
    ),
    "nano-banana-3": _image(
        "Nano Banana 3", "google/nano-banana-3", "General",
        "Google's latest Gemini image model. Not live-verified yet.", live_verified=False,
    ),
    "imagen-4-ultra": _image(
        "Imagen 4 Ultra", "google/imagen-4-ultra", "Photoreal",
        "Google's highest-detail Imagen model. Not live-verified yet.", live_verified=False,
    ),
    "imagen-4": _image(
        "Imagen 4", "google/imagen-4", "General",
        "Google's Imagen 4 image generation model. Not live-verified yet.", live_verified=False,
    ),
    "imagen-4-fast": _image(
        "Imagen 4 Fast", "google/imagen-4-fast", "Fast",
        "Google's fast Imagen model for quick iteration. Not live-verified yet.", live_verified=False,
    ),
    "gpt-image-1-5": _image(
        "GPT Image 1.5", "openai/gpt-image-1.5", "General",
        "OpenAI's ChatGPT image model for complex prompts and readable text. Not live-verified yet.", live_verified=False,
    ),
    "ideogram-4-6": _image(
        "Ideogram 4.6", "ideogram-ai/ideogram-4.6", "Typography",
        "Ideogram's latest model for graphic design and legible text. Not live-verified yet.", live_verified=False,
    ),
    "recraft-v4-1": _image(
        "Recraft V4.1", "recraft-ai/recraft-v4.1", "Design",
        "Recraft's design-first model with integrated text rendering. Not live-verified yet.", live_verified=False,
    ),
    "recraft-v4-svg": _image(
        "Recraft V4 SVG", "recraft-ai/recraft-v4-svg", "Design",
        "Recraft's model for native editable SVG vector output. Not live-verified yet.", live_verified=False,
    ),
    "qwen-image-3": _image(
        "Qwen Image 3", "qwen/qwen-image-3", "Typography",
        "Alibaba's Qwen image model with strong text rendering. Not live-verified yet.", live_verified=False,
    ),
    "qwen-image-3-pro": _image(
        "Qwen Image 3 Pro", "qwen/qwen-image-3-pro", "Design",
        "Alibaba's higher-quality Qwen image model. Not live-verified yet.", live_verified=False,
    ),
    "bria-image-3-2": _image(
        "Bria Image 3.2", "bria/bria-image-3.2", "General",
        "Bria's commercial-ready model trained on licensed data. Not live-verified yet.", live_verified=False,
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
        "DeepSeek V4.1 Flash", "@cf/deepseek-ai/deepseek-v4.1-flash-1017", "max_tokens",
        "DeepSeek V4.1 Flash on Cloudflare Workers AI. Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-granite-4-micro": _language(
        "Granite 4.0 H Micro", "@cf/ibm-granite/granite-4.0-h-micro", "max_tokens",
        "IBM's compact Granite model on Cloudflare Workers AI. Not live-verified yet.", provider="cloudflare", live_verified=False,
    ),
    "cloudflare-llama-3-2-3b": _language(
        "Llama 3.2 3B Instruct", "@cf/meta/llama-3.2-3b-instruct", "max_tokens",
        "Meta's compact Llama on Cloudflare Workers AI. Not live-verified yet.", provider="cloudflare", live_verified=False,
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

def model_supports_mode(model: ModelSpec, mode: str) -> bool:
    return bool(model.get("vision_input")) if mode == "vision" else model.get("kind", "image") == mode


def model_developer(model: ModelSpec) -> str:
    owner = model["id"].removeprefix("@cf/").partition("/")[0]
    return DEVELOPERS.get(owner, model["category"])
