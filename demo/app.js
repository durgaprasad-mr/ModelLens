"use strict";
// Static ModelLens demo: bundled illustrative samples only, no provider calls.
const MAX_MODELS = 4;
const MODE_LABELS = { image: "Image generation", text: "Text", vision: "Image analysis" };
let data = null;
let mode = "image";
let selected = new Set();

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

function defaultSelection() {
  // The four models that have a bundled sample for this mode.
  return new Set(Object.keys(data.samples[mode].outputs));
}

function renderPrompt() {
  $("prompt-input").value = data.samples[mode].prompt;
  $("prompt-title").textContent = `Sample ${MODE_LABELS[mode].toLowerCase()} prompt`;
  const vision = mode === "vision";
  $("vision-sample").hidden = !vision;
  if (vision) $("vision-sample-image").src = data.samples.vision.source_image;
}

function renderSelected() {
  const models = byKey();
  $("selected").innerHTML = [...selected].map((key) => `
    <li>${esc(models.get(key).name)}
      <button type="button" data-remove="${esc(key)}" aria-label="Remove ${esc(models.get(key).name)}">×</button>
    </li>`).join("");
  $("selection-count").textContent = `${selected.size} of ${MAX_MODELS} selected · ${modelsForMode().length} ${MODE_LABELS[mode].toLowerCase()} models in catalog`;
  $("run").disabled = selected.size === 0;
  document.querySelectorAll("[data-remove]").forEach((button) => {
    button.addEventListener("click", () => { selected.delete(button.dataset.remove); renderAll(false); });
  });
}

function renderGrid() {
  const query = $("search").value.trim().toLowerCase();
  const visible = modelsForMode().filter((m) =>
    !query || [m.name, m.developer, m.provider_name, m.category, m.key]
      .join(" ").toLowerCase().includes(query));
  $("match-count").textContent = `${visible.length} of ${modelsForMode().length} models shown`;
  $("model-grid").innerHTML = visible.map((m) => `
    <label class="model-card">
      <input type="checkbox" data-model="${esc(m.key)}" ${selected.has(m.key) ? "checked" : ""}
        ${!selected.has(m.key) && selected.size >= MAX_MODELS ? "disabled" : ""}>
      <h3>${esc(m.name)}</h3>
      <p>${esc(m.description)}</p>
      <div class="badges">
        <span class="badge">${esc(m.developer)}</span>
        <span class="badge">${esc(m.provider_name)}</span>
        ${m.has_sample[mode] ? '<span class="badge sample">Bundled sample</span>' : ""}
        ${m.live_verified === false ? '<span class="badge unverified">Not live-verified yet</span>' : ""}
      </div>
    </label>`).join("");
  document.querySelectorAll("[data-model]").forEach((box) => {
    box.addEventListener("change", () => {
      if (box.checked) selected.add(box.dataset.model); else selected.delete(box.dataset.model);
      renderAll(false);
    });
  });
}

function renderResults() {
  const models = byKey();
  const blind = $("blind").checked;
  const outputs = data.samples[mode].outputs;
  const cards = [...selected].map((key, index) => {
    const model = models.get(key);
    const output = outputs[key];
    const title = blind ? `Model ${index + 1}` : model.name;
    const meta = blind ? "Name hidden" : `${model.developer} · ${model.provider_name}`;
    let body;
    if (!output) {
      body = `<div class="no-sample">No bundled sample for this model in the demo.
        It is in the catalog for live runs with your own provider key — the demo does not
        invent an output for it.</div>`;
    } else if (output.images) {
      body = output.images.map((src) =>
        `<img src="${esc(src)}" alt="${esc(output.image_description || "Illustrative sample photo")}">`).join("")
        + `<div class="result-body"><h3>${esc(title)}</h3><p class="meta">${esc(meta)}</p>
           <p>${esc(output.image_description || "")}</p></div>`;
      return `<article class="result-card">${body}</article>`;
    } else {
      const words = output.text.trim().split(/\s+/).length;
      body = `<p>${esc(output.text)}</p><p class="meta">${words} words · illustrative sample answer</p>`;
    }
    return `<article class="result-card"><div class="result-body">
      <h3>${esc(title)}</h3><p class="meta">${esc(meta)}</p>${body}</div></article>`;
  });
  $("results").innerHTML = cards.join("");
  $("results").hidden = cards.length === 0;
  $("empty").hidden = cards.length > 0;
  $("sample-note").hidden = cards.length === 0;
  $("image-credit").hidden = mode === "text";
  const withSample = [...selected].filter((key) => outputs[key]).length;
  $("board-status").textContent = cards.length
    ? `${withSample} bundled sample${withSample === 1 ? "" : "s"} · ${cards.length - withSample} without`
    : "";
}

function renderAll(run) {
  renderPrompt();
  renderSelected();
  renderGrid();
  if (run) renderResults();
}

async function init() {
  const response = await fetch("models.json");
  if (!response.ok) throw new Error(`models.json ${response.status}`);
  data = await response.json();
  const c = data.counts;
  $("catalog-count").textContent =
    `${c.total} models (${c.image} image · ${c.text} text · ${c.vision} image analysis)`;
  $("intro-line").textContent =
    `Browse all ${c.total} catalog models (${c.image} image, ${c.text} text, ${c.vision} image analysis) and compare bundled sample outputs side by side.`;
  selected = defaultSelection();
  document.querySelectorAll('input[name="kind"]').forEach((radio) => {
    radio.addEventListener("change", () => {
      mode = radio.value;
      selected = defaultSelection();
      renderAll(true);
    });
  });
  $("search").addEventListener("input", renderGrid);
  $("run").addEventListener("click", () => {
    renderResults();
    $("comparison").scrollIntoView({ behavior: "smooth" });
  });
  $("blind").addEventListener("change", renderResults);
  renderAll(true);
}

init().catch((error) => {
  $("empty").textContent = `Could not load the demo catalog (${error.message}).`;
});
