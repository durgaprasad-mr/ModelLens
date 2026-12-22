(() => {
  const models = JSON.parse(document.getElementById('model-catalog').textContent);
  const demoExamples = JSON.parse(document.getElementById('demo-examples')?.textContent || 'null');
  const selections = {
    image: new Set(['sdxl-lightning', 'flux-pro']),
    text: new Set(['gpt-4-1-mini', 'claude-haiku']),
    vision: new Set(['claude-haiku', 'gemini-flash']),
  };
  const modeDetails = {
    image: {
      label: 'Image',
      catalog: 'image',
      title: 'Describe your image',
      placeholder: 'A quiet alpine observatory beneath a sky full of aurora, editorial photography, intricate detail…',
    },
    text: {
      label: 'Text',
      catalog: 'text',
      title: 'Write a text prompt',
      placeholder: 'Explain why the sky changes color at sunset in three sentences for a curious ten-year-old…',
    },
    vision: {
      label: 'Image analysis',
      catalog: 'vision',
      title: 'Ask about an image',
      placeholder: 'Describe the main subjects, textures, and lighting in this image…',
    },
  };
  const drafts = Object.fromEntries(Object.keys(modeDetails).map(mode => [mode, { prompt: '', experiment: '' }]));
  const maxModels = 4;
  const experiments = {
    image: {
      lettering: {
        label: 'Lettering accuracy',
        prompt: 'An editorial photograph of a midnight blue storefront with a single warm neon sign reading "OPEN AFTER DARK". The exact phrase appears once, in three legible words. A thin fog rolls down the empty pavement.',
        goal: 'Check whether the image spells the sign correctly and avoids extra lettering.',
      },
      composition: {
        label: 'Spatial instructions',
        prompt: 'A studio image with exactly three objects on a pale table. Put a red ceramic cube on the left, a taller blue glass cylinder in the center, and a small brass sphere on the right. Leave space between the objects. Straight-on view.',
        goal: 'Check object count, left-to-right order, relative size, and color.',
      },
      materials: {
        label: 'Materials and light',
        prompt: 'A close-up photograph of a handmade glazed ceramic mug on a brushed aluminum tray. Soft morning light from the upper left. Show the fine cracks in the glaze, the rough linen beneath the tray, and a faint reflection in the aluminum.',
        goal: 'Compare how clearly the image distinguishes ceramic, metal, and linen under the same light.',
      },
      texture: {
        label: 'Seamless material texture',
        prompt: 'A square, seamless tile of warm ivory limestone. Show tiny pores, fine grain, and subtle mineral variations. Photograph the flat surface straight on under diffuse light, with no shadows or objects. Keep the pattern continuous across opposite edges.',
        goal: 'Check the surface detail, even lighting, and whether repeated tiles show a seam.',
      },
      storytelling: {
        label: 'Visual storytelling',
        prompt: 'A single illustration from a silent graphic novel. A bicycle courier in a yellow raincoat waits outside a locked greenhouse at dusk with a small plant wrapped in paper. One room glows warmly inside. Show anticipation through body language and lighting. No lettering.',
        goal: 'Look for a readable story, deliberate lighting, and a clear focal point.',
      },
    },
    text: {
      explanation: {
        label: 'Explain an idea',
        prompt: 'Explain why bridges have expansion joints to a ten-year-old. Use an everyday analogy, answer in four sentences, and avoid the phrase “thermal expansion”.',
        goal: 'Compare factual accuracy, the analogy, and whether each answer follows the constraints.',
      },
      structure: {
        label: 'Follow a strict format',
        prompt: 'Extract the event details from this sentence as a JSON object with exactly three keys: event, date, and city. Use an ISO date and no Markdown. “The robotics fair is in Chennai on March 14, 2027.”',
        goal: 'Check whether the result parses as JSON and captures all three values.',
      },
      reasoning: {
        label: 'Explain a trade-off',
        prompt: 'A library can extend evening hours or open on Sundays, but cannot afford both. List one benefit and one drawback for each option, then recommend one and name a fact that could change your recommendation. Use fewer than 150 words.',
        goal: 'Compare the trade-offs, the recommendation, and the evidence each model asks for.',
      },
    },
    vision: {
      details: {
        label: 'Describe visual details',
        prompt: 'Describe the main subjects, background, lighting, and materials. Separate details you can see clearly from details you are unsure about.',
        goal: 'Compare observed details and how each model handles uncertainty.',
      },
      read_text: {
        label: 'Read visible text',
        prompt: 'Transcribe the visible text in reading order. Preserve case and punctuation. Use [unclear] where letters are hard to read.',
        goal: 'Compare exact spelling, reading order, and unknown characters.',
      },
    },
  };
  const prompt = document.getElementById('prompt-input');
  const visionInput = document.getElementById('vision-input');
  const imageUrl = document.getElementById('image-url');
  const visionSampleImage = document.getElementById('vision-sample-image');
  const promptExperiment = document.getElementById('prompt-experiment');
  const experimentGoal = document.getElementById('experiment-goal');
  const modelSearch = document.getElementById('model-search');
  const modelMatchCount = document.getElementById('model-match-count');
  const modelSelection = document.getElementById('model-selection');
  const modelPicker = document.getElementById('model-picker');
  const modelSummary = document.getElementById('model-summary');
  const modelSummaryLabel = document.getElementById('model-summary-label');
  const selectedModels = document.getElementById('selected-models');
  const deepseekSetup = document.getElementById('deepseek-setup');
  const cloudflareOnly = document.getElementById('cloudflare-only');
  const cloudflareSetup = document.getElementById('cloudflare-setup');
  const cloudflareModeNote = document.getElementById('cloudflare-mode-note');
  const providerChargeNote = document.getElementById('provider-charge-note');
  const cloudflarePlanNote = document.getElementById('cloudflare-plan-note');
  const cloudflareModels = models.filter(model => model.provider === 'cloudflare');
  const blindComparison = document.getElementById('blind-comparison');
  const revealModels = document.getElementById('reveal-models');
  const form = document.getElementById('generation-form');
  const generateButton = document.getElementById('generate-button');
  const generateLabel = generateButton.innerHTML;
  const submissionError = document.getElementById('submission-error');
  const comparison = document.getElementById('comparison');
  const comparisonEmpty = document.getElementById('comparison-empty');
  const overallStatus = document.getElementById('overall-status');
  const runPrompt = document.getElementById('run-prompt');
  const replicateBilling = document.getElementById('replicate-billing');
  const resultGrid = document.getElementById('result-grid');
  const analysisPanel = document.getElementById('analysis-panel');
  const historyList = document.getElementById('history-list');
  const modelOrder = new Map();
  const revealed = new Set();
  let kind = 'image';
  let activeComparison;
  let sampleRuns = 0;
  const historyDate = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });

  function visibleModels() {
    return (cloudflareOnly?.checked ? cloudflareModels : models).filter(model => model.modes.includes(kind));
  }

  function selectCloudflareDefaults() {
    for (const [mode, selected] of Object.entries(selections)) {
      selected.clear();
      cloudflareModels.filter(model => model.available_modes.includes(mode)).slice(0, 2)
        .forEach(model => selected.add(model.key));
    }
  }

  function renderSelection() {
    const selected = selections[kind];
    const catalogCount = visibleModels().length;
    modelSelection.textContent = `${selected.size} of ${maxModels} selected`;
    const catalog = cloudflareOnly?.checked ? 'Cloudflare' : modeDetails[kind].catalog;
    modelSummaryLabel.textContent = `Browse ${catalogCount} ${catalog} models`;
    selectedModels.replaceChildren(...models.filter(model => selected.has(model.key)).map(model => {
      const item = document.createElement('li');
      const mark = document.createElement('span');
      mark.className = 'model-mark';
      mark.dataset.palette = models.indexOf(model) % 4;
      mark.setAttribute('aria-hidden', 'true');
      mark.textContent = model.name.slice(0, 2).toUpperCase();
      const name = document.createElement('strong');
      name.textContent = model.name;
      const category = document.createElement('span');
      category.textContent = model.provider === 'cloudflare' ? model.provider_name : model.category;
      const copy = document.createElement('span');
      copy.className = 'selected-model-copy';
      copy.append(name, category);
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'model-remove';
      remove.textContent = '×';
      remove.setAttribute('aria-label', `Remove ${model.name}`);
      remove.addEventListener('click', () => {
        selected.delete(model.key);
        renderSelection();
        renderModelOptions();
        modelSummary.focus({ preventScroll: true });
      });
      item.append(mark, copy, remove);
      return item;
    }));
  }

  function renderModelOptions() {
    const grid = document.getElementById('model-grid');
    const query = modelSearch.value.toLowerCase().trim();
    const selected = selections[kind];
    const matches = visibleModels().filter(model =>
      `${model.name} ${model.developer} ${model.category} ${model.provider_name} ${model.description}`.toLowerCase().includes(query));
    modelMatchCount.textContent = `${matches.length} ${matches.length === 1 ? 'model' : 'models'}`;
    grid.replaceChildren(...matches.map(model => {
      const available = model.available_modes.includes(kind);
      const row = document.createElement('label');
      row.className = 'model-option';
      const checkbox = document.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.value = model.key;
      checkbox.checked = selected.has(model.key);
      checkbox.disabled = !available;
      checkbox.setAttribute('aria-label', model.name);
      const copy = document.createElement('span');
      copy.className = 'model-option-copy';
      const description = available ? model.description : (demoExamples ? 'Available in live comparisons' : 'API key required');
      const label = model.provider === 'cloudflare' ? model.provider_name : model.developer;
      copy.innerHTML = `<strong>${escapeHtml(model.name)}</strong><span>${escapeHtml(label)} · ${escapeHtml(description)}</span>`;
      row.append(checkbox, copy);
      checkbox.addEventListener('change', () => {
        if (!checkbox.checked) selected.delete(model.key);
        else if (selected.size < maxModels) selected.add(model.key);
        else {
          checkbox.checked = false;
          showToast('Compare up to four models at a time.');
        }
        renderSelection();
      });
      return row;
    }));
    if (deepseekSetup) deepseekSetup.hidden = !matches.some(model =>
      model.provider === 'deepseek' && !model.available_modes.includes(kind));
    if (cloudflareSetup) cloudflareSetup.hidden = !matches.some(model =>
      model.provider === 'cloudflare' && !model.available_modes.includes(kind));
    if (cloudflareModeNote) cloudflareModeNote.hidden = !cloudflareOnly.checked || kind !== 'vision';
    if (!matches.length) {
      const empty = document.createElement('p');
      empty.className = 'hint';
      empty.textContent = 'No models match your search.';
      grid.append(empty);
    }
  }

  function renderMode() {
    const { title, placeholder, label } = modeDetails[kind];
    document.getElementById('prompt-title').textContent = demoExamples ? `Sample ${label.toLowerCase()} prompt` : title;
    document.getElementById('prompt-label').textContent = `${label} prompt`;
    visionInput.hidden = kind !== 'vision';
    if (imageUrl) {
      imageUrl.disabled = kind !== 'vision';
      imageUrl.required = kind === 'vision';
    }
    if (visionSampleImage && kind === 'vision') {
      visionSampleImage.src = demoExamples.vision.source_image;
    }
    prompt.placeholder = placeholder;
    prompt.value = demoExamples ? demoExamples[kind].prompt : drafts[kind].prompt;
    promptExperiment.replaceChildren(new Option('Choose an experiment', ''), ...Object.entries(experiments[kind])
      .map(([key, experiment]) => new Option(experiment.label, key)));
    promptExperiment.value = drafts[kind].experiment;
    renderExperimentGoal();
    renderPromptCount();
    modelSearch.value = '';
    modelPicker.open = false;
    renderModelOptions();
    renderSelection();
  }

  function renderExperimentGoal() {
    const experiment = experiments[kind][promptExperiment.value];
    experimentGoal.hidden = !experiment;
    experimentGoal.textContent = experiment?.goal || '';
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

  function renderAnalysis(data, ordered, blind) {
    // The API scores wording agreement for text/vision runs; show it instead
    // of leaving it in the JSON. Blind mode keeps the Model A/B labels.
    const analysis = data.analysis;
    if (!analysisPanel || !analysis || !analysis.models?.length) {
      if (analysisPanel) analysisPanel.hidden = true;
      return;
    }
    const labelFor = key => {
      const index = ordered.findIndex(model => model.key === key);
      if (blind && index >= 0) return `Model ${String.fromCharCode(65 + index)}`;
      return analysis.models.find(model => model.key === key)?.name || key;
    };
    const percent = value => `${Math.round(value * 100)}%`;
    document.getElementById('analysis-summary').textContent =
      `Average wording similarity ${percent(analysis.mean_pairwise_cosine)}. ` +
      `Closest to the others: ${labelFor(analysis.most_consensus)}. ` +
      `Most different: ${labelFor(analysis.most_divergent)}.`;
    document.getElementById('analysis-models').replaceChildren(
      ...analysis.models.map(model => {
        const item = document.createElement('li');
        const name = document.createElement('span');
        name.textContent = labelFor(model.key);
        const detail = document.createElement('span');
        detail.textContent = `${percent(model.consensus_score)} agreement · ${model.words} words`;
        item.append(name, detail);
        return item;
      }));
    analysisPanel.hidden = false;
  }

  function renderResults(data) {
    activeComparison = data;
    const blind = blindComparison.checked && !revealed.has(data.id);
    revealModels.hidden = !blind;
    comparisonEmpty.hidden = true;
    replicateBilling.hidden = !data.models.some(model => model.replicate_billing_required);
    overallStatus.hidden = false;
    runPrompt.hidden = false;
    resultGrid.hidden = false;
    comparison.classList.toggle('text-comparison', data.kind !== 'image');
    if (data.demo) {
      overallStatus.textContent = 'Sample results';
      overallStatus.className = 'status-pill';
      document.getElementById('sample-note').hidden = false;
      document.getElementById('image-sample-credit').hidden = data.kind === 'text';
    } else {
      renderStatus(overallStatus, data);
    }
    runPrompt.textContent = data.prompt;
    const ordered = orderModels(data, blind);
    renderAnalysis(data, ordered, blind);
    resultGrid.replaceChildren(...ordered.map((model, index) => {
      const modelLabel = blind ? `Model ${String.fromCharCode(65 + index)}` : model.name;
      const card = document.createElement('article');
      card.className = 'result-card';
      const heading = document.createElement('div');
      heading.className = 'result-card-heading';
      const title = document.createElement('h3');
      title.textContent = modelLabel;
      const status = document.createElement('span');
      status.className = data.demo ? 'status-pill' : `status-pill ${model.status}`;
      status.textContent = data.demo ? 'Sample' : model.status;
      heading.append(title, status);
      card.append(heading);
      if (model.status === 'succeeded' && model.text) {
        const answer = document.createElement('div');
        answer.className = 'text-answer';
        answer.textContent = model.text;
        const copy = document.createElement('button');
        copy.type = 'button';
        copy.className = 'quiet-button';
        copy.textContent = 'Copy answer';
        copy.setAttribute('aria-label', `Copy answer from ${modelLabel}`);
        copy.addEventListener('click', async () => {
          try {
            await navigator.clipboard.writeText(model.text);
            showToast('Answer copied.');
          } catch {
            const selection = window.getSelection();
            if (selection) {
              selection.selectAllChildren(answer);
              showToast('Answer selected. Use your device’s Copy command.');
            } else {
              showToast('Select the answer text to copy it.');
            }
          }
        });
        card.append(answer, copy);
      } else if (model.images.length) {
        const images = document.createElement('div');
        images.className = 'images';
        model.images.forEach((url, index) => {
          const image = document.createElement('img');
          image.src = url;
          image.alt = model.image_description || `${modelLabel} generated image ${index + 1}`;
          image.loading = 'lazy';
          const enlarge = document.createElement('button');
          enlarge.type = 'button';
          enlarge.className = 'result-image';
          enlarge.setAttribute('aria-label', `Enlarge ${image.alt}`);
          enlarge.append(image);
          enlarge.addEventListener('click', () => openImage(image));
          if (url.startsWith('/api/generations/')) {
            image.addEventListener('error', () => {
              const expired = document.createElement('p');
              expired.className = 'image-placeholder';
              expired.textContent = 'This Cloudflare image has expired. Run a new comparison to generate another.';
              enlarge.replaceWith(expired);
            });
          }
          images.append(enlarge);
        });
        card.append(images);
      } else {
        const placeholder = document.createElement('div');
        placeholder.className = `image-placeholder ${model.status}`;
        const stopped = model.status === 'failed' || model.status === 'canceled';
        const running = data.kind === 'image' ? 'Generating image…' : 'Generating answer…';
        const error = model.replicate_billing_required ? 'Replicate billing required.' : model.error;
        placeholder.textContent = error || (stopped ? 'This model returned no result.' :
          (model.status === 'queued' ? 'Waiting to start…' : running));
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

  async function readResponse(response, fallback) {
    if (response.redirected && new URL(response.url).pathname === '/account/login/') {
      window.location.assign(response.url);
      throw new Error('Sign in again to continue.');
    }
    const data = await response.json().catch(() => null);
    if (!response.ok || !data) throw new Error(data?.error || fallback);
    return data;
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
      const data = await readResponse(response, 'Could not retry this model.');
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
    const selected = selections[kind];
    const text = prompt.value.trim();
    if (text.length < 5) return showToast('Add a prompt with at least 5 characters.');
    if (selected.size < 1) return showToast('Select at least one model.');
    modelPicker.open = false;
    if (demoExamples) {
      renderSample();
      comparison.scrollIntoView({ block: 'start' });
      return;
    }
    setGenerationBusy(true);
    submissionError.hidden = true;
    generateButton.textContent = 'Starting models…';
    try {
      const response = await fetch('/api/generations/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
        body: JSON.stringify({
          kind,
          prompt: text,
          models: [...selected],
          ...(cloudflareOnly?.checked ? { provider: 'cloudflare' } : {}),
          ...(kind === 'vision' ? { image_url: imageUrl.value.trim() } : {}),
        }),
      });
      const data = await readResponse(response, `Request failed (${response.status})`);
      renderResults(data);
      comparison.scrollIntoView({ block: 'start' });
      if (data.status === 'processing' || data.status === 'queued') await pollGeneration(data.id);
      await loadHistory();
    } catch (error) {
      submissionError.textContent = error.message || 'Could not start generation.';
      submissionError.hidden = false;
    } finally {
      setGenerationBusy(false);
      generateButton.innerHTML = generateLabel;
    }
  }

  function renderSample() {
    const example = demoExamples[kind];
    renderResults({
      id: `sample-${++sampleRuns}`,
      demo: true,
      kind,
      prompt: example.prompt,
      status: 'succeeded',
      models: models.filter(model => selections[kind].has(model.key)).map(model => ({
        key: model.key, name: model.name, status: 'succeeded', images: [], ...example.outputs[model.key],
      })),
    });
  }

  async function pollGeneration(id) {
    const deadline = Date.now() + 6 * 60 * 1000;
    const url = `/api/generations/${encodeURIComponent(id)}/`;
    const failureMessage = 'Could not refresh generation status. Reopen this comparison from Recent runs.';
    let temporaryFailures = 0;
    while (Date.now() < deadline) {
      const response = await fetch(url, { cache: 'no-store' }).catch(() => null);
      if (!response || response.status >= 500) {
        if (++temporaryFailures >= 3) throw new Error(failureMessage);
      } else {
        const data = await readResponse(response, failureMessage);
        temporaryFailures = 0;
        renderResults(data);
        if (data.status === 'succeeded' || data.status === 'failed') return;
      }
      await new Promise(resolve => setTimeout(resolve, 2000));
    }
    showToast('Still waiting. Reopen this comparison from Recent runs to resume.');
  }

  let historyRequest = 0;
  let nextBefore = null;
  const olderHistory = document.getElementById('older-history');

  async function loadHistory(before = null) {
    const request = ++historyRequest;
    olderHistory.disabled = true;
    try {
      const url = before ? `/api/history/?before=${encodeURIComponent(before)}` : '/api/history/';
      const response = await fetch(url, { cache: 'no-store' });
      const data = await readResponse(response, 'History could not be loaded.');
      if (request !== historyRequest) return;
      nextBefore = data.next_before || null;
      olderHistory.hidden = !nextBefore;
      if (!before) historyList.replaceChildren();
      if (!before && !data.items.length) {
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
        copy.className = 'history-copy';
        const prompt = document.createElement('strong');
        prompt.textContent = item.prompt;
        const meta = document.createElement('small');
        const created = new Date(item.created_at);
        const mode = modeDetails[item.kind].label;
        meta.textContent = Number.isNaN(created.valueOf()) ? mode : `${mode} · ${historyDate.format(created)}`;
        copy.append(prompt, meta);
        const status = document.createElement('span');
        renderStatus(status, item);
        button.append(copy, status);
        button.addEventListener('click', async () => {
          if (generateButton.disabled) return;
          try {
            renderResults(item);
            comparison.scrollIntoView({ block: 'start' });
            if (item.status === 'succeeded' || item.status === 'failed') return;
            setGenerationBusy(true);
            await pollGeneration(item.id);
            await loadHistory();
          } catch (error) {
            showToast(error.message || 'Could not open this comparison.');
          } finally {
            setGenerationBusy(false);
          }
        });
        historyList.append(button);
      });
    } catch {
      if (request !== historyRequest) return;
      if (historyList.querySelector('.history-item')) {
        showToast('Could not load history. Try again.');
      } else {
        historyList.innerHTML = '<p class="hint">History is temporarily unavailable.</p>';
      }
    } finally {
      if (request === historyRequest) olderHistory.disabled = false;
    }
  }

  const viewer = document.getElementById('image-viewer');
  const viewerImage = viewer.querySelector('img');
  const previousImage = viewer.querySelector('[data-previous]');
  const nextImage = viewer.querySelector('[data-next]');
  let gallery = [];
  let imageIndex = 0;

  function openImage(thumbnail) {
    gallery = [...resultGrid.querySelectorAll('.result-image img')];
    imageIndex = gallery.indexOf(thumbnail);
    previousImage.hidden = nextImage.hidden = gallery.length < 2;
    showViewerImage();
    viewer.showModal();
  }

  function showViewerImage() {
    const thumbnail = gallery[imageIndex];
    viewerImage.src = thumbnail.src;
    viewerImage.alt = thumbnail.alt;
    const label = thumbnail.closest('.result-card').querySelector('h3').textContent;
    viewer.querySelector('span').textContent = `${label} · ${imageIndex + 1} of ${gallery.length}`;
  }

  function moveImage(step) {
    imageIndex = (imageIndex + step + gallery.length) % gallery.length;
    showViewerImage();
  }

  previousImage.addEventListener('click', () => moveImage(-1));
  nextImage.addEventListener('click', () => moveImage(1));
  viewer.querySelector('[data-close]').addEventListener('click', () => viewer.close());
  viewer.addEventListener('click', event => {
    if (event.target === viewer || event.target === viewerImage) viewer.close();
  });
  viewer.addEventListener('keydown', event => {
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      moveImage(event.key === 'ArrowLeft' ? -1 : 1);
    }
  });
  viewer.addEventListener('close', () => {
    gallery = [];
    viewerImage.removeAttribute('src');
  });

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
    toast.setAttribute('role', 'status');
    toast.textContent = message;
    document.body.append(toast);
    setTimeout(() => toast.remove(), 4000);
  }

  function renderPromptCount() {
    const count = document.getElementById('prompt-count');
    if (count) count.textContent = `${prompt.value.length.toLocaleString()} / 2,000`;
  }

  promptExperiment.addEventListener('change', () => {
    const experiment = experiments[kind][promptExperiment.value];
    if (experiment) prompt.value = experiment.prompt;
    renderExperimentGoal();
    renderPromptCount();
  });
  revealModels.addEventListener('click', () => {
    revealed.add(activeComparison.id);
    renderResults(activeComparison);
  });
  blindComparison.addEventListener('change', () => {
    if (activeComparison) renderResults(activeComparison);
  });
  form.querySelectorAll('input[name="kind"]').forEach(radio => {
    radio.addEventListener('change', () => {
      drafts[kind] = { prompt: prompt.value, experiment: promptExperiment.value };
      kind = radio.value;
      renderMode();
    });
  });
  modelSearch.addEventListener('input', renderModelOptions);
  cloudflareOnly?.addEventListener('change', () => {
    if (cloudflareOnly.checked) selectCloudflareDefaults();
    providerChargeNote.hidden = cloudflareOnly.checked;
    cloudflarePlanNote.hidden = !cloudflareOnly.checked;
    modelSearch.value = '';
    renderModelOptions();
    renderSelection();
  });
  modelPicker.addEventListener('keydown', event => {
    if (event.key === 'Enter' && event.target === modelSearch) event.preventDefault();
    if (event.key === 'Escape' && modelPicker.open) {
      modelPicker.open = false;
      modelSummary.focus();
    }
  });
  prompt.addEventListener('input', renderPromptCount);
  form.addEventListener('submit', submitGeneration);
  kind = form.querySelector('input[name="kind"]:checked').value;
  if (cloudflareOnly?.checked) selectCloudflareDefaults();
  renderMode();
  if (!demoExamples) {
    document.getElementById('refresh-history').addEventListener('click', () => loadHistory());
    olderHistory.addEventListener('click', () => loadHistory(nextBefore));
    loadHistory();
  } else if (selections[kind].size) {
    renderSample();
  }
})();
