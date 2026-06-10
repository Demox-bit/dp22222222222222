document.addEventListener('DOMContentLoaded', () => {
  const uiLang = (document.documentElement.lang || 'ru').toLowerCase();
  const i18n = {
    noFileChosen: uiLang === 'en' ? 'No file chosen' : 'Файл не выбран',
    contactLanguageLabel: uiLang === 'en' ? 'Contact language' : 'Язык собеседника',
    aiSettingsLanguageHint: uiLang === 'en' ? 'AI response language from your settings is used.' : 'Используется язык ответов ИИ из ваших настроек.',
    customLanguageHint: uiLang === 'en'
      ? 'Set language manually above. Note: rare/non-standard names may be recognized incorrectly.'
      : 'Укажите язык вручную в поле выше. Внимание: редкие/нестандартные названия могут распознаться некорректно.',
    languageNotSelected: uiLang === 'en' ? 'not selected/not found' : 'не выбран/не найден',
  };
  const escapeHtml = (value) => {
    return String(value ?? '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#39;');
  };

  const normalizeCards = (cards) => {
    return (cards || [])
      .filter((card) => card && typeof card === 'object')
      .map((card) => {
        const tags = Array.isArray(card.tags)
          ? card.tags.filter(Boolean).map((tag) => String(tag).trim()).filter(Boolean)
          : String(card.tags || '').split(/[\s,]+/).map((tag) => tag.trim()).filter(Boolean);
        return {
          front: String(card.front || '').trim(),
          back: String(card.back || '').trim(),
          tags,
        };
      })
      .filter((card) => card.front && card.back);
  };

  const loadAnkiSettings = () => {
    const defaults = {
      ankiUrl: 'http://localhost:8765',
      ankiDeck: 'Default',
      ankiModel: 'Basic',
    };
    try {
      return {
        ankiUrl: localStorage.getItem('ankiUrl') || defaults.ankiUrl,
        ankiDeck: localStorage.getItem('ankiDeck') || defaults.ankiDeck,
        ankiModel: localStorage.getItem('ankiModel') || defaults.ankiModel,
      };
    } catch {
      return defaults;
    }
  };

  const saveAnkiSettings = (ankiUrl, ankiDeck, ankiModel) => {
    try {
      localStorage.setItem('ankiUrl', ankiUrl || 'http://localhost:8765');
      localStorage.setItem('ankiDeck', ankiDeck || 'Default');
      localStorage.setItem('ankiModel', ankiModel || 'Basic');
      return true;
    } catch {
      return false;
    }
  };

  const parseAnkiErrorMessage = async (response) => {
    try {
      const data = await response.json();
      if (!data || !data.error) {
        return 'Не удалось подключиться к AnkiConnect. Используйте CSV.';
      }
      if (data.error === 'anki_model_not_found') {
        return 'Не удалось подключиться к AnkiConnect. Проверьте настройки модели в настройках или используйте CSV.';
      }
      return `Не удалось подключиться к AnkiConnect. Используйте CSV.\nДетали: ${data.error}\nТакже попробуйте временно отключить AdBlock/аналогичные расширения.`;
    } catch {
      return 'Не удалось подключиться к AnkiConnect. Используйте CSV. Также попробуйте временно отключить AdBlock/аналогичные расширения.';
    }
  };

  const showInfoModal = (message, title = 'Уведомление') => {
    const modalEl = document.getElementById('appInfoModal');
    const titleEl = document.getElementById('appInfoModalTitle');
    const bodyEl = document.getElementById('appInfoModalBody');
    if (!modalEl || !bodyEl || !window.bootstrap) {
      // fallback
      window.alert(message);
      return;
    }
    if (titleEl) titleEl.textContent = title;
    bodyEl.textContent = message;
    const modal = window.bootstrap.Modal.getOrCreateInstance(modalEl);
    modal.show();
  };

  const cardHtml = (card, index, options = {}) => `
    <div class="card mb-2">
      <div class="card-body">
        <div class="d-flex justify-content-between align-items-center">
          <div class="fw-bold">Карточка ${index + 1}</div>
          ${options.allowAddOne ? `<button class="btn btn-sm btn-outline-success" type="button" data-add-index="${index}" title="Добавить только эту карточку">+</button>` : ''}
        </div>
        <div><strong>Front:</strong> ${escapeHtml(card.front)}</div>
        <div><strong>Back:</strong> ${escapeHtml(card.back)}</div>
        <div class="text-muted small">${escapeHtml(card.tags.join(' '))}</div>
      </div>
    </div>
  `;

  const renderCards = (container, cards, navKey = 'cards', options = {}) => {
    const normalized = normalizeCards(cards);
    if (!normalized.length) {
      container.innerHTML = '<div class="text-warning">ИИ вернул некорректный формат карточек.</div>';
      return normalized;
    }
    if (normalized.length <= 5) {
      container.innerHTML = normalized.map((card, index) => cardHtml(card, index, options)).join('');
      return normalized;
    }

    let start = 0;
    const pageSize = 5;
    const sliderId = `${navKey}-slider`;
    container.innerHTML = `
      <div id="${sliderId}"></div>
      <div class="d-flex align-items-center justify-content-between mt-2">
        <button class="btn btn-outline-secondary btn-sm" type="button" data-role="prev">← Назад</button>
        <span class="text-muted small" data-role="position"></span>
        <button class="btn btn-outline-secondary btn-sm" type="button" data-role="next">Вперед →</button>
      </div>
    `;
    const slider = container.querySelector(`#${sliderId}`);
    const prevBtn = container.querySelector('[data-role="prev"]');
    const nextBtn = container.querySelector('[data-role="next"]');
    const position = container.querySelector('[data-role="position"]');

    const update = () => {
      const visible = normalized.slice(start, start + pageSize);
      slider.innerHTML = visible.map((card, i) => cardHtml(card, start + i, options)).join('');
      prevBtn.disabled = start === 0;
      nextBtn.disabled = start + pageSize >= normalized.length;
      position.textContent = `${start + 1}-${Math.min(start + pageSize, normalized.length)} из ${normalized.length}`;
    };

    prevBtn.addEventListener('click', () => {
      if (start > 0) {
        start -= pageSize;
        update();
      }
    });
    nextBtn.addEventListener('click', () => {
      if (start + pageSize < normalized.length) {
        start += pageSize;
        update();
      }
    });
    update();
    return normalized;
  };

  const addFieldBtn = document.getElementById('add-field');
  if (addFieldBtn) {
    addFieldBtn.addEventListener('click', () => {
      const container = document.getElementById('custom-fields');
      const row = document.createElement('div');
      row.className = 'row g-2 mb-2';
      row.innerHTML = `
        <div class="col-md-5">
          <input class="form-control" name="custom_field_name" placeholder="${uiLang === 'en' ? 'Name' : 'Название'}">
        </div>
        <div class="col-md-7">
          <input class="form-control" name="custom_field_value" placeholder="${uiLang === 'en' ? 'Value' : 'Значение'}">
        </div>
      `;
      container.appendChild(row);
    });
  }


  const updateCustomLanguageBlock = (select) => {
    const row = select.closest('.row') || document;
    const block = row.querySelector('[data-custom-language-block]');
    if (!block) return;
    const input = block.querySelector('input[name="custom_language"]');
    const useCustomLanguage = select.value === '';
    block.classList.toggle('d-none', !useCustomLanguage);
    if (input) {
      input.disabled = !useCustomLanguage;
      if (!useCustomLanguage) input.value = '';
    }
  };

  document.querySelectorAll('[data-custom-language-select]').forEach((select) => {
    select.addEventListener('change', () => updateCustomLanguageBlock(select));
    updateCustomLanguageBlock(select);
  });

  const linkedUserSelect = document.getElementById('linked-user-select');
  if (linkedUserSelect) {
    const nameInput = document.getElementById('contact-name');
    const typeInput = document.getElementById('contact-type');
    const genderSelect = document.getElementById('contact-gender');
    const languageSelect = document.getElementById('contact-language');
    const customLanguageInput = document.getElementById('contact-custom-language');
    const updateLinked = () => {
      const selected = linkedUserSelect.selectedOptions[0];
      const isLinked = linkedUserSelect.value !== '';
      if (typeInput) typeInput.value = isLinked ? 'native' : 'manual';
      if (isLinked && selected && selected.dataset.name && nameInput) {
        nameInput.value = selected.dataset.name;
      }
      if (genderSelect) {
        genderSelect.value = isLinked && selected ? (selected.dataset.gender || '') : genderSelect.value;
      }
      if (languageSelect) {
        languageSelect.value = isLinked && selected ? (selected.dataset.languageId || '') : languageSelect.value;
        updateCustomLanguageBlock(languageSelect);
      }
      if (customLanguageInput && isLinked) {
        customLanguageInput.value = '';
      }
    };
    linkedUserSelect.addEventListener('change', updateLinked);
    updateLinked();
  }

  const unlock = document.getElementById('unlock-text');
  const transcript = document.getElementById('transcript');
  if (unlock && transcript) {
    unlock.addEventListener('change', () => {
      transcript.readOnly = !unlock.checked;
    });
  }

  const aiLanguageSelects = document.querySelectorAll('select[name="ai_response_language"]');
  aiLanguageSelects.forEach((select) => {
    const container = select.closest('form');
    if (!container) return;
    const customInput = container.querySelector('#custom-ai-language, input[name="custom_ai_language"]');
    const warning = container.querySelector('#ai-language-warning');
    const currentValue = select.dataset.currentAiLanguage;
    if (currentValue && !['ru', 'en'].includes(currentValue)) {
      select.value = 'custom';
      if (customInput) customInput.value = currentValue;
    }
    const toggleCustom = () => {
      const isCustom = select.value === 'custom';
      if (customInput) customInput.classList.toggle('d-none', !isCustom);
      if (warning) warning.classList.toggle('d-none', !isCustom);
    };
    select.addEventListener('change', toggleCustom);
    toggleCustom();
  });

  const transcribeBtn = document.getElementById('transcribe');
  let recordedAudioBlob = null;
  let mediaRecorder = null;
  let mediaStream = null;
  let recordedChunks = [];

  const recordStartBtn = document.getElementById('record-audio-start');
  const recordStopBtn = document.getElementById('record-audio-stop');
  const recordingStatus = document.getElementById('recording-status');
  const recordedAudioPreview = document.getElementById('recorded-audio-preview');
  const audioFileInput = document.getElementById('audio-file');
  const audioFileTrigger = document.getElementById('audio-file-trigger');
  const audioFileName = document.getElementById('audio-file-name');

  const stopMediaTracks = () => {
    if (!mediaStream) return;
    mediaStream.getTracks().forEach((track) => track.stop());
    mediaStream = null;
  };

  if (recordStartBtn && recordStopBtn) {
    recordStartBtn.addEventListener('click', async () => {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        showInfoModal('Ваш браузер не поддерживает запись с микрофона.');
        return;
      }
      try {
        mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        recordedChunks = [];
        recordedAudioBlob = null;
        mediaRecorder = new MediaRecorder(mediaStream);
        mediaRecorder.ondataavailable = (event) => {
          if (event.data && event.data.size > 0) recordedChunks.push(event.data);
        };
        mediaRecorder.onstop = () => {
          stopMediaTracks();
          recordedAudioBlob = new Blob(recordedChunks, { type: mediaRecorder.mimeType || 'audio/webm' });
          if (recordedAudioPreview) {
            recordedAudioPreview.src = URL.createObjectURL(recordedAudioBlob);
            recordedAudioPreview.classList.remove('d-none');
          }
          if (audioFileInput) audioFileInput.value = '';
          if (audioFileName) audioFileName.value = i18n.noFileChosen;
          recordStartBtn.disabled = false;
          recordStopBtn.disabled = true;
          if (recordingStatus) recordingStatus.classList.add('d-none');
        };
        mediaRecorder.start();
        recordStartBtn.disabled = true;
        recordStopBtn.disabled = false;
        if (recordingStatus) recordingStatus.classList.remove('d-none');
      } catch (error) {
        showInfoModal('Не удалось получить доступ к микрофону.');
      }
    });

    recordStopBtn.addEventListener('click', () => {
      if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
      }
    });
  }

  if (audioFileInput) {
    if (audioFileTrigger) {
      audioFileTrigger.addEventListener('click', () => audioFileInput.click());
    }
    audioFileInput.addEventListener('change', () => {
      if (audioFileName) {
        const selected = audioFileInput.files && audioFileInput.files.length > 0 ? audioFileInput.files[0].name : i18n.noFileChosen;
        audioFileName.value = selected;
      }
      if (audioFileInput.files && audioFileInput.files.length > 0) {
        recordedAudioBlob = null;
        if (recordedAudioPreview) {
          recordedAudioPreview.src = '';
          recordedAudioPreview.classList.add('d-none');
        }
      }
    });
  }

  if (transcribeBtn) {
    transcribeBtn.addEventListener('click', async () => {
      const fileInput = document.getElementById('audio-file');
      const transcript = document.getElementById('transcript');
      const file = fileInput.files.length ? fileInput.files[0] : null;
      if (!file && !recordedAudioBlob) {
        showInfoModal('Загрузите аудио или запишите его через микрофон.');
        return;
      }

      if (file) {
        const allowedExt = ['wav', 'mp3', 'm4a', 'flac', 'ogg', 'opus', 'webm'];
        const ext = file.name.split('.').pop().toLowerCase();
        if (!allowedExt.includes(ext)) {
          showInfoModal('Поддерживаются форматы: wav, mp3, m4a, flac, ogg, opus, webm.');
          return;
        }
        if (file.type && !file.type.startsWith('audio/') && !['application/ogg', 'video/webm'].includes(file.type)) {
          showInfoModal('Можно загружать только аудио-файлы.');
          return;
        }
      }
      transcribeBtn.disabled = true;
      transcript.value = 'Расшифровываю...';
      const formData = new FormData();
      if (file) {
        formData.append('audio', file);
      } else {
        formData.append('audio', recordedAudioBlob, 'recorded.webm');
      }
      try {
        const response = await fetch('/api/transcribe', { method: 'POST', body: formData });
        if (!response.ok) {
          showInfoModal('Не удалось получить расшифровку. Проверьте настройки Whisper и обратитесь к администратору.');
          transcript.value = '';
          return;
        }
        const data = await response.json();
        transcript.value = data.transcript || '';
      } catch (_) {
        showInfoModal('Не удалось получить расшифровку. Проверьте подключение и настройки Whisper.');
        transcript.value = '';
      } finally {
        transcribeBtn.disabled = false;
      }
    });
  }

  const topicBtn = document.getElementById('topic-generate');
  const topicCancel = document.getElementById('topic-cancel');
  if (topicBtn) {
    let topicController = null;
    topicBtn.addEventListener('click', async () => {
      const contactSelect = document.getElementById('prep-contact');
      const countInput = document.getElementById('topic-count');
      const result = document.getElementById('topic-result');
      if (topicController) {
        topicController.abort();
      }
      topicController = new AbortController();
      result.textContent = 'Подбираю темы...';
      try {
        const response = await fetch('/api/ai/topics', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            contact_id: contactSelect ? contactSelect.value : null,
            count: countInput ? countInput.value : 5,
            wishes: (document.getElementById('topic-wishes') || {}).value || '',
          }),
          signal: topicController.signal,
        });
        if (!response.ok) {
          result.textContent = 'Не удалось получить темы. Проверьте настройки ИИ.';
          return;
        }
        const data = await response.json();
        result.innerHTML = `<ul>${(data.topics || []).map((topic) => `<li>${topic}</li>`).join('')}</ul>`;
      } catch (error) {
        if (error.name === 'AbortError') {
          result.textContent = 'Запрос отменен.';
          return;
        }
        result.textContent = 'Ошибка при получении тем.';
      }
    });
    if (topicCancel) {
      topicCancel.addEventListener('click', () => {
        if (topicController) {
          topicController.abort();
        }
      });
    }
  }

  const checkAiBtn = document.getElementById('check-ai');
  if (checkAiBtn) {
    checkAiBtn.addEventListener('click', async () => {
      const corrected = document.getElementById('corrected');
      const transcript = document.getElementById('transcript');
      corrected.readOnly = true;
      corrected.value = 'ИИ анализирует текст и предлагает исправления...';
      checkAiBtn.disabled = true;
      try {
        const response = await fetch('/api/ai/check_text', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text: transcript.value }),
        });
        if (!response.ok) {
          showInfoModal('ИИ недоступен. Проверьте ключ и настройки API, затем обратитесь к администратору.');
          corrected.value = '';
          return;
        }
        const data = await response.json();
        corrected.value = data.result || '';
      } catch (_) {
        showInfoModal('ИИ недоступен. Проверьте подключение и настройки API.');
        corrected.value = '';
      } finally {
        checkAiBtn.disabled = false;
      }
    });
  }

  const collectSelectedFragments = () => {
    return [...document.querySelectorAll('#learning-fragments-list [data-fragment][data-selected="true"]')]
      .map((el) => String(el.dataset.fragment || '').trim())
      .filter(Boolean);
  };

  const studyFragmentTopic = document.getElementById('study-fragment-topic');
  const studyFragmentHint = document.getElementById('study-fragment-hint');
  const studyTextAreaForFragments = document.getElementById('study-text');
  const renderFragmentPill = (fragment) => {
    const pill = document.createElement('div');
    pill.className = 'fragment-pill d-flex justify-content-between align-items-center';
    pill.dataset.fragment = fragment.text;
    pill.dataset.fragmentId = fragment.id;
    pill.dataset.selected = 'true';
    const text = document.createElement('span');
    text.textContent = fragment.text;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'btn btn-sm btn-link text-danger p-0 ms-2 fragment-delete';
    button.title = 'Удалить фрагмент';
    button.innerHTML = '<i class="fa-solid fa-xmark"></i>';
    pill.appendChild(text);
    pill.appendChild(button);
    return pill;
  };
  const saveHighlightedFragment = async (source) => {
    if (!source) return false;
    const start = Number(source.selectionStart || 0);
    const end = Number(source.selectionEnd || 0);
    const selected = String(source.value || '').slice(start, end).trim();
    if (!selected) return false;
    const marked = `[[!${selected}!]]`;
    source.setRangeText(marked, start, end, 'end');
    const payload = {
      text: selected,
      topic: studyFragmentTopic ? studyFragmentTopic.value : '',
    };
    const response = await fetch('/api/learning-fragments', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!response.ok) return false;
    const data = await response.json();
    const list = document.getElementById('learning-fragments-list');
    if (list) {
      const pill = renderFragmentPill(data.fragment);
      list.prepend(pill);
    }
    if (studyFragmentHint) {
      studyFragmentHint.textContent = 'Фрагмент помечен маркером и сохранен как важный.';
    }
    return true;
  };

  if (studyTextAreaForFragments) {
    studyTextAreaForFragments.addEventListener('keydown', async (event) => {
      if (!(event.altKey && event.key.toLowerCase() === 'm')) return;
      event.preventDefault();
      const ok = await saveHighlightedFragment(studyTextAreaForFragments);
      if (!ok) {
        showInfoModal('Выделите текст в поле “Текст сессии”, затем нажмите Alt+M.');
      }
    });
    studyTextAreaForFragments.addEventListener('mouseup', () => {
      const start = Number(studyTextAreaForFragments.selectionStart || 0);
      const end = Number(studyTextAreaForFragments.selectionEnd || 0);
      if (studyFragmentHint) {
        studyFragmentHint.textContent = end > start
          ? 'Нажмите Alt+M, чтобы пометить выделенный фрагмент как важный.'
          : '';
      }
    });
  }

  const fragmentList = document.getElementById('learning-fragments-list');
  if (fragmentList) {
    fragmentList.addEventListener('click', async (event) => {
      const deleteBtn = event.target.closest('.fragment-delete');
      if (deleteBtn) {
        event.preventDefault();
        const row = deleteBtn.closest('[data-fragment-id]');
        if (!row) return;
        const fragmentId = row.dataset.fragmentId;
        const response = await fetch(`/api/learning-fragments/${fragmentId}`, { method: 'DELETE' });
        if (!response.ok) {
          showInfoModal('Не удалось удалить фрагмент.');
          return;
        }
        row.remove();
        return;
      }
      const target = event.target.closest('[data-fragment]');
      if (!target) return;
      const current = target.dataset.selected === 'true';
      target.dataset.selected = current ? 'false' : 'true';
      target.classList.toggle('opacity-50', current);
    });
    fragmentList.querySelectorAll('[data-fragment]').forEach((item) => {
      item.dataset.selected = 'true';
    });
  }

  const aiCardsBtn = document.getElementById('ai-cards');
  if (aiCardsBtn) {
    aiCardsBtn.addEventListener('click', async () => {
      const countInput = document.getElementById('card-count');
      const result = document.getElementById('ai-result');
      const ankiBtn = document.getElementById('anki-connect');
      const csvBtn = document.getElementById('export-anki');
      result.innerHTML = '<div class="text-muted">Генерация карточек...</div>';
      aiCardsBtn.disabled = true;
      const response = await fetch('/api/ai/suggest_cards', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt: `Сгенерируй ${countInput ? countInput.value : 5} карточек для разговора`,
          selected_fragments: collectSelectedFragments(),
          learning_topic: document.getElementById('fragment-topic')?.value || '',
        }),
      });
      if (!response.ok) {
        result.innerHTML = '<div class="text-danger">ИИ недоступен или нет ключа.</div>';
        aiCardsBtn.disabled = false;
        return;
      }
      const data = await response.json();
      const cards = renderCards(result, data.cards || [], 'prep');
      if (!cards.length) {
        aiCardsBtn.disabled = false;
        return;
      }
      if (ankiBtn) ankiBtn.dataset.cards = JSON.stringify(cards);
      if (csvBtn) csvBtn.dataset.cards = JSON.stringify(cards);
      aiCardsBtn.disabled = false;
    });
  }

  const exportBtn = document.getElementById('export-anki');
  if (exportBtn) {
    exportBtn.addEventListener('click', async () => {
      const cards = exportBtn.dataset.cards ? JSON.parse(exportBtn.dataset.cards) : [];
      if (!cards.length) {
        showInfoModal('Сначала сгенерируйте карточки.');
        return;
      }
      const response = await fetch('/api/anki/export', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          cards,
        }),
      });
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'anki_cards.csv';
      a.click();
      window.URL.revokeObjectURL(url);
    });
  }

  const ankiConnectBtn = document.getElementById('anki-connect');
  if (ankiConnectBtn) {
    ankiConnectBtn.addEventListener('click', async () => {
      const cards = ankiConnectBtn.dataset.cards ? JSON.parse(ankiConnectBtn.dataset.cards) : [];
      if (!cards.length) {
        showInfoModal('Сначала сгенерируйте карточки.');
        return;
      }
      const response = await fetch('/api/anki/connect', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          cards,
          deck: loadAnkiSettings().ankiDeck,
          model: loadAnkiSettings().ankiModel,
          anki_url: loadAnkiSettings().ankiUrl,
        }),
      });
      if (!response.ok) {
        showInfoModal(await parseAnkiErrorMessage(response));
        return;
      }
      showInfoModal('Карточки отправлены в Anki!', 'Успешно');
    });
  }

  const studySession = document.getElementById('study-session');
  const studyText = document.getElementById('study-text');
  const studyTextEditToggle = document.getElementById('study-text-edit-toggle');
  const studyContact = document.getElementById('study-contact');
  const backLanguageMode = document.getElementById('study-back-language-mode');
  const customBackLanguage = document.getElementById('study-custom-back-language');
  const contactLanguageHint = document.getElementById('study-contact-language-hint');
  const debugCheckbox = document.getElementById('study-debug-local');
  const debugAlert = document.getElementById('study-debug-alert');

  const readContactLanguageMap = () => {
    const el = document.getElementById('study-contact-languages');
    if (!el) return {};
    try {
      return JSON.parse(el.textContent || '{}');
    } catch {
      return {};
    }
  };

  const contactLanguageMap = readContactLanguageMap();
  const studyTopicSelect = document.getElementById('study-topic-select');
  const studyTopicCards = document.getElementById('study-topic-cards');
  const studyTopicAdd = document.getElementById('study-topic-add');
  const studyTopicDelete = document.getElementById('study-topic-delete');
  const studyTopicName = document.getElementById('study-topic-name');
  let currentStudyCards = [];

  const renderTopicCards = (cards) => {
    if (!studyTopicCards) return;
    if (!cards.length) {
      studyTopicCards.innerHTML = '<div class="text-muted">По этой теме карточек пока нет.</div>';
      return;
    }
    studyTopicCards.innerHTML = `<ul class="mb-0">${cards.map((item) => `<li class="study-card-item"><strong>${item.term}</strong> — ${item.translation}</li>`).join('')}</ul>`;
    studyTopicCards.querySelectorAll('.study-card-item').forEach((row, index) => {
      row.style.opacity = '0';
      row.style.transform = 'translateY(6px)';
      setTimeout(() => {
        row.style.transition = 'all 220ms ease';
        row.style.opacity = '1';
        row.style.transform = 'translateY(0)';
      }, 30 * index);
    });
  };

  const loadRecentCards = async () => {
    if (!studyTopicCards) return;
    const response = await fetch('/api/study/cards/recent');
    if (!response.ok) {
      studyTopicCards.innerHTML = '<div class="text-danger">Не удалось загрузить карточки.</div>';
      return;
    }
    const data = await response.json().catch(() => ({ cards: [] }));
    renderTopicCards(data.cards || []);
  };

  const updateBackLanguageUi = () => {
    if (!backLanguageMode) return;
    const mode = backLanguageMode.value;
    if (customBackLanguage) {
      customBackLanguage.classList.toggle('d-none', mode !== 'custom');
    }
    if (contactLanguageHint) {
      const selectedContactId = studyContact ? studyContact.value : '';
      const languageName = contactLanguageMap[selectedContactId] || i18n.languageNotSelected;
      contactLanguageHint.textContent =
        mode === 'contact'
          ? `${i18n.contactLanguageLabel}: ${languageName}`
          : mode === 'ai'
            ? i18n.aiSettingsLanguageHint
            : i18n.customLanguageHint;
    }
  };

  const updateDebugAlert = () => {
    if (!debugAlert || !debugCheckbox) return;
    const enabled = debugCheckbox.checked;
    debugAlert.classList.toggle('d-none', !enabled);
    debugAlert.textContent = enabled
      ? '[DEBUG] Включен локальный режим карточек: будут показаны 2 тестовые карточки без запроса к ИИ.'
      : '';
  };

  if (backLanguageMode) {
    backLanguageMode.addEventListener('change', updateBackLanguageUi);
    updateBackLanguageUi();
  }
  if (studyContact) {
    studyContact.addEventListener('change', updateBackLanguageUi);
  }
  if (debugCheckbox) {
    debugCheckbox.addEventListener('change', updateDebugAlert);
    updateDebugAlert();
  }

  if (studySession && studyText) {
    studySession.addEventListener('change', () => {
      const selected = studySession.selectedOptions[0];
      studyText.value = selected ? selected.dataset.text || '' : '';
      if (studyFragmentTopic && selected && selected.dataset.topic) {
        studyFragmentTopic.value = selected.dataset.topic;
      }
    });
    studySession.dispatchEvent(new Event('change'));
  }

  loadRecentCards();
  if (studyTopicAdd && studyTopicName && studyTopicSelect) {
    studyTopicAdd.addEventListener('click', async () => {
      const name = (studyTopicName.value || '').trim();
      if (!name) {
        showInfoModal('Введите название темы.');
        return;
      }
      const response = await fetch('/api/study/topics', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok || !data.topic) {
        showInfoModal(data.error || 'Не удалось создать тему.');
        return;
      }
      const opt = document.createElement('option');
      opt.value = String(data.topic.id);
      opt.textContent = data.topic.name;
      studyTopicSelect.appendChild(opt);
      studyTopicSelect.value = String(data.topic.id);
      studyTopicName.value = '';
      loadRecentCards();
    });
  }
  if (studyTopicDelete && studyTopicSelect) {
    studyTopicDelete.addEventListener('click', async () => {
      if (!studyTopicSelect.value) {
        showInfoModal('Сначала выберите тему.');
        return;
      }
      const response = await fetch(`/api/study/topics/${encodeURIComponent(studyTopicSelect.value)}`, { method: 'DELETE' });
      if (!response.ok) {
        showInfoModal('Не удалось удалить тему.');
        return;
      }
      studyTopicSelect.selectedOptions[0]?.remove();
      studyTopicSelect.value = '';
      loadRecentCards();
    });
  }

  if (studyText && studyTextEditToggle) {
    studyTextEditToggle.addEventListener('click', () => {
      const makeEditable = studyText.readOnly;
      studyText.readOnly = !makeEditable;
      studyTextEditToggle.classList.toggle('btn-outline-secondary', !makeEditable);
      studyTextEditToggle.classList.toggle('btn-outline-warning', makeEditable);
      studyTextEditToggle.innerHTML = makeEditable
        ? '<i class=\"fa-solid fa-lock-open\"></i>'
        : '<i class=\"fa-solid fa-pen\"></i>';
    });
  }

  const studyGenerate = document.getElementById('study-generate');
  const studyCancel = document.getElementById('study-cancel');
  const saveOneCard = async (card) => {
    const response = await fetch('/api/study/cards/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ cards: [card], topic_id: studyTopicSelect ? studyTopicSelect.value : '' }),
    });
    return response.ok;
  };
  if (studyGenerate) {
    let studyController = null;
    studyGenerate.addEventListener('click', async () => {
      const count = document.getElementById('study-count');
      const contact = document.getElementById('study-contact');
      const text = document.getElementById('study-text');
      const wishes = document.getElementById('study-wishes');
      const result = document.getElementById('study-result');

      if (debugCheckbox && debugCheckbox.checked) {
        const debugCards = [
          {
            front: 'Как тебя зовут?',
            back: 'Меня зовут [Имя].',
            tags: ['вопрос', 'имя', 'представление'],
          },
          {
            front: 'Откуда ты?',
            back: 'Я из [Город/Страна].',
            tags: ['вопрос', 'место', 'представление'],
          },
        ];
        const rendered = renderCards(result, debugCards, 'study', { allowAddOne: true });
        currentStudyCards = rendered;
        const studyAnki = document.getElementById('study-anki');
        const studyCsv = document.getElementById('study-csv');
        const studySaveLocal = document.getElementById('study-save-local');
        if (studyAnki) studyAnki.dataset.cards = JSON.stringify(rendered);
        if (studyCsv) studyCsv.dataset.cards = JSON.stringify(rendered);
        if (studySaveLocal) studySaveLocal.dataset.cards = JSON.stringify(rendered);
        return;
      }

      result.innerHTML = '<div class="text-muted">Генерация карточек...</div>';
      if (studyController) {
        studyController.abort();
      }
      studyController = new AbortController();
      try {
        const selectedTopicName = studyTopicSelect?.selectedOptions?.[0]?.textContent || '';
        const enrichedWishes = `${wishes ? wishes.value : ''}${selectedTopicName && studyTopicSelect?.value ? `\nТема словаря: ${selectedTopicName}` : ''}`.trim();
        const response = await fetch('/api/ai/suggest_cards', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            prompt: `Сгенерируй ${count ? count.value : 10} карточек для изучения`,
            context_text: text ? text.value : '',
            contact_id: contact ? contact.value : '',
            back_language_mode: backLanguageMode ? backLanguageMode.value : 'ai',
            custom_back_language: customBackLanguage ? customBackLanguage.value : '',
            wishes: enrichedWishes,
            selected_fragments: collectSelectedFragments(),
            learning_topic: document.getElementById('study-fragment-topic')?.value || (contact?.selectedOptions?.[0]?.textContent || ''),
          }),
          signal: studyController.signal,
        });
        if (!response.ok) {
          result.innerHTML = '<div class="text-danger">ИИ недоступен.</div>';
          return;
        }
        const data = await response.json();
        const cards = renderCards(result, data.cards || [], 'study', { allowAddOne: true });
        currentStudyCards = cards;
        if (!cards.length) {
          return;
        }
        const studyAnki = document.getElementById('study-anki');
        const studyCsv = document.getElementById('study-csv');
        const studySaveLocal = document.getElementById('study-save-local');
        if (studyAnki) studyAnki.dataset.cards = JSON.stringify(cards);
        if (studyCsv) studyCsv.dataset.cards = JSON.stringify(cards);
        if (studySaveLocal) studySaveLocal.dataset.cards = JSON.stringify(cards);
      } catch (error) {
        if (error && error.name === 'AbortError') {
          result.innerHTML = '<div class="text-warning">Запрос отменен пользователем.</div>';
          return;
        }
        result.innerHTML = '<div class="text-danger">Ошибка при генерации карточек.</div>';
      }
    });

    const studyResult = document.getElementById('study-result');
    if (studyResult) {
      studyResult.addEventListener('click', async (event) => {
        const btn = event.target.closest('[data-add-index]');
        if (!btn) return;
        const index = Number(btn.dataset.addIndex || '-1');
        if (Number.isNaN(index) || index < 0 || !currentStudyCards[index]) return;
        btn.disabled = true;
        const ok = await saveOneCard(currentStudyCards[index]);
        if (ok) {
          btn.classList.remove('btn-outline-success');
          btn.classList.add('btn-success');
          btn.textContent = '✓';
          showInfoModal('Карточка добавлена в повторения.', 'Готово');
          loadRecentCards();
        } else {
          btn.disabled = false;
          showInfoModal('Не удалось добавить карточку.');
        }
      });
    }

    if (studyCancel) {
      studyCancel.addEventListener('click', () => {
        if (studyController) {
          studyController.abort();
          studyController = null;
          const result = document.getElementById('study-result');
          if (result) {
            result.innerHTML = '<div class="text-warning">Запрос отменен пользователем.</div>';
          }
        }
      });
    }
  }

  const studyCsv = document.getElementById('study-csv');
  if (studyCsv) {
    studyCsv.addEventListener('click', async () => {
      const cards = studyCsv.dataset.cards ? JSON.parse(studyCsv.dataset.cards) : [];
      if (!cards.length) {
        showInfoModal('Сначала сгенерируйте карточки.');
        return;
      }
      const response = await fetch('/api/anki/export', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ cards }),
      });
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'anki_cards.csv';
      a.click();
      window.URL.revokeObjectURL(url);
    });
  }

  const studyAnki = document.getElementById('study-anki');
  if (studyAnki) {
    studyAnki.addEventListener('click', async () => {
      const cards = studyAnki.dataset.cards ? JSON.parse(studyAnki.dataset.cards) : [];
      if (!cards.length) {
        showInfoModal('Сначала сгенерируйте карточки.');
        return;
      }
      const response = await fetch('/api/anki/connect', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          cards,
          deck: loadAnkiSettings().ankiDeck,
          model: loadAnkiSettings().ankiModel,
          anki_url: loadAnkiSettings().ankiUrl,
        }),
      });
      if (!response.ok) {
        showInfoModal(await parseAnkiErrorMessage(response));
        return;
      }
      showInfoModal('Карточки отправлены в Anki!', 'Успешно');
    });
  }

  const studySaveLocal = document.getElementById('study-save-local');
  if (studySaveLocal) {
    studySaveLocal.addEventListener('click', async () => {
      const cards = studySaveLocal.dataset.cards ? JSON.parse(studySaveLocal.dataset.cards) : [];
      if (!cards.length) {
        showInfoModal('Сначала сгенерируйте карточки.');
        return;
      }
      const response = await fetch('/api/study/cards/save', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ cards, topic_id: studyTopicSelect ? studyTopicSelect.value : '' }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        showInfoModal(data.error || 'Не удалось сохранить карточки.');
        return;
      }
      showInfoModal(`Карточки сохранены: ${data.created || 0} новых, ${data.updated || 0} обновлено.`, 'Успешно');
      loadRecentCards();
    });
  }

  const saveAnkiSettingsBtn = document.getElementById('save-anki-settings');
  if (saveAnkiSettingsBtn) {
    const ankiUrlInput = document.getElementById('anki-url');
    const ankiDeckInput = document.getElementById('anki-deck');
    const ankiModelInput = document.getElementById('anki-model');
    const saved = loadAnkiSettings();
    if (ankiUrlInput) ankiUrlInput.value = saved.ankiUrl;
    if (ankiDeckInput) ankiDeckInput.value = saved.ankiDeck;
    if (ankiModelInput) ankiModelInput.value = saved.ankiModel;

    saveAnkiSettingsBtn.addEventListener('click', () => {
      const ok = saveAnkiSettings(
        ankiUrlInput ? (ankiUrlInput.value || '').trim() || 'http://localhost:8765' : 'http://localhost:8765',
        ankiDeckInput ? (ankiDeckInput.value || '').trim() || 'Default' : 'Default',
        ankiModelInput ? (ankiModelInput.value || '').trim() || 'Basic' : 'Basic',
      );
      if (ok) {
        showInfoModal('Настройки AnkiConnect сохранены.', 'Успешно');
      } else {
        showInfoModal('Не удалось сохранить настройки AnkiConnect в браузере. Проверьте режим приватности/настройки хранения.', 'Ошибка');
      }
    });

    const brands = (navigator.userAgentData && navigator.userAgentData.brands)
      ? navigator.userAgentData.brands.map((brand) => brand.brand).join(' ')
      : '';
    const ua = `${navigator.userAgent || ''} ${brands}`;
    const isChromiumBased = /Chrome|Chromium|CriOS|Edg\//i.test(ua);
    const chromiumWarning = document.getElementById('chromium-warning');
    const openChromiumHelp = document.getElementById('open-chromium-help');
    if (chromiumWarning && isChromiumBased) {
      chromiumWarning.classList.remove('d-none');
    }
    if (openChromiumHelp) {
      openChromiumHelp.addEventListener('click', (event) => {
        event.preventDefault();
        const modalEl = document.getElementById('chromiumHelpModal');
        if (modalEl && window.bootstrap) {
          const modal = window.bootstrap.Modal.getOrCreateInstance(modalEl);
          modal.show();
        }
      });
    }
  }

  const themeToggles = document.querySelectorAll('.theme-toggle');
  if (themeToggles.length) {
    const body = document.body;
    const updateIcon = () => {
      themeToggles.forEach((toggle) => {
        const icon = toggle.querySelector('i');
        icon.className = body.dataset.theme === 'dark' ? 'fa-solid fa-sun' : 'fa-solid fa-moon';
      });
    };
    updateIcon();
    themeToggles.forEach((themeToggle) => {
      themeToggle.addEventListener('click', async () => {
        const nextTheme = body.dataset.theme === 'dark' ? 'light' : 'dark';
        body.dataset.theme = nextTheme;
        document.cookie = `theme=${nextTheme}; path=/; max-age=31536000`;
        updateIcon();
        if (document.body.dataset.authenticated === 'true') {
          await fetch('/api/theme', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ theme: nextTheme }),
          });
        }
      });
    });
  }
});
