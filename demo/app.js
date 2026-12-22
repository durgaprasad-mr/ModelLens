"use strict";
// Static ModelLens demo: same workspace UI as the Django app. Every model
// gets an illustrative sample card; no provider calls and no credits.
const MAX_MODELS = 4;
const MODE_TITLES = {
  image: "Sample image prompt",
  text: "Sample text prompt",
  vision: "Sample image analysis prompt",
};
const MODE_BROWSE = { image: "image", text: "text", vision: "vision" };
// Default pair per mode, matching the app preview screenshots.
const DEFAULTS = {
  image: ["sdxl-lightning", "flux-pro"],
  text: ["claude-haiku", "gpt-4-1-mini"],
  vision: ["claude-haiku", "gemini-flash"],
};
let data = null;
let mode = "image";
let selected = [];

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
// sample card by rotating the bundled illustrative samples (deterministic
// per model, varied crop for photos). These are demo samples, not live
// outputs from that model -- the page note says so.
function sampleFor(model) {
  const outputs = data.samples[mode].outputs;
  if (outputs[model.key]) return outputs[model.key];
  const pool = Object.values(outputs);
  let hash = 0;
  for (const ch of `${mode}:${model.key}`) hash = (hash * 31 + ch.codePointAt(0)) >>> 0;
  // Rotate by catalog position so neighbouring models show different samples.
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
    return `<li>
      <span class="model-mark" data-palette="${index % 4}" aria-hidden="true">${esc(initials(model.name))}</span>
      <span class="selected-model-copy"><strong>${esc(model.name)}</strong><span>${esc(sub)}</span></span>
      <button class="model-remove" type="button" data-remove="${esc(key)}" aria-label="Remove ${esc(model.name)}">×</button>
    </li>`;
  }).join("");
  $("model-selection").textContent = `${selected.length} of ${MAX_MODELS} selected`;
  $("model-summary-label").textContent =
    `Browse ${modelsForMode().length} ${MODE_BROWSE[mode]} models`;
  $("generate-button").disabled = selected.length === 0;
  document.querySelectorAll("[data-remove]").forEach((button) => {
    button.addEventListener("click", () => {
      selected = selected.filter((key) => key !== button.dataset.remove);
      renderAll();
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
        <span>${esc(m.developer)} · ${esc(m.description)}${m.live_verified === false ? " Not live-verified yet." : ""}</span>
      </span>
    </label>`).join("");
  document.querySelectorAll("[data-model]").forEach((box) => {
    box.addEventListener("change", () => {
      if (box.checked) selected.push(box.dataset.model);
      else selected = selected.filter((key) => key !== box.dataset.model);
      renderAll();
    });
  });
}

function renderResults() {
  const models = byKey();
  const blind = $("blind-comparison").checked;
  const outputs = data.samples[mode].outputs;
  const cards = selected.map((key, index) => {
    const model = models.get(key);
    const output = sampleFor(model);
    const title = blind ? `Model ${index + 1}` : model.name;
    let body;
    if (output.images) {
      body = `<div class="images">${output.images.map((src) =>
        `<button class="result-image" type="button" data-view="${esc(src)}"
           aria-label="View sample image for ${esc(title)}">
           <img src="${esc(src)}"${output.crop ? ` style="object-position:${esc(output.crop)}"` : ""}
             alt="${esc(output.image_description || "Illustrative sample photo")}">
         </button>`).join("")}</div>
        <p class="sample-caption">Illustrative sample photo</p>`;
    } else {
      body = `<div class="text-answer">${esc(output.text)}</div>
        <button class="quiet-button" type="button" data-copy="${esc(key)}">Copy answer</button>`;
    }
    return `<article class="result-card">
      <div class="result-card-heading"><h3>${esc(title)}</h3>
      <span class="status-pill">Sample</span></div>${body}</article>`;
  });
  $("result-grid").innerHTML = cards.join("");
  $("result-grid").hidden = cards.length === 0;
  $("comparison-empty").hidden = cards.length > 0;
  $("run-prompt").hidden = cards.length === 0;
  $("run-prompt").textContent = data.samples[mode].prompt;
  $("overall-status").hidden = cards.length === 0;
  $("overall-status").textContent = "Sample results";
  $("sample-note").hidden = cards.length === 0;
  $("image-sample-credit").hidden = mode === "text";
  $("reveal-models").hidden = !blind || cards.length === 0;
  document.querySelectorAll("[data-copy]").forEach((button) => {
    button.addEventListener("click", async () => {
      await navigator.clipboard.writeText(sampleFor(byKey().get(button.dataset.copy)).text);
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

function renderAll() {
  renderPrompt();
  renderSelected();
  renderGrid();
  renderResults();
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
      renderAll();
    });
  });
  $("model-search").addEventListener("input", renderGrid);
  $("generation-form").addEventListener("submit", (event) => {
    event.preventDefault();
    renderResults();
    $("comparison").scrollIntoView({ behavior: "smooth" });
  });
  $("blind-comparison").addEventListener("change", renderResults);
  $("reveal-models").addEventListener("click", () => {
    $("blind-comparison").checked = false;
    renderResults();
  });
  $("image-viewer").querySelector("[data-close]")
    .addEventListener("click", () => $("image-viewer").close());
  renderAll();
}

init().catch((error) => {
  $("comparison-empty").querySelector("p").textContent =
    `Could not load the demo catalog (${error.message}).`;
});
