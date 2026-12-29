"use strict";
/**
 * BYOK live-run proxy for the ModelLens demo.
 *
 * The visitor's Replicate token arrives in the Authorization header, is
 * forwarded to api.replicate.com for this one prediction, and is never
 * stored or logged. Replicate's API sends no CORS headers, so the browser
 * cannot call it directly; this function is the smallest possible relay.
 * Only catalog models (demo/models.json) can be run.
 */
const catalog = require("../models.json");

const API_ROOT = "https://api.replicate.com/v1";
const MAX_PROMPT_CHARS = 4000;
const POLL_INTERVAL_MS = 2000;
const POLL_BUDGET_MS = 50000;

function outputStrings(raw) {
  if (typeof raw === "string") return [raw];
  if (Array.isArray(raw)) return raw.flatMap(outputStrings);
  if (raw && typeof raw === "object") {
    for (const field of ["url", "image", "images", "output", "text", "content"]) {
      if (field in raw) return outputStrings(raw[field]);
    }
  }
  return [];
}

function normalize(payload, kind) {
  const strings = outputStrings(payload && payload.output);
  let status = (payload && payload.status) || "processing";
  if (!["starting", "processing", "succeeded", "failed", "canceled"].includes(status)) {
    status = "processing";
  }
  const urls = kind === "image"
    ? strings.filter((s) => /^https:\/\/[^\s]+$/.test(s))
    : [];
  const text = kind === "image" ? "" : strings.join("").trim();
  let error = "";
  if (status === "failed" || status === "canceled") {
    const detail = typeof payload.error === "string"
      ? payload.error.replace(/\s+/g, " ").slice(0, 240) : "";
    error = detail || `Replicate reported that this model ${status}.`;
  }
  if (status === "succeeded" && !urls.length && !text) {
    status = "failed";
    error = "The model returned no usable output.";
  }
  return { status, output_urls: urls, output_text: text, error };
}

function providerError(status, body) {
  if (status === 401) return "Invalid Replicate token. Check the token and try again.";
  if (status === 403) {
    return "Replicate rejected the token or its permissions. Check the token and try again.";
  }
  if (status === 402) {
    return "Replicate requires credits or billing to run this model. Check your Replicate account.";
  }
  if (status === 404 || status === 410) {
    return "Replicate could not find this model. Try another model.";
  }
  if (status === 429) return "Replicate is rate limiting requests. Wait a moment and retry.";
  const detail = body && typeof body.detail === "string"
    ? body.detail.replace(/\s+/g, " ").slice(0, 240) : "";
  if ((status === 400 || status === 422) && detail) {
    return `Replicate rejected this model's inputs: ${detail}`;
  }
  return `Replicate could not process this request (HTTP ${status})${detail ? `: ${detail}` : "."}`;
}

function providerFailure(status, body, token) {
  // A provider 500 alone is not evidence of an invalid visitor token.
  if (status === 500 && body) {
    const authError = /^(?:unauthorized|unauthenticated|invalid (?:(?:replicate|api|access|auth) )?token|incorrect authentication token provided)(?:[.:\s]*$|:)/i;
    const messages = [body.title, body.detail, body.error, body.message];
    if (body.status === 401 || messages.some(m => typeof m === "string" && authError.test(m.trim()))) {
      status = 401;
    }
  }
  // Avoid reflecting credentials or internal diagnostics from upstream errors.
  const safeBody = status >= 500 || (typeof body?.detail === "string" && body.detail.includes(token))
    ? null : body;
  return { httpStatus: status, body: { error: providerError(status, safeBody) } };
}

function buildInput(model, prompt, imageUrl) {
  const input = { ...(model.input_defaults || {}) };
  input[model.prompt_field || "prompt"] = prompt;
  if (model.token_limit) input[model.token_limit] = 2048;
  if (imageUrl) {
    if (!model.vision_input) return null;
    input[model.vision_input] = model.vision_list ? [imageUrl] : imageUrl;
  }
  return input;
}

async function replicateFetch(url, token, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      "User-Agent": "ModelLens/1.0",
      ...(options.headers || {}),
    },
  });
  let body = null;
  try { body = await response.json(); } catch { /* non-JSON error body */ }
  return { response, body };
}

async function runPrediction(model, prompt, imageUrl, token) {
  const input = buildInput(model, prompt, imageUrl);
  if (input === null) {
    return { httpStatus: 400, body: { error: "This model does not accept an image for analysis." } };
  }
  const started = Date.now();
  const url = model.version
    ? `${API_ROOT}/predictions`
    : `${API_ROOT}/models/${model.replicate_id}/predictions`;
  const payload = model.version ? { version: model.version, input } : { input };
  let { response, body } = await replicateFetch(url, token, {
    method: "POST",
    headers: { Prefer: "wait=25" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    return providerFailure(response.status, body, token);
  }
  let result = normalize(body, model.kind || "image");
  while ((result.status === "starting" || result.status === "processing")
      && body && body.id && Date.now() - started < POLL_BUDGET_MS) {
    await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS));
    ({ response, body } = await replicateFetch(`${API_ROOT}/predictions/${body.id}`, token));
    if (!response.ok) {
      return providerFailure(response.status, body, token);
    }
    result = normalize(body, model.kind || "image");
  }
  if (result.status === "starting" || result.status === "processing") {
    result = { ...result, status: "failed", error: "Timed out waiting for this model. Retry this run." };
  }
  return {
    httpStatus: 200,
    body: { ...result, latency_ms: Date.now() - started, model: model.key, live: true },
  };
}

async function handler(req, res) {
  if (req.method !== "POST") {
    return res.status(405).json({ error: "POST only." });
  }
  const auth = req.headers.authorization || "";
  const token = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
  if (!token) return res.status(401).json({ error: "Paste your Replicate token to run live." });
  const { key, prompt, image_url: imageUrl } = req.body || {};
  const model = catalog.models.find((m) => m.key === key);
  if (!model || !model.replicate_id) {
    return res.status(400).json({ error: "That model cannot run live in this demo. Choose a Replicate model." });
  }
  if (typeof prompt !== "string" || !prompt.trim() || prompt.length > MAX_PROMPT_CHARS) {
    return res.status(400).json({ error: "Enter a prompt (up to 4000 characters)." });
  }
  if (imageUrl && !/^https:\/\/[^\s]+$/.test(imageUrl)) {
    return res.status(400).json({ error: "Invalid image URL." });
  }
  try {
    const { httpStatus, body } = await runPrediction(model, prompt.trim(), imageUrl || "", token);
    return res.status(httpStatus).json(body);
  } catch {
    return res.status(502).json({ error: "Could not reach Replicate. Please try again." });
  }
}

module.exports = handler;
module.exports.normalize = normalize;
module.exports.providerError = providerError;
module.exports.buildInput = buildInput;
module.exports.outputStrings = outputStrings;
