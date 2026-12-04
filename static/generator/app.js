(() => {
  const models = JSON.parse(document.getElementById('model-catalog').textContent);
  const selected = new Set(['sdxl-lightning', 'flux-pro']);
  const maxModels = 4;
  const experiments = {
    lettering: {
      prompt: 'An editorial photograph of a midnight blue storefront with a single warm neon sign reading "OPEN AFTER DARK". The exact phrase appears once, in three legible words. A thin fog rolls down the empty pavement.',
      goal: 'Check whether the image spells the sign correctly and avoids extra lettering.',
    },
    composition: {
      prompt: 'A studio image with exactly three objects on a pale table. Put a red ceramic cube on the left, a taller blue glass cylinder in the center, and a small brass sphere on the right. Leave space between the objects. Straight-on view.',
      goal: 'Check object count, left-to-right order, relative size, and color.',
    },
    materials: {
      prompt: 'A close-up photograph of a handmade glazed ceramic mug on a brushed aluminum tray. Soft morning light from the upper left. Show the fine cracks in the glaze, the rough linen beneath the tray, and a faint reflection in the aluminum.',
      goal: 'Compare how clearly the image distinguishes ceramic, metal, and linen under the same light.',
    },
    storytelling: {
      prompt: 'A single illustration from a silent graphic novel. A bicycle courier in a yellow raincoat waits outside a locked greenhouse at dusk with a small plant wrapped in paper. One room glows warmly inside. Show anticipation through body language and lighting. No lettering.',
      goal: 'Look for a readable story, deliberate lighting, and a clear focal point.',
    },
  };
  const prompt = document.getElementById('prompt-input');
  const promptExperiment = document.getElementById('prompt-experiment');
  const experimentGoal = document.getElementById('experiment-goal');
  const modelSearch = document.getElementById('model-search');
  const modelSelection = document.getElementById('model-selection');
  const blindComparison = document.getElementById('blind-comparison');
  const revealModels = document.getElementById('reveal-models');
  const form = document.getElementById('generation-form');
  const generateButton = document.getElementById('generate-button');
  const comparison = document.getElementById('comparison');
  const resultGrid = document.getElementById('result-grid');
  const historyList = document.getElementById('history-list');
  const modelOrder = new Map();
  const revealed = new Set();
  let activeComparison;
  let pollTimer = null;

  function renderSelectionCount() {
    modelSelection.textContent = `${selected.size} selected · up to ${maxModels} of ${models.length} models`;
  }

  function renderModelCards() {
    const grid = document.getElementById('model-grid');
    const query = modelSearch.value.toLowerCase().trim();
    const matches = models.filter(model => `${model.name} ${model.category} ${model.description}`.toLowerCase().includes(query));
    grid.replaceChildren(...matches.map(model => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = `model-card${selected.has(model.key) ? ' selected' : ''}`;
      button.setAttribute('aria-pressed', selected.has(model.key));
      button.dataset.key = model.key;
      button.innerHTML = `<span class="model-check" aria-hidden="true">✓</span><span class="model-category">${escapeHtml(model.category)}</span><strong>${escapeHtml(model.name)}</strong><span class="model-description">${escapeHtml(model.description)}</span>`;
      button.addEventListener('click', () => {
        if (selected.has(model.key)) selected.delete(model.key);
        else if (selected.size < maxModels) selected.add(model.key);
        else return showToast('Compare up to four models at a time.');
        button.classList.toggle('selected', selected.has(model.key));
        button.setAttribute('aria-pressed', selected.has(model.key));
        renderSelectionCount();
      });
      return button;
    }));
    if (!matches.length) {
      const empty = document.createElement('p');
      empty.className = 'hint';
      empty.textContent = 'No models match your search.';
      grid.append(empty);
    }
  }

  function orderModels(data, blind) {
    let order = modelOrder.get(data.id);
    if (blind && !order) {
      order = data.models.map(model => model.key);
      for (let index = order.length - 1; index > 0; index--) {
        const swap = Math.floor(Math.random() * (index + 1));
        [order[index], order[swap]] = [order[swap], order[index]];
      }
      modelOrder.set(data.id, order);
    }
    if (!order) return data.models;
    const byKey = new Map(data.models.map(model => [model.key, model]));
    return order.map(key => byKey.get(key));
  }

  function renderStatus(element, comparison) {
    const partial = comparison.status === 'succeeded' && comparison.models.some(model => model.status !== 'succeeded');
    element.textContent = partial ? 'Partial result' : comparison.status;
    element.className = `status-pill ${partial ? 'partial' : comparison.status}`;
  }

  function renderResults(data) {
    activeComparison = data;
    const blind = blindComparison.checked && !revealed.has(data.id);
    revealModels.hidden = !blind;
    comparison.hidden = false;
    renderStatus(document.getElementById('overall-status'), data);
    document.getElementById('run-prompt').textContent = data.prompt;
    resultGrid.replaceChildren(...orderModels(data, blind).map((model, index) => {
      const modelLabel = blind ? `Model ${String.fromCharCode(65 + index)}` : model.name;
      const card = document.createElement('article');
      card.className = 'result-card';
      const heading = document.createElement('div');
      heading.className = 'result-card-heading';
      const title = document.createElement('h3');
      title.textContent = modelLabel;
      const status = document.createElement('span');
      status.className = `status-pill ${model.status}`;
      status.textContent = model.status;
      heading.append(title, status);
      card.append(heading);
      if (model.images.length) {
        const images = document.createElement('div');
        images.className = 'images';
        model.images.forEach((url, index) => {
          const image = document.createElement('img');
          image.src = url;
          image.alt = `${modelLabel} generated image ${index + 1}`;
          image.loading = 'lazy';
          image.addEventListener('click', () => openImage(url, image.alt));
          images.append(image);
        });
        card.append(images);
      } else {
        const placeholder = document.createElement('div');
        placeholder.className = `image-placeholder ${model.status}`;
        placeholder.textContent = model.status === 'failed' || model.status === 'canceled' ? (model.error || 'This model did not return an image.') : 'Generating image…';
        card.append(placeholder);
      }
      if (model.can_retry && (data.status === 'succeeded' || data.status === 'failed')) {
        const retry = document.createElement('button');
        retry.type = 'button';
        retry.className = 'quiet-button retry-model';
        retry.textContent = 'Retry this model';
        retry.setAttribute('aria-label', `Retry ${modelLabel}`);
        retry.disabled = generateButton.disabled;
        retry.addEventListener('click', () => retryModel(data.id, model.key));
        card.append(retry);
      }
      return card;
    }));
  }

  function setGenerationBusy(busy) {
    generateButton.disabled = busy;
    resultGrid.querySelectorAll('.retry-model').forEach(button => { button.disabled = busy; });
  }

  async function retryModel(id, modelKey) {
    if (generateButton.disabled) return;
    setGenerationBusy(true);
    try {
      const url = `/api/generations/${encodeURIComponent(id)}/models/${encodeURIComponent(modelKey)}/retry/`;
      const response = await fetch(url, {
        method: 'POST',
        headers: { 'X-CSRFToken': getCookie('csrftoken') },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Could not retry this model.');
      renderResults(data);
      if (data.status === 'processing') await pollGeneration(id);
      await loadHistory();
    } catch (error) {
      showToast(error.message || 'Could not retry this model.');
    } finally {
      setGenerationBusy(false);
    }
  }

  async function submitGeneration(event) {
    event.preventDefault();
    const text = prompt.value.trim();
    if (text.length < 5) return showToast('Add a prompt with at least 5 characters.');
    if (selected.size < 1) return showToast('Select at least one model.');
    setGenerationBusy(true);
    generateButton.innerHTML = 'Starting models…';
    try {
      const response = await fetch('/api/generations/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
        body: JSON.stringify({ prompt: text, models: [...selected] }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
      renderResults(data);
      comparison.scrollIntoView({ block: 'start' });
      await pollGeneration(data.id);
      await loadHistory();
    } catch (error) {
      showToast(error.message || 'Could not start generation.');
    } finally {
      setGenerationBusy(false);
      generateButton.innerHTML = 'Generate comparison <span aria-hidden="true">↗</span>';
    }
  }

  async function pollGeneration(id) {
    clearTimeout(pollTimer);
    const deadline = Date.now() + 6 * 60 * 1000;
    while (Date.now() < deadline) {
      const response = await fetch(`/api/generations/${encodeURIComponent(id)}/`, { cache: 'no-store' });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Could not refresh generation status.');
      renderResults(data);
      if (data.status === 'succeeded' || data.status === 'failed') return;
      await new Promise(resolve => { pollTimer = setTimeout(resolve, 2000); });
    }
    showToast('Generation is taking longer than expected. This page can continue checking from history.');
  }

  async function loadHistory() {
    try {
      const response = await fetch('/api/history/', { cache: 'no-store' });
      const data = await response.json();
      if (!response.ok) throw new Error('History could not be loaded.');
      historyList.replaceChildren();
      if (!data.items.length) {
        const empty = document.createElement('p');
        empty.className = 'hint';
        empty.textContent = 'Your generated comparisons will appear here.';
        historyList.append(empty);
        return;
      }
      data.items.forEach(item => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'history-item';
        const copy = document.createElement('span');
        copy.textContent = item.prompt;
        const status = document.createElement('span');
        renderStatus(status, item);
        button.append(copy, status);
        button.addEventListener('click', async () => {
          const response = await fetch(`/api/generations/${encodeURIComponent(item.id)}/`);
          const result = await response.json();
          if (response.ok) { renderResults(result); comparison.scrollIntoView({ block: 'start' }); }
        });
        historyList.append(button);
      });
    } catch {
      historyList.innerHTML = '<p class="hint">History is temporarily unavailable.</p>';
    }
  }

  function openImage(url, alt) {
    const overlay = document.createElement('div');
    overlay.className = 'lightbox';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.setAttribute('aria-label', alt);
    const image = document.createElement('img');
    image.src = url;
    image.alt = alt;
    overlay.append(image);
    overlay.addEventListener('click', () => overlay.remove());
    document.body.append(overlay);
  }

  function getCookie(name) {
    const row = document.cookie.split('; ').find(item => item.startsWith(`${name}=`));
    return row ? decodeURIComponent(row.split('=').slice(1).join('=')) : '';
  }
  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
  }
  function showToast(message) {
    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.textContent = message;
    document.body.append(toast);
    setTimeout(() => toast.remove(), 4000);
  }

  function renderPromptCount() {
    document.getElementById('prompt-count').textContent = `${prompt.value.length.toLocaleString()} / 2,000`;
  }

  promptExperiment.addEventListener('change', () => {
    const experiment = experiments[promptExperiment.value];
    experimentGoal.hidden = !experiment;
    if (!experiment) return;
    prompt.value = experiment.prompt;
    experimentGoal.textContent = experiment.goal;
    renderPromptCount();
  });
  revealModels.addEventListener('click', () => {
    revealed.add(activeComparison.id);
    renderResults(activeComparison);
  });
  blindComparison.addEventListener('change', () => {
    if (activeComparison) renderResults(activeComparison);
  });
  modelSearch.addEventListener('input', renderModelCards);
  prompt.addEventListener('input', renderPromptCount);
  form.addEventListener('submit', submitGeneration);
  document.getElementById('refresh-history').addEventListener('click', loadHistory);
  renderModelCards();
  renderSelectionCount();
  loadHistory();
})();
