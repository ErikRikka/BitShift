'use strict';

const $ = (id) => document.getElementById(id);

let state = null;
let lastSignature = '';

const UI = {
  hint_picker: {
    ru: 'В «Обзоре…» можно взять и папки, и отдельные файлы',
    en: 'The picker takes whole folders and single files',
  },
  opt_recursive: { ru: 'Подпапки', en: 'Subfolders' },
  toolbar_select_all: { ru: 'выбрать все видимые', en: 'select all visible' },
  filter_all: { ru: 'Все', en: 'All' },
  filter_active: { ru: 'В работе', en: 'Active' },
  filter_bad: { ru: 'Брак', en: 'Rejected' },
  filter_skip: { ru: 'Пропущено', en: 'Skipped' },
  opt_shutdown: { ru: 'Выключить мак после конвертации', en: 'Shut down the Mac when finished' },
  opt_eject: { ru: 'Извлечь диск(и) после конвертации', en: 'Eject the volume(s) when finished' },
  opt_vmaf: { ru: 'Проверять качество (VMAF) — медленнее', en: 'Check quality (VMAF) — slower' },
  opt_follow: { ru: 'Следить за текущим файлом', en: 'Follow active file' },
  opt_auto_update: { ru: 'Проверять обновления при запуске', en: 'Check for updates on launch' },
  opt_trash: { ru: 'Удалять исходники в Корзину после проверки', en: 'Move originals to Trash after verifying' },
  btn_browse: { ru: 'Обзор…', en: 'Browse…' },
  btn_refresh: { ru: 'Обновить', en: 'Refresh' },
  btn_start: { ru: 'Старт', en: 'Start' },
  btn_pause: { ru: 'Пауза', en: 'Pause' },
  btn_resume: { ru: 'Продолжить', en: 'Resume' },
  btn_stop: { ru: 'Стоп', en: 'Stop' },
  btn_stopping: { ru: 'Останавливаю…', en: 'Stopping…' },
  btn_encoding: { ru: 'Кодирую {percent}%', en: 'Encoding {percent}%' },
  btn_paused: { ru: 'На паузе', en: 'Paused' },
  btn_done: { ru: 'Готово', en: 'Done' },
  btn_cancel: { ru: 'Отмена', en: 'Cancel' },
  btn_close: { ru: 'Закрыть', en: 'Close' },
  btn_to_trash: { ru: 'В Корзину', en: 'Move to Trash' },
  btn_cancel_shutdown: { ru: 'Не выключать', en: 'Keep it on' },
  btn_got_it: { ru: 'Понятно', en: 'Got it' },
  btn_resume_session: { ru: 'Продолжить', en: 'Resume' },
  btn_dismiss_session: { ru: 'Сбросить', en: 'Dismiss' },
  btn_check_updates: { ru: 'Проверить обновления', en: 'Check for updates' },
  btn_update_install: { ru: 'Обновить', en: 'Update' },
  btn_update_open: { ru: 'GitHub', en: 'GitHub' },
  btn_update_later: { ru: 'Позже', en: 'Later' },
  update_checking: { ru: 'Проверяю…', en: 'Checking…' },
  update_up_to_date: { ru: 'Установлена последняя версия', en: 'Up to date' },
  update_available: { ru: 'Доступна BitShift {version}', en: 'BitShift {version} is available' },
  update_downloading: { ru: 'Скачиваю обновление: {percent}%', en: 'Downloading update: {percent}%' },
  update_installing: { ru: 'Устанавливаю и перезапускаю…', en: 'Installing and relaunching…' },
  update_failed: { ru: 'Обновление не удалось: {error}', en: 'Update failed: {error}' },
  update_readonly: {
    ru: 'Нет прав на перезапись папки с приложением (переместите в /Applications)',
    en: 'App folder is read-only (move BitShift to /Applications)',
  },
  update_translocated: {
    ru: 'Запущено из карантина (переместите в /Applications)',
    en: 'Running translocated (move BitShift to /Applications)',
  },
  resume_both: {
    ru: 'Прошлая сессия прервана: осталось сжать {encode}, проверить {verify}',
    en: 'Previous session interrupted: {encode} left to encode, {verify} to verify',
  },
  resume_encode: {
    ru: 'Прошлая сессия прервана: осталось сжать {encode} файл(ов)',
    en: 'Previous session interrupted: {encode} file(s) left to encode',
  },
  resume_verify: {
    ru: 'Прошлая сессия прервана: осталось проверить {verify} файл(ов)',
    en: 'Previous session interrupted: {verify} file(s) left to verify',
  },
  shutdown_failed: { ru: 'Выключить мак не вышло: {error}', en: 'Could not shut the Mac down: {error}' },
  shutdown_in: { ru: 'Мак выключится через {clock}', en: 'The Mac shuts down in {clock}' },
  group_mode: { ru: 'Режим', en: 'Mode' },
  group_codec: { ru: 'Кодек', en: 'Codec' },
  group_audio: { ru: 'Звук', en: 'Audio' },
  group_volume: { ru: 'Объём', en: 'Size' },
  vol_source: { ru: 'Объём исходников', en: 'Source size' },
  vol_forecast: { ru: 'После сжатия', en: 'After encoding' },
  vol_saved: { ru: 'Сэкономлено', en: 'Saved' },
  hero_done: { ru: 'готово', en: 'done' },
  hero_left: { ru: 'осталось', en: 'left' },
  hero_saved: { ru: 'сэкономлено', en: 'saved' },
  settings_title: { ru: 'Настройки', en: 'Settings' },
  settings_lang: { ru: 'Язык', en: 'Language' },
  settings_author: { ru: 'Создано: Эрик Рикка', en: 'Created by Erik Rikka' },
  pick_folder: { ru: 'Выберите папку', en: 'Choose a folder' },
  no_folder: { ru: 'Папка не выбрана', en: 'No folder selected' },
  empty_title: { ru: 'Ничего не выбрано', en: 'Nothing selected' },
  empty_text: {
    ru: 'Нажмите «Обзор…» и выберите папки или отдельные файлы.',
    en: 'Press “Browse…” and pick folders or single files.',
  },
  none_title: { ru: 'Подходящих файлов нет', en: 'No matching files' },
  none_text: {
    ru: 'Проверьте режим — у каждого свои расширения — или включите подпапки.',
    en: 'Check the mode — each takes its own extensions — or turn on subfolders.',
  },
  recursive_off: {
    ru: 'Выбраны отдельные файлы — заходить в подпапки не в чем',
    en: 'Single files are selected — there are no subfolders to walk',
  },
  trash_some: { ru: 'Удалить проверенные ({n}) в Корзину…', en: 'Move verified ({n}) to Trash…' },
  trash_none: { ru: 'Удалить проверенные в Корзину…', en: 'Move verified to Trash…' },
  ask_trash_title: { ru: 'Удалить проверенные в Корзину?', en: 'Move verified originals to Trash?' },
  ask_trash_text: {
    ru: '{n} оригиналов уйдут в Корзину. Все они прошли полную проверку: кодек, длительность, число кадров и полный декод. Безвозвратно ничего не удаляется.',
    en: '{n} originals will go to the Trash. All of them passed the full check: codec, duration, frame count and a complete decode. Nothing is deleted permanently.',
  },
  ask_start_title: { ru: 'Удалять исходники в Корзину?', en: 'Move originals to Trash?' },
  ask_start_text: {
    ru: 'Оригиналы {n} файлов уйдут в Корзину — но только те, что полностью пройдут проверку. Файлы с браком останутся на месте. Безвозвратно ничего не удаляется.',
    en: 'Originals of {n} files will go to the Trash — but only those that pass the full check. Rejected files stay where they are. Nothing is deleted permanently.',
  },
};

function ui(key, params) {
  const entry = UI[key];
  if (!entry) return key;
  const lang = (state && state.lang) || 'ru';
  let text = entry[lang] || entry.ru || '';
  if (params) {
    for (const [name, value] of Object.entries(params)) {
      text = text.replace(new RegExp(`\\{${name}\\}`, 'g'), value);
    }
  }
  return text;
}

function applyStaticText() {
  document.documentElement.lang = (state && state.lang) || 'ru';
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    el.textContent = ui(el.dataset.i18n);
  });
  document.querySelectorAll('[data-i18n-title]').forEach((el) => {
    el.title = ui(el.dataset.i18nTitle);
  });
}

const BADGE_KIND = {
  waiting: 'idle', skipped: 'idle', queued: 'idle', encoded: 'idle', stopped: 'idle',
  copying: 'busy', encoding: 'busy', verifying: 'busy', verified: 'busy', moving: 'busy',
  done: 'ok', trashed: 'ok',
  failed: 'bad',
};

const STAGE = {
  copying: 'copy',
  encoding: 'encode',
  verifying: 'verify',
  moving: 'move',
};

function badgeText(file) {
  const label = file.state_label || file.state;
  if (STAGE[file.state_key] && file.progress > 0) {
    return `${label} ${Math.round(file.progress * 100)}%`;
  }
  return label;
}

function renderChoiceList(host, items, currentKey, onPick) {
  host.textContent = '';
  host.setAttribute('role', 'radiogroup');
  const pickable = items.filter((i) => i.available !== false);

  const move = (from, dir) => {
    const idx = pickable.indexOf(from);
    if (idx === -1) return;
    const next = pickable[(idx + dir + pickable.length) % pickable.length];
    onPick(next.key);
    requestAnimationFrame(() => host.querySelector('[aria-checked="true"]')?.focus());
  };

  for (const item of items) {
    const el = document.createElement('div');
    const isOn = item.key === currentKey;
    const isOff = item.available === false;
    el.className = 'item' + (isOn ? ' item--on' : '') + (isOff ? ' item--off' : '');
    el.title = item.hint || item.note || '';
    el.innerHTML = `<span class="item__name">${escapeHtml(item.name)}</span>`
      + (item.note ? `<span class="item__note">${escapeHtml(item.note)}</span>` : '');
    if (!isOff) {
      el.setAttribute('role', 'radio');
      el.setAttribute('aria-checked', String(isOn));
      el.tabIndex = isOn ? 0 : -1;
      el.addEventListener('click', () => onPick(item.key));
      el.addEventListener('keydown', (e) => {
        if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); onPick(item.key); }
        else if (e.key === 'ArrowDown' || e.key === 'ArrowRight') { e.preventDefault(); move(item, 1); }
        else if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') { e.preventDefault(); move(item, -1); }
      });
    }
    host.appendChild(el);
  }
}

let activeFilter = 'all';

function matchesFilter(file, filter) {
  if (filter === 'active') return file.state_key !== 'skipped';
  if (filter === 'bad') return file.state_key === 'failed';
  if (filter === 'skip') return file.state_key === 'skipped';
  return true;
}

function renderToolbar(files) {
  const bar = $('toolbar');
  if (!bar) return;
  bar.hidden = !files.length;
  if (!files.length) return;

  const running = state && state.running;
  const counts = { all: files.length, active: 0, bad: 0, skip: 0 };
  for (const f of files) {
    if (f.state_key !== 'skipped') counts.active += 1;
    if (f.state_key === 'failed') counts.bad += 1;
    if (f.state_key === 'skipped') counts.skip += 1;
  }
  $('chip-all').textContent = `${ui('filter_all')} · ${counts.all}`;
  $('chip-active').textContent = `${ui('filter_active')} · ${counts.active}`;
  $('chip-active').hidden = counts.active === 0;
  $('chip-bad').textContent = `${ui('filter_bad')} · ${counts.bad}`;
  $('chip-bad').hidden = counts.bad === 0;
  $('chip-skip').textContent = `${ui('filter_skip')} · ${counts.skip}`;
  $('chip-skip').hidden = counts.skip === 0;
  for (const btn of bar.querySelectorAll('.chip')) {
    btn.classList.toggle('chip--on', btn.dataset.filter === activeFilter);
  }
  if (activeFilter !== 'all' && counts[activeFilter] === 0) {
    activeFilter = 'all';
    for (const btn of bar.querySelectorAll('.chip')) {
      btn.classList.toggle('chip--on', btn.dataset.filter === 'all');
    }
  }

  const visible = files.filter((f) => matchesFilter(f, activeFilter) && !f.skipped);
  const selectable = visible.filter((f) => f.selected || !running);
  const allOn = selectable.length > 0 && selectable.every((f) => f.selected);
  const selAll = $('sel-all');
  selAll.checked = allOn;
  selAll.disabled = running || selectable.length === 0;
}

function renderFiles(files) {
  const host = $('files');
  host.textContent = '';
  renderToolbar(files);

  if (!files.length) {
    const empty = document.createElement('div');
    empty.className = 'empty';
    const title = state && state.folder ? ui('none_title') : ui('empty_title');
    const text = state && state.folder ? ui('none_text') : ui('empty_text');
    empty.innerHTML = `<div class="empty__title">${escapeHtml(title)}</div>`
      + `<div class="empty__text">${escapeHtml(text)}</div>`;
    host.appendChild(empty);
    return;
  }

  const running = state && state.running;
  const followOn = Boolean(state && state.follow_active && running);
  host.classList.toggle('files--follow', followOn);
  const shown = files.filter((f) => matchesFilter(f, activeFilter));
  const activePriority = { encoding: 0, verifying: 1, copying: 2, moving: 3 };
  let focusRow = null;
  let focusRank = 99;

  for (const file of shown) {
    const row = document.createElement('div');
    const rank = activePriority[file.state_key];
    const isActive = followOn && rank !== undefined;
    row.className = 'row'
      + (file.selected ? '' : ' row--off')
      + (isActive ? ' row--active' : '')
      + (isActive && file.state_key === 'verifying' ? ' row--active-verify' : '');
    if (isActive && rank < focusRank) {
      focusRank = rank;
      focusRow = row;
    }

    const check = document.createElement('label');
    check.className = 'check';
    const box = document.createElement('input');
    box.type = 'checkbox';
    box.checked = file.selected;
    box.disabled = running || file.skipped;
    box.addEventListener('change', () => {
      window.pywebview.api.toggle_file(file.path, box.checked).then(applyFromApi);
    });
    check.appendChild(box);
    const boxUi = document.createElement('span');
    boxUi.className = 'check__box';
    check.appendChild(boxUi);
    row.appendChild(check);

    const info = document.createElement('div');
    info.style.minWidth = '0';
    const detailHtml = file.state_key === 'failed'
      ? `<div class="row__err"><span>${escapeHtml(file.detail)}</span></div>`
      : `<div class="row__detail">${escapeHtml(file.detail)}</div>`;
    info.innerHTML = `<div class="row__name">${escapeHtml(file.label)}</div>` + detailHtml;
    row.appendChild(info);

    const size = document.createElement('div');
    size.className = 'row__size';
    size.textContent = file.size_text;
    row.appendChild(size);

    const badge = document.createElement('div');
    const kind = BADGE_KIND[file.state_key] || 'idle';
    const stage = STAGE[file.state_key];
    badge.className = `badge badge--${kind}` + (stage ? ` badge--${stage}` : '');
    badge.title = file.message || '';
    const fill = document.createElement('div');
    fill.className = 'badge__fill';
    if (stage) fill.style.width = `${Math.round(file.progress * 100)}%`;
    badge.appendChild(fill);
    const text = document.createElement('span');
    text.className = 'badge__text';
    text.textContent = badgeText(file);
    badge.appendChild(text);
    row.appendChild(badge);

    host.appendChild(row);
  }

  if (followOn && focusRow) {
    const hostRect = host.getBoundingClientRect();
    const rowRect = focusRow.getBoundingClientRect();
    if (rowRect.top < hostRect.top + 12 || rowRect.bottom > hostRect.bottom - 12) {
      const delta = rowRect.top - hostRect.top - Math.round(host.clientHeight * 0.28);
      host.scrollTop = Math.max(0, host.scrollTop + delta);
    }
  }
}

function renderLanguages() {
  const host = $('lang-list');
  if (!host || !state || !state.languages) return;
  host.textContent = '';
  for (const item of state.languages) {
    const el = document.createElement('div');
    el.className = 'seg__item' + (item.key === state.lang ? ' seg__item--on' : '');
    el.textContent = item.name;
    el.addEventListener('click', () => {
      window.pywebview.api.set_lang(item.key).then(applyFromApi);
    });
    host.appendChild(el);
  }
}

function render() {
  if (!state) return;

  $('hardware').textContent = state.hardware;

  renderChoiceList($('modes'), state.modes, state.mode, (key) => {
    window.pywebview.api.set_mode(key).then(applyFromApi);
  });
  const activeMode = (state.modes || []).find((m) => m.key === state.mode);
  const modeDesc = $('mode-desc');
  if (modeDesc) {
    modeDesc.textContent = (activeMode && activeMode.desc) || '';
    modeDesc.hidden = !modeDesc.textContent;
  }
  renderChoiceList($('codecs'), state.codecs, state.codec, (key) => {
    window.pywebview.api.set_codec(key).then(applyFromApi);
  });
  renderChoiceList($('audio-modes'), state.audio_modes || [], state.audio, (key) => {
    window.pywebview.api.set_audio(key).then(applyFromApi);
  });

  applyStaticText();
  $('folder-name').textContent = state.folder_name || ui('pick_folder');
  $('folder-meta').textContent = state.folder_meta;
  $('folder-path').textContent = state.folder_short || ui('no_folder');
  $('folder-path').title = state.folder || '';

  $('volume-source').textContent = state.source_text;
  $('volume-forecast-row').hidden = !state.forecast_text;
  $('volume-forecast').textContent = state.forecast_text || '';
  const savedRow = $('volume-saved-row');
  savedRow.hidden = !state.saved_text;
  $('volume-saved').textContent = state.saved_text;

  renderFiles(state.files);

  renderHero();
  $('progress-fill').style.width = `${Math.round(state.percent * 100)}%`;
  $('progress-ghost').style.width = `${Math.round((state.encoded_share || 0) * 100)}%`;
  $('summary').textContent = state.summary;

  $('opt-recursive').checked = state.recursive;
  $('opt-shutdown').checked = state.shutdown_after;
  $('opt-eject').checked = state.eject_after;
  $('opt-vmaf').checked = state.measure_quality;
  $('opt-follow').checked = Boolean(state.follow_active);
  $('opt-auto-update').checked = Boolean(state.auto_check_updates);
  $('opt-trash').checked = state.trash;

  $('history-row').hidden = !state.history_text;
  $('history-value').textContent = state.history_text || '';

  $('opt-recursive').disabled = state.running || state.files_only;
  $('opt-recursive').closest('.check').title = state.files_only ? ui('recursive_off') : '';
  $('opt-shutdown').disabled = false;
  $('opt-eject').disabled = state.running;
  $('opt-vmaf').disabled = state.running;
  $('opt-follow').disabled = false;
  $('opt-auto-update').disabled = false;
  $('opt-trash').disabled = state.running || !state.trash_available;

  renderUpdate();
  renderResume();
  renderShutdown();

  $('btn-browse').disabled = state.running;
  $('btn-refresh').disabled = state.running || !state.folder;
  renderStartButton();

  $('btn-pause').disabled = !state.running || state.stopping;
  $('btn-pause').textContent = state.paused ? ui('btn_resume') : ui('btn_pause');
  $('btn-stop').disabled = !state.running || state.stopping;
  $('btn-stop').textContent = state.stopping ? ui('btn_stopping') : ui('btn_stop');

  const trashBtn = $('btn-trash');
  trashBtn.disabled = state.running || state.trashable === 0 || !state.trash_available;
  trashBtn.textContent = state.trashable
    ? ui('trash_some', { n: state.trashable })
    : ui('trash_none');
  $('app-version').textContent = state.version || '';
  renderLanguages();
}

const DONE_FLASH_MS = 6000;
let lastFinishId = 0;
let doneUntil = 0;

function renderHero() {
  $('hero').hidden = !(state.running || state.saved_short);
  $('hero-percent').textContent = `${Math.round(state.percent * 100)}%`;
  $('hero-left-cell').hidden = !state.left_text;
  $('hero-left').textContent = state.left_text || '';
  $('hero-saved-cell').hidden = !state.saved_short;
  $('hero-saved').textContent = state.saved_short ? `−${state.saved_short}` : '';
}

function renderStartButton() {
  const btn = $('btn-start');

  if (state.finish_id && state.finish_id !== lastFinishId) {
    lastFinishId = state.finish_id;
    doneUntil = Date.now() + DONE_FLASH_MS;
    setTimeout(renderStartButton, DONE_FLASH_MS);
  }
  const showDone = !state.running && Date.now() < doneUntil;

  btn.disabled = state.running || !state.can_start;
  const working = state.running && !state.paused && !state.stopping;
  btn.classList.toggle('btn--working', working);
  btn.classList.toggle('btn--done', showDone);

  let label = ui('btn_start');
  if (working) label = ui('btn_encoding', { percent: Math.round(state.percent * 100) });
  else if (state.running && state.paused) label = ui('btn_paused');
  else if (showDone) label = ui('btn_done');

  if (!working) {
    btn.textContent = label;
    return;
  }
  let spin = btn.querySelector('.btn__spin');
  if (!spin) {
    btn.textContent = '';
    const well = document.createElement('span');
    well.className = 'btn__well';
    spin = document.createElement('span');
    spin.className = 'btn__spin';
    well.append(spin);
    const text = document.createElement('span');
    text.className = 'btn__label';
    btn.append(well, text);
  }
  btn.querySelector('.btn__label').textContent = label;
}

function clockText(seconds) {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}:${String(s).padStart(2, '0')}`;
}

function updateErrorText(err) {
  if (err === 'readonly') return ui('update_readonly');
  if (err === 'translocated') return ui('update_translocated');
  return ui('update_failed', { error: err || '' });
}

function renderUpdate() {
  const u = state.update || {};
  const status = u.status || 'idle';
  const busy = status === 'checking' || status === 'downloading' || status === 'installing';

  $('btn-check-updates').disabled = busy;
  let statusLine = '';
  if (status === 'checking') statusLine = ui('update_checking');
  else if (status === 'up_to_date') statusLine = ui('update_up_to_date');
  else if (status === 'available') statusLine = ui('update_available', { version: u.version });
  else if (status === 'downloading') statusLine = ui('update_downloading', { percent: Math.round((u.progress || 0) * 100) });
  else if (status === 'installing') statusLine = ui('update_installing');
  else if (status === 'error') statusLine = updateErrorText(u.error);
  $('update-settings-status').textContent = statusLine;

  const box = $('update');
  const show = (
    (status === 'available' && !u.dismissed)
    || status === 'downloading'
    || status === 'installing'
    || (status === 'error' && !u.dismissed)
  );
  if (!show) {
    box.hidden = true;
    return;
  }
  box.hidden = false;
  box.classList.toggle('update--error', status === 'error');

  const installBtn = $('btn-update-install');
  const openBtn = $('btn-update-open');
  const laterBtn = $('btn-update-later');

  if (status === 'available') {
    $('update-text').textContent = ui('update_available', { version: u.version });
    const sourceRun = !u.can_install && u.cannot_reason === 'source';
    installBtn.hidden = sourceRun;
    installBtn.disabled = Boolean(state.running);
    openBtn.hidden = !sourceRun;
    laterBtn.hidden = false;
  } else if (status === 'downloading') {
    $('update-text').textContent = ui('update_downloading', { percent: Math.round((u.progress || 0) * 100) });
    installBtn.hidden = false;
    installBtn.disabled = true;
    openBtn.hidden = true;
    laterBtn.hidden = true;
  } else if (status === 'installing') {
    $('update-text').textContent = ui('update_installing');
    installBtn.hidden = false;
    installBtn.disabled = true;
    openBtn.hidden = true;
    laterBtn.hidden = true;
  } else {
    $('update-text').textContent = updateErrorText(u.error);
    installBtn.hidden = true;
    openBtn.hidden = !u.url;
    laterBtn.hidden = false;
  }
}

function renderResume() {
  const box = $('resume');
  const r = state.resume;
  if (!r || state.running) {
    box.hidden = true;
    return;
  }
  box.hidden = false;
  if (r.to_encode > 0 && r.to_verify > 0) {
    $('resume-text').textContent = ui('resume_both', { encode: r.to_encode, verify: r.to_verify });
  } else if (r.to_verify > 0) {
    $('resume-text').textContent = ui('resume_verify', { verify: r.to_verify });
  } else {
    $('resume-text').textContent = ui('resume_encode', { encode: r.to_encode });
  }
}

function renderShutdown() {
  const box = $('shutdown');
  const left = state.shutdown_in;

  if (left === null || left === undefined) {

    if (state.shutdown_error) {
      box.hidden = false;
      box.classList.add('shutdown--failed');
      $('shutdown-text').textContent = ui('shutdown_failed', { error: state.shutdown_error });
      $('btn-cancel-shutdown').textContent = ui('btn_got_it');
      return;
    }
    box.hidden = true;
    return;
  }

  box.hidden = false;
  box.classList.remove('shutdown--failed');
  $('shutdown-text').textContent = ui('shutdown_in', { clock: clockText(left) });
  $('btn-cancel-shutdown').textContent = ui('btn_cancel_shutdown');
}

function applyFromApi(payload) {
  if (!payload) return;
  state = payload;
  render();
}

window.applyState = function (payload) {
  const signature = JSON.stringify(payload);
  if (signature === lastSignature) return;
  lastSignature = signature;
  state = payload;
  render();
};

let confirmAction = null;

function askConfirm(title, text, action) {
  $('modal-title').textContent = title;
  $('modal-text').textContent = text;
  confirmAction = action;
  $('modal').hidden = false;
}

$('modal-cancel').addEventListener('click', () => {
  $('modal').hidden = true;
  confirmAction = null;
});

$('modal-ok').addEventListener('click', () => {
  $('modal').hidden = true;
  const action = confirmAction;
  confirmAction = null;
  if (action) action();
});

$('btn-browse').addEventListener('click', () => {
  window.pywebview.api.choose_folder().then(applyFromApi);
});

$('toolbar').addEventListener('click', (e) => {
  const chip = e.target.closest('.chip');
  if (!chip) return;
  activeFilter = chip.dataset.filter;
  renderFiles(state.files);
});

$('sel-all').addEventListener('change', (e) => {
  const visible = state.files.filter((f) => matchesFilter(f, activeFilter) && !f.skipped);
  const paths = visible.map((f) => f.path);
  window.pywebview.api.set_selection(paths, e.target.checked).then(applyFromApi);
});

$('btn-refresh').addEventListener('click', () => {
  window.pywebview.api.rescan().then(applyFromApi);
});

$('btn-start').addEventListener('click', () => {
  if (state.trash) {
    askConfirm(
      ui('ask_start_title'),
      ui('ask_start_text', { n: state.selected_count }),
      () => window.pywebview.api.start().then(applyFromApi),
    );
  } else {
    window.pywebview.api.start().then(applyFromApi);
  }
});

$('btn-pause').addEventListener('click', () => {
  window.pywebview.api.pause_toggle().then(applyFromApi);
});

$('btn-stop').addEventListener('click', () => {
  window.pywebview.api.stop().then(applyFromApi);
});

$('btn-trash').addEventListener('click', () => {
  askConfirm(
    ui('ask_trash_title'),
    ui('ask_trash_text', { n: state.trashable }),
    () => window.pywebview.api.trash_verified().then(applyFromApi),
  );
});

$('opt-recursive').addEventListener('change', (e) => {
  window.pywebview.api.set_recursive(e.target.checked).then(applyFromApi);
});

$('opt-shutdown').addEventListener('change', (e) => {
  window.pywebview.api.set_shutdown_after(e.target.checked).then(applyFromApi);
});

$('opt-eject').addEventListener('change', (e) => {
  window.pywebview.api.set_eject_after(e.target.checked).then(applyFromApi);
});

$('opt-vmaf').addEventListener('change', (e) => {
  window.pywebview.api.set_measure_quality(e.target.checked).then(applyFromApi);
});

$('opt-follow').addEventListener('change', (e) => {
  window.pywebview.api.set_follow_active(e.target.checked).then(applyFromApi);
});

$('opt-auto-update').addEventListener('change', (e) => {
  window.pywebview.api.set_auto_check_updates(e.target.checked).then(applyFromApi);
});

$('btn-check-updates').addEventListener('click', () => {
  window.pywebview.api.check_updates().then(applyFromApi);
});

$('btn-update-install').addEventListener('click', () => {
  window.pywebview.api.install_update().then(applyFromApi);
});

$('btn-update-open').addEventListener('click', () => {
  window.pywebview.api.open_release_page().then(applyFromApi);
});

$('btn-update-later').addEventListener('click', () => {
  window.pywebview.api.dismiss_update().then(applyFromApi);
});

$('btn-cancel-shutdown').addEventListener('click', () => {
  window.pywebview.api.cancel_shutdown().then(applyFromApi);
});

$('btn-resume-session').addEventListener('click', () => {
  window.pywebview.api.resume_session().then(applyFromApi);
});

$('btn-dismiss-session').addEventListener('click', () => {
  window.pywebview.api.dismiss_session().then(applyFromApi);
});

$('opt-trash').addEventListener('change', (e) => {
  window.pywebview.api.set_trash(e.target.checked).then(applyFromApi);
});

function setupWindowDrag() {
  const api = () => (window.pywebview && window.pywebview.api) || null;
  let lastDrag = false;
  const syncDrag = (on) => {
    if (on === lastDrag) return;
    lastDrag = on;
    const a = api();
    if (a && a.set_drag) a.set_drag(on);
  };

  document.addEventListener('mousemove', (e) => {
    const el = e.target;
    const inHead = Boolean(el && el.closest && el.closest('.side__head, .main__head'));
    const onControl = Boolean(el && el.closest && el.closest('button, input, label, a, [role="button"]'));
    syncDrag(inHead && !onControl);
  }, { passive: true });
  document.addEventListener('mouseleave', () => syncDrag(false));
  window.addEventListener('blur', () => syncDrag(false));
}

function setupDropZone() {
  let depth = 0;
  document.addEventListener('dragover', (e) => { e.preventDefault(); });
  document.addEventListener('dragenter', (e) => {
    e.preventDefault();
    depth += 1;
    document.body.classList.add('drag-over');
  });
  document.addEventListener('dragleave', () => {
    depth = Math.max(0, depth - 1);
    if (depth === 0) document.body.classList.remove('drag-over');
  });
  document.addEventListener('drop', (e) => {
    e.preventDefault();
    depth = 0;
    document.body.classList.remove('drag-over');
  });
}

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text == null ? '' : String(text);
  return div.innerHTML;
}

window.addEventListener('pywebviewready', () => {
  setupWindowDrag();
  setupDropZone();
  window.pywebview.api.get_state().then(applyFromApi);
});

$('btn-gear').addEventListener('click', () => {
  $('settings').hidden = false;
});

$('settings-close').addEventListener('click', () => {
  $('settings').hidden = true;
});

$('settings').addEventListener('click', (e) => {
  if (e.target === $('settings')) $('settings').hidden = true;
});

document.addEventListener('keydown', (e) => {
  if (e.key !== 'Escape') return;
  if (!$('settings').hidden) $('settings').hidden = true;
  else if (!$('modal').hidden) $('modal').hidden = true;
});
