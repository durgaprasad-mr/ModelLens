"use strict";
// ModelLens demo: side-by-side comparison board.
// - With a visitor Replicate token (BYOK): real live runs via /api/run.
//   The token stays in this page's memory, is sent only to run the
//   prediction, and is never stored or put in history/share links.
// - Without a token: illustrative sample cards, clearly labelled Sample.
const MAX_MODELS = 4;
const HISTORY_KEY = "modellens-runs-v1";
const HISTORY_LIMIT = 20;
const MODE_TITLES = {
  image: "Image prompt",
  text: "Text prompt",
  vision: "Image analysis prompt",
};
const MODE_BROWSE = { image: "image", text: "text", vision: "vision" };
const DEFAULTS = {
  image: ["sdxl-lightning", "flux-pro"],
  text: ["claude-haiku", "gpt-4-1-mini"],
  vision: ["claude-haiku", "gemini-flash"],
};
let data = null;
let mode = "image";
let selected = [];
let liveRunPending = false;
let currentRun = null; // {prompt, mode, live, at, results:{key:{...}}}

const $ = (id) => document.getElementById(id);
const byKey = () => new Map(data.models.map((m) => [m.key, m]));

function esc(text) {
  return String(text).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function modelsForMode() {
  return data.models.filter((m) => m.modes.includes(mode));
}

function initials(name) {
  const first = name.replace(/[^A-Za-z]/g, "");
  return first.slice(0, 2).toUpperCase() || "AI";
}

// Bundled outputs cover a few models; every other model still gets a
// sample card by rotating the bundled illustrative samples. These are
// demo samples, not live outputs from that model -- cards say Sample.
function sampleFor(model) {
  const outputs = data.samples[mode].outputs;
  if (outputs[model.key]) return outputs[model.key];
  const pool = Object.values(outputs);
  let hash = 0;
  for (const ch of `${mode}:${model.key}`) hash = (hash * 31 + ch.codePointAt(0)) >>> 0;
  const position = modelsForMode().findIndex((m) => m.key === model.key);
  const pick = pool[(position >= 0 ? position : hash) % pool.length];
  if (pick.images) {
    return {
      images: pick.images,
      image_description: pick.image_description,
      crop: `${15 + (hash % 70)}% ${20 + (hash % 55)}%`,
    };
  }
  return { text: pick.text };
}

function renderPrompt() {
  $("prompt-input").value = data.samples[mode].prompt;
  $("prompt-title").textContent = MODE_TITLES[mode];
  const vision = mode === "vision";
  $("vision-input").hidden = !vision;
  if (vision) $("vision-sample-image").src = data.samples.vision.source_image;
}

function renderSelected() {
  const models = byKey();
  $("selected-models").innerHTML = selected.map((key, index) => {
    const model = models.get(key);
    const sub = mode === "image" ? model.category : model.developer;
    const live = model.replicate_id ? " · live-ready" : " · sample only here";
    return `<li>
      <span class="model-mark" data-palette="${index % 4}" aria-hidden="true">${esc(initials(model.name))}</span>
      <span class="selected-model-copy"><strong>${esc(model.name)}</strong><span>${esc(sub + live)}</span></span>
      <button class="model-remove" type="button" data-remove="${esc(key)}" aria-label="Remove ${esc(model.name)}">×</button>
    </li>`;
  }).join("");
  $("model-selection").textContent = `${selected.length} of ${MAX_MODELS} selected`;
  $("model-summary-label").textContent =
    `Browse ${modelsForMode().length} ${MODE_BROWSE[mode]} models`;
  $("generate-button").disabled = liveRunPending || selected.length === 0;
  document.querySelectorAll("[data-remove]").forEach((button) => {
    button.addEventListener("click", () => {
      selected = selected.filter((key) => key !== button.dataset.remove);
      renderSelected();
      renderGrid();
    });
  });
}

function renderGrid() {
  const query = $("model-search").value.trim().toLowerCase();
  const visible = modelsForMode().filter((m) =>
    !query || [m.name, m.developer, m.provider_name, m.category, m.key]
      .join(" ").toLowerCase().includes(query));
  $("model-match-count").textContent = `${visible.length} models`;
  $("model-grid").innerHTML = visible.map((m) => `
    <label class="model-option">
      <input type="checkbox" data-model="${esc(m.key)}" ${selected.includes(m.key) ? "checked" : ""}
        ${!selected.includes(m.key) && selected.length >= MAX_MODELS ? "disabled" : ""}>
      <span class="model-option-copy">
        <strong>${esc(m.name)}</strong>
        <span>${esc(m.developer)} · ${esc(m.description)}${m.live_verified === false ? " Not live-verified yet." : ""}${m.replicate_id ? "" : " Sample only in this demo."}</span>
      </span>
    </label>`).join("");
  document.querySelectorAll("[data-model]").forEach((box) => {
    box.addEventListener("change", () => {
      if (box.checked) selected.push(box.dataset.model);
      else selected = selected.filter((key) => key !== box.dataset.model);
      renderSelected();
      renderGrid();
    });
  });
}

function resultCard(model, index, result) {
  const blind = $("blind-comparison").checked;
  const title = blind ? `Model ${index + 1}` : model.name;
  const badge = result.state === "live" ? "Live"
    : result.state === "running" ? "Running"
    : result.state === "error" ? "Failed" : "Sample";
  const pillClass = result.state === "live" ? "succeeded"
    : result.state === "running" ? "processing"
    : result.state === "error" ? "failed" : "";
  const latency = result.latency_ms
    ? `<span class="latency">${(result.latency_ms / 1000).toFixed(1)}s</span>` : "";
  let body;
  if (result.state === "running") {
    body = `<p class="run-state">Running live on your token…</p>`;
  } else if (result.state === "error") {
    body = `<p class="run-error">${esc(result.error)}</p>`;
  } else if (result.images && result.images.length) {
    body = `<div class="images">${result.images.map((src) =>
      `<button class="result-image" type="button" data-view="${esc(src)}"
         aria-label="View ${result.state} image for ${esc(title)}">
         <img src="${esc(src)}"${result.crop ? ` style="object-position:${esc(result.crop)}"` : ""}
           alt="${esc(result.image_description || `${title} output`)}">
       </button>`).join("")}</div>
      <p class="sample-caption">${result.state === "live" ? "Live output" : "Illustrative sample photo"}</p>`;
  } else {
    body = `<div class="text-answer">${esc(result.text || "")}</div>
      <button class="quiet-button" type="button" data-copy="${esc(model.key)}">Copy answer</button>`;
  }
  return `<article class="result-card">
    <div class="result-card-heading"><h3>${esc(title)}</h3>
    <span class="status-pill ${pillClass}">${badge}</span>${latency}</div>${body}</article>`;
}

function renderResults() {
  const models = byKey();
  const run = currentRun;
  const keys = run ? run.keys : [];
  const cards = keys
    .filter((key) => models.has(key))
    .map((key, index) => resultCard(models.get(key), index, run.results[key]));
  $("result-grid").innerHTML = cards.join("");
  $("result-grid").hidden = cards.length === 0;
  $("comparison-empty").hidden = cards.length > 0;
  $("run-prompt").hidden = cards.length === 0;
  $("run-prompt").textContent = run ? run.prompt : "";
  $("overall-status").hidden = cards.length === 0;
  $("overall-status").textContent = !run ? ""
    : run.live ? "Live results" : "Sample results";
  const anySample = run && Object.values(run.results).some((r) => r.state === "sample");
  $("sample-note").hidden = !anySample;
  $("image-sample-credit").hidden = !run || run.mode === "text";
  $("reveal-models").hidden = !$("blind-comparison").checked || cards.length === 0;
  $("share-run").hidden = !run || cards.length === 0;
  document.querySelectorAll("[data-copy]").forEach((button) => {
    button.addEventListener("click", async () => {
      await navigator.clipboard.writeText(currentRun.results[button.dataset.copy].text || "");
      button.textContent = "Copied";
      setTimeout(() => { button.textContent = "Copy answer"; }, 1500);
    });
  });
  document.querySelectorAll("[data-view]").forEach((button) => {
    button.addEventListener("click", () => {
      const dialog = $("image-viewer");
      dialog.querySelector("img").src = button.dataset.view;
      dialog.showModal();
    });
  });
}

// ---- history (browser only; never contains the token) ----
function loadHistory() {
  try { return JSON.parse(localStorage.getItem(HISTORY_KEY)) || []; }
  catch { return []; }
}

function saveToHistory(run) {
  const history = [run, ...loadHistory()].slice(0, HISTORY_LIMIT);
  try { localStorage.setItem(HISTORY_KEY, JSON.stringify(history)); } catch { /* full/blocked */ }
  renderHistory();
}

function renderHistory() {
  const history = loadHistory();
  $("history-empty").hidden = history.length > 0;
  $("clear-history").hidden = history.length === 0;
  $("run-history").innerHTML = history.map((run, index) => `
    <li><button type="button" class="history-item" data-history="${index}">
      <strong>${run.live ? "Live" : "Sample"} · ${esc(run.mode)}</strong>
      <span>${esc(run.prompt.slice(0, 72))}${run.prompt.length > 72 ? "…" : ""}</span>
      <span>${new Date(run.at).toLocaleString()} · ${run.keys.length} models</span>
    </button></li>`).join("");
  document.querySelectorAll("[data-history]").forEach((button) => {
    button.addEventListener("click", () => {
      const run = loadHistory()[Number(button.dataset.history)];
      if (!run) return;
      mode = run.mode;
      selected = [...run.keys];
      currentRun = run;
      document.querySelectorAll('input[name="kind"]').forEach((radio) => {
        radio.checked = radio.value === mode;
      });
      renderPrompt();
      $("prompt-input").value = run.prompt;
      renderSelected();
      renderGrid();
      renderResults();
      $("comparison").scrollIntoView({ behavior: "smooth" });
    });
  });
}

// ---- share link (prompt/models/result summary; never the token) ----
function shareUrl(run) {
  const summary = {
    prompt: run.prompt, mode: run.mode, live: run.live, at: run.at, keys: run.keys,
    results: Object.fromEntries(Object.entries(run.results).map(([key, r]) => [key, {
      state: r.state, images: r.images, text: r.text ? r.text.slice(0, 1200) : undefined,
      error: r.error, latency_ms: r.latency_ms,
    }])),
  };
  const encoded = btoa(unescape(encodeURIComponent(JSON.stringify(summary))))
    .replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
  return `${location.origin}${location.pathname}#run=${encoded}`;
}

function runFromHash() {
  const match = location.hash.match(/#run=([A-Za-z0-9_-]+)/);
  if (!match) return null;
  try {
    const json = decodeURIComponent(escape(atob(
      match[1].replaceAll("-", "+").replaceAll("_", "/"))));
    const run = JSON.parse(json);
    if (!run.prompt || !Array.isArray(run.keys) || !run.results) return null;
    return run;
  } catch { return null; }
}

// ---- running ----
async function runLiveModel(model, prompt, token) {
  const started = performance.now();
  const response = await fetch("/api/run", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({
      key: model.key,
      prompt,
      image_url: mode === "vision" ? data.samples.vision.source_image : undefined,
    }),
  });
  const body = await response.json().catch(() => ({}));
  const latency = body.latency_ms || Math.round(performance.now() - started);
  if (!response.ok || body.status === "failed" || body.status === "canceled") {
    return { state: "error", error: body.error || `Live run failed (HTTP ${response.status}).`, latency_ms: latency };
  }
  return {
    state: "live",
    images: body.output_urls && body.output_urls.length ? body.output_urls : undefined,
    text: body.output_text || undefined,
    latency_ms: latency,
  };
}

async function runComparison(event) {
  event.preventDefault();
  if (liveRunPending) return;
  const prompt = $("prompt-input").value.trim();
  if (!prompt || selected.length === 0) return;
  const token = $("token-input").value.trim();
  const models = byKey();
  const run = {
    prompt, mode, live: Boolean(token), at: Date.now(),
    keys: [...selected], results: {},
  };
  currentRun = run;
  if (!token) {
    for (const key of run.keys) {
      const sample = sampleFor(models.get(key));
      run.results[key] = { state: "sample", ...sample };
    }
    renderResults();
    saveToHistory(run);
    $("comparison").scrollIntoView({ behavior: "smooth" });
    return;
  }
  for (const key of run.keys) {
    run.results[key] = models.get(key).replicate_id
      ? { state: "running" }
      : { state: "sample", ...sampleFor(models.get(key)) };
  }
  renderResults();
  $("comparison").scrollIntoView({ behavior: "smooth" });
  $("generate-button").disabled = true;
  liveRunPending = true;
  try {
    await Promise.all(run.keys
      .filter((key) => models.get(key).replicate_id)
      .map(async (key) => {
        try {
          run.results[key] = await runLiveModel(models.get(key), prompt, token);
        } catch {
          run.results[key] = { state: "error", error: "Could not reach the live-run service. Try again." };
        }
        renderResults();
      }));
  } finally {
    liveRunPending = false;
    $("generate-button").disabled = selected.length === 0;
  }
  saveToHistory(run);
}

function renderAll() {
  renderPrompt();
  renderSelected();
  renderGrid();
  renderResults();
  renderHistory();
}

async function init() {
  const response = await fetch("models.json");
  if (!response.ok) throw new Error(`models.json ${response.status}`);
  data = await response.json();
  selected = [...DEFAULTS[mode]];
  document.querySelectorAll('input[name="kind"]').forEach((radio) => {
    radio.addEventListener("change", () => {
      mode = radio.value;
      selected = [...DEFAULTS[mode]];
      renderPrompt();
      renderSelected();
      renderGrid();
    });
  });
  $("model-search").addEventListener("input", renderGrid);
  $("generation-form").addEventListener("submit", runComparison);
  $("blind-comparison").addEventListener("change", renderResults);
  $("reveal-models").addEventListener("click", () => {
    $("blind-comparison").checked = false;
    renderResults();
  });
  $("share-run").addEventListener("click", async () => {
    if (!currentRun) return;
    await navigator.clipboard.writeText(shareUrl(currentRun));
    $("share-run").textContent = "Link copied";
    setTimeout(() => { $("share-run").textContent = "Copy share link"; }, 1500);
  });
  $("clear-history").addEventListener("click", () => {
    localStorage.removeItem(HISTORY_KEY);
    renderHistory();
  });
  $("image-viewer").querySelector("[data-close]")
    .addEventListener("click", () => $("image-viewer").close());
  renderAll();
  const shared = runFromHash();
  if (shared) {
    mode = shared.mode;
    selected = [...shared.keys];
    currentRun = shared;
    document.querySelectorAll('input[name="kind"]').forEach((radio) => {
      radio.checked = radio.value === mode;
    });
    renderPrompt();
    $("prompt-input").value = shared.prompt;
    renderSelected();
    renderGrid();
    renderResults();
  }
}

init().catch((error) => {
  $("comparison-empty").querySelector("p").textContent =
    `Could not load the demo catalog (${error.message}).`;
});
