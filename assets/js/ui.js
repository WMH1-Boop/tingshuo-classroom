/* ==========================================================================
   ui.js —— 交互引擎：音频 / 录音 / 翻牌 / 组句 / 弹窗 / 抽屉 / 图表 / 提示
   ========================================================================== */

window.APP = window.APP || {};

APP.ui = (function () {
  /* ------------------------------------------------ 提示条 */

  let toastHost;
  function ensureToastHost() {
    if (toastHost) return toastHost;
    toastHost = document.createElement('div');
    toastHost.className = 'toasts';
    document.body.appendChild(toastHost);
    return toastHost;
  }

  function toast(msg, opts) {
    const o = opts || {};
    const host = ensureToastHost();
    const el = document.createElement('div');
    el.className = 'toast';
    el.innerHTML = `${APP.icon(o.icon || 'check', 15)}<span>${msg}</span>`;
    host.appendChild(el);
    setTimeout(() => {
      el.classList.add('is-out');
      setTimeout(() => el.remove(), 400);
    }, o.duration || 2400);
    return el;
  }

  /* ------------------------------------------------ 弹窗 */

  let modalHost;

  function ensureModalHost() {
    if (modalHost) return modalHost;
    modalHost = document.createElement('div');
    modalHost.className = 'overlay';
    modalHost.setAttribute('role', 'dialog');
    modalHost.setAttribute('aria-modal', 'true');
    modalHost.innerHTML = '<div class="modal" id="modal-inner"></div>';
    document.body.appendChild(modalHost);
    modalHost.addEventListener('click', (e) => {
      if (e.target === modalHost) closeModal();
    });
    return modalHost;
  }

  function showModal(cfg) {
    const host = ensureModalHost();
    const inner = host.querySelector('#modal-inner');
    inner.className = 'modal' + (cfg.size ? ' modal--' + cfg.size : '');

    const actions = (cfg.actions || [{ label: '知道了', kind: 'primary' }])
      .map((a, i) => `<button class="btn ${a.kind ? 'btn--' + a.kind : ''}" data-act="${i}">${a.label}</button>`)
      .join('');

    inner.innerHTML = `
      <div class="modal__head">
        ${cfg.icon ? `<div class="modal__icon ${cfg.iconKind ? 'modal__icon--' + cfg.iconKind : ''}">${APP.icon(cfg.icon, 19)}</div>` : ''}
        <div style="flex:1;min-width:0">
          <div class="modal__title">${cfg.title || ''}</div>
          ${cfg.sub ? `<div class="modal__sub">${cfg.sub}</div>` : ''}
        </div>
        <button class="btn btn--icon btn--sm btn--quiet" data-close aria-label="关闭">${APP.icon('x', 15)}</button>
      </div>
      ${cfg.body ? `<div class="modal__body late">${cfg.body}</div>` : ''}
      ${cfg.actions === null ? '' : `<div class="modal__foot">${actions}</div>`}`;

    const btns = APP.$$('[data-act]', inner);
    btns.forEach((b, i) => {
      b.addEventListener('click', () => {
        const a = (cfg.actions || [{ label: '知道了' }])[i];
        const keep = a && a.onClick ? a.onClick(b) : undefined;
        if (keep !== false) closeModal();
      });
    });
    inner.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', closeModal));

    host.classList.add('is-open');
    document.body.style.overflow = 'hidden';
    return inner;
  }

  function closeModal() {
    if (!modalHost) return;
    modalHost.classList.remove('is-open');
    document.body.style.overflow = '';
  }

  /* ------------------------------------------------ 抽屉 */

  let drawerWrap;

  function showDrawer(cfg) {
    if (!drawerWrap) {
      drawerWrap = document.createElement('div');
      drawerWrap.className = 'drawer-wrap';
      drawerWrap.innerHTML = '<div class="drawer" id="drawer-inner"></div>';
      document.body.appendChild(drawerWrap);
      drawerWrap.addEventListener('click', (e) => {
        if (e.target === drawerWrap) closeDrawer();
      });
    }
    const inner = drawerWrap.querySelector('#drawer-inner');
    inner.innerHTML = `
      <div class="drawer__head">
        <div class="row">
          <div style="flex:1">
            <div class="panel__title" style="font-size:15.5px">${cfg.title || ''}</div>
            ${cfg.sub ? `<div class="panel__hint" style="margin-top:3px">${cfg.sub}</div>` : ''}
          </div>
          <button class="btn btn--icon btn--sm btn--quiet" data-close aria-label="关闭">${APP.icon('x', 15)}</button>
        </div>
      </div>
      <div class="drawer__body late">${cfg.body || ''}</div>
      ${cfg.foot ? `<div class="drawer__foot">${cfg.foot}</div>` : ''}`;

    inner.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', closeDrawer));
    if (cfg.onMount) cfg.onMount(inner);

    drawerWrap.classList.add('is-open');
    document.body.style.overflow = 'hidden';
    return inner;
  }

  function closeDrawer() {
    if (!drawerWrap) return;
    drawerWrap.classList.remove('is-open');
    document.body.style.overflow = '';
  }

  /* ------------------------------------------------ 确认框 */

  function confirm(cfg) {
    showModal({
      title: cfg.title || '确认操作',
      sub: cfg.sub,
      icon: cfg.icon || 'warn',
      iconKind: cfg.iconKind || 'coral',
      size: 'narrow',
      body: cfg.body ? `<p class="t-s t-dim lh-tight" style="padding:4px 2px 8px">${cfg.body}</p>` : '',
      actions: [
        { label: cfg.cancelLabel || '取消', kind: 'ghost' },
        { label: cfg.okLabel || '确认', kind: cfg.okKind || 'coral', onClick: cfg.onOk }
      ]
    });
  }

  /* ------------------------------------------------ 音频播放器 */

  function fmtTime(s) {
    s = Number(s) || 0;
    const m = Math.floor(s / 60);
    const sec = Math.floor(s % 60);
    return String(m).padStart(2, '0') + ':' + String(sec).padStart(2, '0');
  }

  /* ---------- 语音合成：能力探测 + 中文语音回退 ---------- */
  let _ttsVoices = [];
  function loadVoices() {
    if (!('speechSynthesis' in window)) return [];
    try { _ttsVoices = speechSynthesis.getVoices() || []; } catch (e) { _ttsVoices = []; }
    return _ttsVoices;
  }
  if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
    loadVoices();
    try { speechSynthesis.onvoiceschanged = loadVoices; } catch (e) {}
  }
  function pickZhVoice() {
    const list = _ttsVoices.length ? _ttsVoices : loadVoices();
    if (!list.length) return null;
    return list.find(function (v) { return /^zh(-|_)?/i.test(v.lang); }) ||
           list.find(function (v) { return /Chinese|普通话|中文/i.test(v.name); }) ||
           list[0];
  }
  function ttsSupported() {
    return 'speechSynthesis' in window && 'SpeechSynthesisUtterance' in window;
  }

  /* 长文本按句切分依次朗读，规避 Chrome 长 utterance 约 15s 自动中断 */
  function speakText(text, opts) {
    opts = opts || {};
    const rate = opts.rate || 1;
    const h = {
      stopped: false, paused: false,
      _base: 0, _t0: 0, _chunks: [], _idx: 0, _u: null, _raf: 0,
      _estTotal: 0,
      onstart: opts.onstart, onend: opts.onend, onprogress: opts.onprogress
    };
    if (!ttsSupported()) { h._unsupported = true; return h; }

    const raw = String(text || '').replace(/\s+/g, ' ');
    const parts = raw.split(/(?<=[。！？!?；;])/).map(function (s) { return s.trim(); }).filter(Boolean);
    h._chunks = parts.length ? parts : [raw];
    h._estTotal = Math.max(raw.length * 0.22 / rate, 0.8);

    function elapsed() {
      return h._base + (h._t0 ? (performance.now() - h._t0) / 1000 : 0);
    }
    function tick() {
      if (h.stopped || h.paused) return;
      if (typeof h.onprogress === 'function') h.onprogress(elapsed(), h._estTotal);
      h._raf = requestAnimationFrame(tick);
    }
    function speakNext() {
      if (h.stopped) return;
      if (h._idx >= h._chunks.length) {
        cancelAnimationFrame(h._raf);
        h._t0 = 0;
        if (typeof h.onend === 'function') h.onend();
        return;
      }
      const u = new SpeechSynthesisUtterance(h._chunks[h._idx]);
      const v = pickZhVoice();
      if (v) u.voice = v;
      u.lang = v ? v.lang : 'zh-CN';
      u.rate = rate;
      u.pitch = 1;
      u.onstart = function () {
        if (h._idx === 0) {
          h._base = 0; h._t0 = performance.now();
          if (typeof h.onstart === 'function') h.onstart();
        } else if (!h._t0) {
          h._t0 = performance.now();
        }
        cancelAnimationFrame(h._raf);
        h._raf = requestAnimationFrame(tick);
      };
      u.onend = function () {
        if (h.stopped) return;
        if (h._t0) { h._base += (performance.now() - h._t0) / 1000; h._t0 = 0; }
        h._idx++;
        cancelAnimationFrame(h._raf);
        speakNext();
      };
      u.onerror = function () {
        if (h.stopped) return;
        h._idx++;
        cancelAnimationFrame(h._raf);
        speakNext();
      };
      h._u = u;
      try {
        if (speechSynthesis.paused) speechSynthesis.resume();
        speechSynthesis.speak(u);
      } catch (e) { h._idx++; speakNext(); }
    }
    h._speakNext = speakNext;
    speakNext();
    return h;
  }
  function stopTTS(h) {
    if (!h) return;
    h.stopped = true;
    cancelAnimationFrame(h._raf);
    if (ttsSupported()) { try { speechSynthesis.cancel(); } catch (e) {} }
  }
  function pauseTTS(h) {
    if (!h || h.stopped || h.paused) return;
    h.paused = true;
    if (h._t0) { h._base += (performance.now() - h._t0) / 1000; h._t0 = 0; }
    cancelAnimationFrame(h._raf);
    if (ttsSupported()) { try { speechSynthesis.pause(); } catch (e) {} }
  }
  function resumeTTS(h) {
    if (!h || h.stopped || !h.paused) return;
    h.paused = false;
    h._t0 = performance.now();
    if (ttsSupported()) { try { speechSynthesis.resume(); } catch (e) {} }
    h._raf = requestAnimationFrame(function () { h._speakNext && h._speakNext(); });
  }

  /* 读取录音 blob 的真实时长；Chrome 对 MediaRecorder WebM 常返回 Infinity，
     用 seek 到极大值的方式逼浏览器计算出真实 duration，失败时回退到墙钟时长 */
  function measureDuration(url, fallback) {
    return new Promise(function (resolve) {
      var done = false;
      var a = document.createElement('audio');
      function finish(v) {
        if (done) return;
        done = true;
        a.onloadedmetadata = null;
        a.ontimeupdate = null;
        a.onerror = null;
        try { a.removeAttribute('src'); } catch (e) {}
        resolve(Number.isFinite(v) && v > 0 ? v : fallback);
      }
      a.preload = 'metadata';
      a.onloadedmetadata = function () {
        if (Number.isFinite(a.duration) && a.duration > 0) { finish(a.duration); return; }
        try {
          a.currentTime = 1e101;
          a.ontimeupdate = function () {
            a.ontimeupdate = null;
            finish(Number.isFinite(a.duration) ? a.duration : fallback);
          };
        } catch (e) { finish(fallback); }
      };
      a.onerror = function () { finish(fallback); };
      setTimeout(function () { finish(a.duration); }, 2000);
      a.src = url;
    });
  }

  /* ---------- 服务端神经语音（晓晓）：所有合成音频统一走 /api/tts ---------- */
  function ttsServerUrl(text, rate) {
    const r = rate === 0.8 ? '-18%' : rate === 1.2 ? '6%' : '-8%';
    return '/api/tts?text=' + encodeURIComponent(String(text || '').slice(0, 300)) +
      '&rate=' + encodeURIComponent(r);
  }

  /* 返回与 speakText 类似的 handle；失败时调用 opts.onerror 让调用方回退浏览器合成 */
  function serverSpeak(text, opts) {
    const a = new Audio();
    a.preload = 'auto';
    a.src = ttsServerUrl(text, opts.rate);
    const h = {
      stopped: false,
      audio: a,
      stop: function () {
        h.stopped = true;
        try { a.pause(); } catch (e) {}
      }
    };
    let notified = false;
    const fail = function () {
      if (notified || h.stopped) return;
      notified = true;
      if (typeof opts.onerror === 'function') opts.onerror();
    };
    a.addEventListener('loadedmetadata', function () {
      if (typeof opts.onstart === 'function' && !h.stopped) opts.onstart();
    });
    a.addEventListener('timeupdate', function () {
      if (h.stopped || !a.duration) return;
      if (typeof opts.onprogress === 'function') opts.onprogress(a.currentTime, a.duration);
    });
    a.addEventListener('ended', function () {
      if (!h.stopped && typeof opts.onend === 'function') opts.onend();
    });
    a.addEventListener('error', fail);
    const p = a.play();
    if (p && p.catch) p.catch(fail);
    return h;
  }

  /* ---------- 播放单例：全站同一时刻只允许一个音频在播 ---------- */
  let _curHost = null;
  function stopAllAudio() {
    /* 先停托管播放器，重置各自内部状态 */
    APP.$$('.audio').forEach(function (a) { if (a._player && a._player.stop) a._player.stop(); });
    /* 兜底：清空合成语音与所有 <audio>，并去掉正在播放的视觉态 */
    if (ttsSupported()) { try { speechSynthesis.cancel(); } catch (e) {} }
    document.querySelectorAll('audio').forEach(function (a) { try { a.pause(); } catch (e) {} });
    document.querySelectorAll('.audio.is-playing').forEach(function (a) { a.classList.remove('is-playing'); });
    _curHost = null;
  }
  function claim(host) {
    if (_curHost !== host) stopAllAudio();
    _curHost = host;
  }
  /* 对外：朗读任意文本（逐句按钮 / 标准音对比），会先停掉其它音频 */
  function speak(text, opts) {
    opts = opts || {};
    stopAllAudio();
    let fellBack = false;
    const fallback = function () {
      if (fellBack) return;
      fellBack = true;
      if (!ttsSupported()) {
        toast('当前浏览器不支持语音合成 / Trình duyệt không hỗ trợ đọc to', { icon: 'info' });
        return;
      }
      const h2 = speakText(text, {
        rate: opts.rate || 1,
        onstart: opts.onstart, onend: opts.onend, onprogress: opts.onprogress
      });
      if (h2._unsupported) {
        toast('当前浏览器不支持语音合成 / Trình duyệt không hỗ trợ đọc to', { icon: 'info' });
      }
    };
    const h = serverSpeak(text, {
      rate: opts.rate || 1,
      onstart: opts.onstart,
      onprogress: opts.onprogress,
      onend: opts.onend,
      onerror: fallback
    });
    _curHost = opts.host || null;
    return h;
  }

  /* ---------- 音频播放器（真实 <audio> 优先，无文件时用合成语音） ---------- */
  const SPEEDS = [1, 0.8, 1.2];

  function initAudio(el) {
    if (el._inited) return;
    el._inited = true;
    const wave = el.querySelector('.wave');
    const now = el.querySelector('.t-now');
    const all = el.querySelector('.t-all');
    const play = el.querySelector('.audio__play');
    if (!wave || !play) return;

    const src = (el.dataset.src || '').trim();
    let text = (el.dataset.text || '').trim();
    if (!text) {
      const s = el.querySelector('.audio__meta span');
      if (s) text = (s.textContent || '').trim();
    }
    const isSynth = !src;

    const N = 64;
    wave.innerHTML = '';
    const bars = [];
    for (let i = 0; i < N; i++) {
      const b = document.createElement('b');
      const hh = 18 + Math.abs(Math.sin(i * 0.7)) * 52 + Math.random() * 26;
      b.style.setProperty('--h', Math.min(100, hh) + '%');
      b.style.setProperty('--d', (i * 0.037).toFixed(2) + 's');
      wave.appendChild(b);
      bars.push(b);
    }

    let audio = null;
    let tts = null;
    let ttsAudio = null;
    let dur = Number(el.dataset.dur) || 0;
    let rate = el.dataset.speed === 'slow' ? 0.8 : 1;
    let loop = el.dataset.loop === '1';
    let playing = false;
    let frac = 0;

    /* 合成语音：明确标注 */
    if (isSynth) {
      const meta = el.querySelector('.audio__meta');
      if (meta && !meta.querySelector('.audio__syn')) {
        const tag = document.createElement('span');
        tag.className = 'pill pill--mute audio__syn';
        tag.textContent = '合成语音';
        meta.appendChild(tag);
      }
    }

    /* 倍速按钮：把旧的「慢速」改造成 0.8 / 1.0 / 1.2 循环；没有则注入一个 */
    let speedBtn = el.querySelector('[data-act="slow"]');
    if (speedBtn) { speedBtn.dataset.act = 'speed'; }
    else {
      const tools = el.querySelector('.audio__tools');
      if (tools) {
        speedBtn = document.createElement('button');
        speedBtn.className = 'tool';
        speedBtn.dataset.act = 'speed';
        tools.appendChild(speedBtn);
      }
    }
    const setSpeedLabel = function () {
      if (!speedBtn) return;
      speedBtn.textContent = (rate === 1 ? '1.0x' : rate.toFixed(1) + 'x');
    };
    setSpeedLabel();
    if (speedBtn) speedBtn.classList.toggle('is-on', rate !== 1);

    const paint = function () {
      const upto = Math.round(frac * N);
      for (let i = 0; i < N; i++) bars[i].classList.toggle('is-past', i < upto);
      if (now) now.textContent = fmtTime(frac * (dur || 0));
    };
    if (all && dur) all.textContent = fmtTime(dur);

    if (src) {
      audio = new Audio();
      audio.src = src;
      audio.preload = 'metadata';
      audio.loop = loop;
      audio.playbackRate = rate;
      audio.addEventListener('loadedmetadata', function () {
        if (isFinite(audio.duration) && audio.duration > 0) {
          dur = audio.duration;
          if (all) all.textContent = fmtTime(dur);
        }
        paint();
      });
      audio.addEventListener('timeupdate', function () {
        if (dur) frac = Math.min(1, audio.currentTime / dur);
        paint();
      });
      audio.addEventListener('ended', function () {
        if (loop) { audio.currentTime = 0; var p = audio.play(); if (p && p.catch) p.catch(function () {}); }
        else { playing = false; el.classList.remove('is-playing'); frac = 1; paint(); }
      });
      audio.addEventListener('error', function () {
        playing = false; el.classList.remove('is-playing');
        toast('音频加载失败 / Không tải được audio', { icon: 'info' });
      });
    }

    /* 优先播放服务端神经语音（晓晓 mp3），失败再回退浏览器合成 */
    function launchTTS() {
      if (!text) {
        toast('没有可朗读的文字 / Không có nội dung để đọc', { icon: 'info' });
        playing = false; el.classList.remove('is-playing');
        return;
      }
      if (!ttsAudio) {
        ttsAudio = new Audio();
        ttsAudio.preload = 'auto';
        ttsAudio.addEventListener('loadedmetadata', function () {
          if (isFinite(ttsAudio.duration) && ttsAudio.duration > 0) {
            dur = ttsAudio.duration;
            if (all) all.textContent = fmtTime(dur);
            paint();
          }
        });
        ttsAudio.addEventListener('timeupdate', function () {
          if (dur) frac = Math.min(1, ttsAudio.currentTime / dur);
          paint();
        });
        ttsAudio.addEventListener('ended', function () {
          if (loop) {
            try { ttsAudio.currentTime = 0; ttsAudio.play(); } catch (e) {}
          } else {
            playing = false; el.classList.remove('is-playing'); frac = 1; paint();
          }
        });
      }
      let fellBack = false;
      const fallback = function () {
        if (fellBack) return;
        fellBack = true;
        startBrowserTTS();
      };
      ttsAudio.onerror = fallback;
      ttsAudio.loop = loop;
      if (frac >= 1) { frac = 0; paint(); }
      ttsAudio.src = ttsServerUrl(text, rate);
      const p = ttsAudio.play();
      if (p && p.catch) p.catch(fallback);
    }

    function startBrowserTTS() {
      if (!text) {
        toast('没有可朗读的文字 / Không có nội dung để đọc', { icon: 'info' });
        playing = false; el.classList.remove('is-playing');
        return;
      }
      const est = Math.max(text.length * 0.22 / rate, 0.8);
      if (!dur) dur = est;
      if (all) all.textContent = fmtTime(dur);
      tts = speakText(text, {
        rate: rate,
        onprogress: function (elapsed, total) {
          const denom = Math.max(total, est);
          frac = Math.min(0.999, elapsed / denom);
          paint();
        },
        onend: function () {
          if (loop) {
            frac = 0; paint();
            launchTTS();
          } else {
            playing = false; el.classList.remove('is-playing'); frac = 1; paint();
          }
        }
      });
      if (tts._unsupported) {
        toast('当前浏览器不支持语音合成 / Trình duyệt không hỗ trợ đọc to', { icon: 'info' });
        playing = false; el.classList.remove('is-playing');
      }
    }

    function start() {
      if (playing) return;
      claim(el);
      playing = true;
      el.classList.add('is-playing');
      if (src) {
        if (frac >= 1 || (dur && audio.currentTime >= dur)) audio.currentTime = 0;
        audio.playbackRate = rate;
        var p = audio.play();
        if (p && p.catch) p.catch(function () {
          playing = false; el.classList.remove('is-playing');
          toast('无法自动播放，请再点一次 / Vui lòng bấm lại', { icon: 'info' });
        });
      } else {
        if (frac >= 1) { frac = 0; paint(); }
        launchTTS();
      }
    }
    function stop() {
      if (audio) { try { audio.pause(); } catch (e) {} }
      if (ttsAudio) { try { ttsAudio.pause(); } catch (e) {} }
      if (tts) { stopTTS(tts); tts = null; }
      playing = false;
      el.classList.remove('is-playing');
      if (_curHost === el) _curHost = null;
    }
    function toggle() { if (playing) stop(); else start(); }

    play.addEventListener('click', toggle);

    /* 进度：真实音频可拖动定位；合成语音不支持精确拖动，点击从头重放 */
    let dragging = false;
    function seekFromEvent(e) {
      const r = wave.getBoundingClientRect();
      const f = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
      if (src && audio && dur) {
        audio.currentTime = f * dur;
        frac = f; paint();
      } else {
        frac = 0; paint();
        if (playing) { stop(); start(); }
      }
    }
    wave.addEventListener('pointerdown', function (e) { dragging = true; seekFromEvent(e); });
    wave.addEventListener('pointermove', function (e) { if (dragging) seekFromEvent(e); });
    window.addEventListener('pointerup', function () { dragging = false; });

    el.querySelectorAll('[data-act]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        const a = btn.dataset.act;
        if (a === 'loop') {
          loop = !loop;
          el.dataset.loop = loop ? '1' : '0';
          btn.classList.toggle('is-on', loop);
          if (audio) audio.loop = loop;
          toast(loop ? '循环播放已开启' : '循环播放已关闭', { icon: 'repeat' });
        } else if (a === 'speed') {
          var i = SPEEDS.indexOf(rate);
          rate = SPEEDS[(i + 1) % SPEEDS.length];
          if (audio) { try { audio.playbackRate = rate; } catch (e) {} }
          btn.classList.add('is-on');
          setSpeedLabel();
          toast('已切换到 ' + (rate === 1 ? '1.0' : rate.toFixed(1)) + ' 倍速', { icon: 'slow', duration: 1400 });
        }
      });
    });

    el._player = { toggle: toggle, stop: stop, start: start, get playing() { return playing; } };
    paint();
  }

  /* ------------------------------------------------ 录音：getUserMedia + MediaRecorder + IndexedDB */

  const REC_DB = 'tingshuo-recordings';
  const REC_STORE = 'records';
  let _recDb = null;
  function openRecDb() {
    return new Promise(function (resolve, reject) {
      if (_recDb) return resolve(_recDb);
      if (!('indexedDB' in window)) return reject(new Error('no-indexeddb'));
      const req = indexedDB.open(REC_DB, 1);
      req.onupgradeneeded = function () {
        const db = req.result;
        if (!db.objectStoreNames.contains(REC_STORE)) db.createObjectStore(REC_STORE, { keyPath: 'key' });
      };
      req.onsuccess = function () { _recDb = req.result; resolve(_recDb); };
      req.onerror = function () { reject(req.error); };
    });
  }
  function recGet(key) {
    return openRecDb().then(function (db) {
      return new Promise(function (resolve) {
        try {
          const tx = db.transaction(REC_STORE, 'readonly');
          const r = tx.objectStore(REC_STORE).get(key);
          r.onsuccess = function () { resolve(r.result || null); };
          r.onerror = function () { resolve(null); };
        } catch (e) { resolve(null); }
      });
    }).catch(function () { return null; });
  }
  function recPut(rec) {
    return openRecDb().then(function (db) {
      return new Promise(function (resolve) {
        try {
          const tx = db.transaction(REC_STORE, 'readwrite');
          tx.objectStore(REC_STORE).put(rec);
          tx.oncomplete = function () { resolve(true); };
          tx.onerror = function () { resolve(false); };
        } catch (e) { resolve(false); }
      });
    }).catch(function () { return false; });
  }
  function recKeyOf(el) {
    if (el.dataset.recKey) return el.dataset.recKey;
    const panel = el.closest('[data-panel]');
    let courseId = 'global';
    try { if (APP.course && APP.course.get) courseId = APP.course.get().id || courseId; } catch (e) {}
    const cAttr = el.closest('[data-course]');
    if (cAttr && cAttr.dataset.course) courseId = cAttr.dataset.course;
    const panelKey = panel ? panel.dataset.panel : 'main';
    const item = el.dataset.item || 'rec';
    return courseId + ':' + panelKey + ':' + item;
  }
  function pickMime() {
    if (typeof MediaRecorder === 'undefined' || !MediaRecorder.isTypeSupported) return '';
    const cands = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg'];
    for (let i = 0; i < cands.length; i++) {
      try { if (MediaRecorder.isTypeSupported(cands[i])) return cands[i]; } catch (e) {}
    }
    return '';
  }
  function recDeniedModal(reason) {
    showModal({
      icon: 'mic', iconKind: 'coral',
      title: '无法使用麦克风',
      sub: 'KHÔNG DÙNG ĐƯỢC MICRO · 请在浏览器中允许权限',
      body: `<p class="t-s t-dim" style="line-height:1.9">
        ${reason || '请点击浏览器地址栏左侧的权限图标，允许此网站使用麦克风，然后重试。'}<br>
        <em class="t-xs t-faint" style="font-style:normal">Vui lòng cho phép trang web dùng micro trong cài đặt trình duyệt, rồi thử lại.</em>
      </p>
      <p class="t-xs t-faint" style="line-height:1.85;margin-top:8px">
        · 录音仅保存在当前设备，不会上传，也不会同步给任何人。<br>
        <em style="font-style:normal">· Bản ghi chỉ lưu trên thiết bị này, không tải lên và không gửi cho ai.</em>
      </p>`,
      actions: [{ label: '知道了', kind: 'primary' }]
    });
  }

  function initRec(el) {
    if (el._inited) return;
    el._inited = true;
    const label = el.querySelector('.rec__label') || el;
    const baseLabel = label.textContent;
    const maxSec = Number(el.dataset.max) || 30;
    const key = recKeyOf(el);
    el.dataset.recKey = key;

    const st = {
      stream: null, mr: null, chunks: [], t0: 0, timer: null,
      holding: false, active: false, blobUrl: '', seconds: 0, review: null, audio: null
    };
    el._rec = st;

    function setLabel(txt) { if (label) label.textContent = txt; }

    function clearReview() {
      if (st.review && st.review.parentNode) st.review.parentNode.removeChild(st.review);
      st.review = null;
      if (st.audio) { try { st.audio.pause(); } catch (e) {} st.audio = null; }
    }
    function revokeBlob() {
      if (st.blobUrl) { try { URL.revokeObjectURL(st.blobUrl); } catch (e) {} st.blobUrl = ''; }
    }
    function stopTracks() {
      if (st.stream) {
        st.stream.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });
        st.stream = null;
      }
    }
    function teardown() {
      if (st.timer) { clearInterval(st.timer); st.timer = null; }
      if (st.mr && st.mr.state !== 'inactive') { try { st.mr.stop(); } catch (e) {} }
      st.mr = null;
      stopTracks();
      el.classList.remove('is-rec');
      st.holding = false;
      st.active = false;
    }

    function finishRecording() {
      const secs = Math.max(0, Math.min(maxSec, Math.round((Date.now() - st.t0) / 1000)));
      if (secs < 1) {
        teardown();
        setLabel(baseLabel);
        toast('录音太短，请按住至少 1 秒 / Giữ ít nhất 1 giây', { icon: 'info' });
        return;
      }
      st.seconds = secs;
      /* mr.onstop 会组装 Blob 并保存 */
      try { if (st.mr && st.mr.state !== 'inactive') st.mr.stop(); } catch (e) {}
    }

    function onBlobReady(blob, mime) {
      revokeBlob();
      st.blob = blob;
      st.mime = mime;
      st.blobUrl = URL.createObjectURL(blob);
      el.dataset.duration = st.seconds;
      const wallSeconds = st.seconds;
      const rec = { key: key, blob: blob, mime: mime, seconds: st.seconds, savedAt: Date.now() };
      recPut(rec).then(function (ok) {
        if (!ok) console.warn('[rec] IndexedDB 保存失败，仅本次会话可回听', rec.key);
      });
      renderReview();
      el.classList.add('rec--done');
      setLabel('已录制 ' + fmtTime(st.seconds));
      document.dispatchEvent(new CustomEvent('rec:done', { detail: { el: el, seconds: st.seconds, blobUrl: st.blobUrl } }));
      toast('录音完成，请点击「确认保存」上传给老师 / Nhấn Lưu để gửi giáo viên', { icon: 'info', duration: 3000 });
      /* 墙钟时长可能与音频内容不一致（切后台被节流、MediaRecorder 丢帧），以音频元数据为准 */
      measureDuration(st.blobUrl, wallSeconds).then(function (real) {
        const secs = Math.max(1, Math.round(real));
        st.measured = true;
        if (!Number.isFinite(secs) || Math.abs(secs - wallSeconds) < 1) return;
        st.seconds = secs;
        el.dataset.duration = secs;
        setLabel('已录制 ' + fmtTime(secs));
        if (st.review) {
          const t = st.review.querySelector('.rec-review__t');
          if (t) t.textContent = fmtTime(secs);
        }
        recPut({ key: key, blob: blob, mime: mime, seconds: secs, savedAt: Date.now() });
      });
    }

    function uploadCurrent() {
      if (!st.blob) return Promise.resolve({ skipped: true });
      if (!(window.APP && APP.api && APP.api.uploadRecording)) return Promise.resolve({ skipped: true });
      let courseId = '';
      try {
        if (APP.course && APP.course.get) {
          const c = APP.course.get();
          if (c && c.id) courseId = c.id;
        }
      } catch (err) { /* 忽略 */ }
      if (!courseId) {
        const holder = el.closest('[data-course]');
        if (holder) courseId = holder.dataset.course || '';
      }
      if (!courseId) return Promise.resolve({ skipped: true });
      const panel = el.closest('[data-panel]');
      const taskKey = (panel && panel.dataset.panel) || el.dataset.task || 'social';
      const itemKey = el.dataset.item || 'record';
      /* 上传前确保秒数已按音频元数据校正，避免教师端显示时长与录音不符 */
      const send = function () {
        return APP.api.uploadRecording(courseId, taskKey, itemKey, st.blob, st.seconds);
      };
      if (st.measured) return send();
      return measureDuration(st.blobUrl, st.seconds).then(function (real) {
        st.seconds = Math.max(1, Math.round(real));
        st.measured = true;
        return send();
      });
    }
    el._upload = uploadCurrent;

    function renderReview() {
      clearReview();
      const std = (el.dataset.std || '').trim();
      const wrap = document.createElement('div');
      wrap.className = 'rec-review';
      wrap.innerHTML =
        '<span class="rec-review__t">' + fmtTime(st.seconds) + '</span>' +
        '<button class="btn btn--sm" data-rec-act="play"><span class="i-play"></span>回听</button>' +
        (std ? '<button class="btn btn--sm btn--quiet" data-rec-act="std">标准音</button>' : '') +
        '<button class="btn btn--sm btn--quiet" data-rec-act="redo">重录</button>' +
        '<button class="btn btn--sm btn--primary" data-rec-act="save">确认保存</button>';
      st.audio = document.createElement('audio');
      st.audio.src = st.blobUrl;
      st.audio.preload = 'metadata';
      wrap.appendChild(st.audio);

      /* 插入到录音按钮所在整行的下方，避免挤在同一行 */
      const row = el.closest('.row') || el.parentNode;
      if (row && row.parentNode) row.parentNode.insertBefore(wrap, row.nextSibling);
      else if (el.parentNode) el.parentNode.insertBefore(wrap, el.nextSibling);
      st.review = wrap;

      wrap.addEventListener('click', function (e) {
        const b = e.target.closest('[data-rec-act]');
        if (!b) return;
        const act = b.dataset.recAct;
        if (act === 'play') {
          stopAllAudio();
          st.audio.currentTime = 0;
          st.audio.play().catch(function () { toast('无法播放录音', { icon: 'info' }); });
        } else if (act === 'std') {
          if (std) speak(std, { host: el });
        } else if (act === 'redo') {
          revokeBlob();
          clearReview();
          st.blob = null;
          el.classList.remove('rec--done');
          setLabel(baseLabel);
          toast('可重新录制 / Ghi lại', { icon: 'refresh', duration: 1200 });
        } else if (act === 'save') {
          b.disabled = true;
          const old = b.textContent;
          b.textContent = '上传中…';
          uploadCurrent().then(function (res) {
            if (!res || res.skipped) {
              toast('录音已保存在本设备（未登录或演示模式）/ Đã lưu trên thiết bị này', { icon: 'check', duration: 2200 });
              return;
            }
            toast('录音已上传，等待教师批阅 / Đã gửi, chờ giáo viên chấm', { icon: 'check', duration: 2400 });
            document.dispatchEvent(new CustomEvent('rec:uploaded', { detail: { el: el, recording: res.recording } }));
          }).catch(function (err) {
            toast('上传失败，录音仍保存在本机：' + ((err && err.message) || '网络错误'), { icon: 'warn', duration: 3400 });
          }).then(function () {
            b.disabled = false;
            b.textContent = old;
          });
        }
      });
    }

    function startRecording() {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === 'undefined') {
        recDeniedModal('当前浏览器不支持录音功能，请使用最新版 Chrome / Edge / Safari。');
        return;
      }
      st.blob = null;
      navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
        st.stream = stream;
        st.chunks = [];
        const mime = pickMime();
        try {
          st.mr = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
        } catch (e) {
          try { st.mr = new MediaRecorder(stream); } catch (e2) { stopTracks(); recDeniedModal('无法初始化录音，请更换浏览器。'); return; }
        }
        st.mr.ondataavailable = function (e) { if (e.data && e.data.size > 0) st.chunks.push(e.data); };
        st.mr.onstop = function () {
          const blob = new Blob(st.chunks, { type: (st.mr && st.mr.mimeType) || 'audio/webm' });
          const mime = (st.mr && st.mr.mimeType) || 'audio/webm';
          stopTracks();
          if (!blob.size) { teardown(); setLabel(baseLabel); toast('未录到声音 / Không có âm thanh', { icon: 'info' }); return; }
          onBlobReady(blob, mime);
        };
        st.mr.onerror = function () {
          teardown(); setLabel(baseLabel);
          recDeniedModal('录音出错，请重试或更换浏览器。');
        };
        try { st.mr.start(); } catch (e) { stopTracks(); recDeniedModal('无法开始录音，请重试。'); return; }

        st.active = true;
        st.holding = true;
        st.t0 = Date.now();
        el.classList.add('is-rec');
        el.classList.remove('rec--done');
        revokeBlob();
        clearReview();
        setLabel('松开结束 00:00');
        st.timer = setInterval(function () {
          const s = Math.min(maxSec, Math.floor((Date.now() - st.t0) / 1000));
          setLabel('松开结束 ' + fmtTime(s));
          if (s >= maxSec) finishRecording();
        }, 200);
      }).catch(function (err) {
        stopTracks();
        const name = (err && err.name) || '';
        if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
          recDeniedModal('麦克风权限被拒绝。请在浏览器地址栏左侧允许麦克风权限后重试。');
        } else if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
          recDeniedModal('未检测到麦克风设备，请确认设备已连接。');
        } else {
          recDeniedModal('无法访问麦克风：' + (name || err.message || '未知错误'));
        }
      });
    }

    function onPress(e) {
      if (e && e.button !== undefined && e.button !== 0) return;
      if (st.active) return;
      startRecording();
    }
    function onRelease() {
      if (!st.active) return;
      if (st.timer) { clearInterval(st.timer); st.timer = null; }
      finishRecording();
    }

    el.addEventListener('pointerdown', function (e) {
      e.preventDefault();
      if (el.setPointerCapture) { try { el.setPointerCapture(e.pointerId); } catch (err) {} }
      onPress(e);
    });
    el.addEventListener('pointerup', onRelease);
    el.addEventListener('pointerleave', function () { if (st.holding) onRelease(); });
    el.addEventListener('pointercancel', function () { if (st.holding) onRelease(); });
    el.addEventListener('keydown', function (e) {
      if (e.code === 'Space' || e.code === 'Enter') { e.preventDefault(); onPress(); }
    });
    el.addEventListener('keyup', function (e) {
      if (e.code === 'Space' || e.code === 'Enter') onRelease();
    });

    /* 刷新后恢复：若 IndexedDB 已有该任务录音，恢复“已录制”状态并可回听 */
    recGet(key).then(function (rec) {
      if (rec && rec.blob) {
        st.blob = rec.blob;
        st.mime = rec.mime || 'audio/webm';
        st.seconds = rec.seconds || 0;
        st.blobUrl = URL.createObjectURL(rec.blob);
        el.dataset.duration = st.seconds;
        el.classList.add('rec--done');
        setLabel('已录制 ' + fmtTime(st.seconds));
        renderReview();
        /* 历史记录里存的是墙钟时长，按音频元数据校正一次 */
        const stored = st.seconds;
        measureDuration(st.blobUrl, stored).then(function (real) {
          const secs = Math.max(1, Math.round(real));
          st.measured = true;
          if (!Number.isFinite(secs) || Math.abs(secs - stored) < 1) return;
          st.seconds = secs;
          el.dataset.duration = secs;
          setLabel('已录制 ' + fmtTime(secs));
          if (st.review) {
            const t = st.review.querySelector('.rec-review__t');
            if (t) t.textContent = fmtTime(secs);
          }
          recPut({ key: key, blob: rec.blob, mime: st.mime, seconds: secs, savedAt: Date.now() });
        });
      }
    });

    el._isDone = function () { return el.classList.contains('rec--done'); };
    el._stopRec = teardown;
  }

  /* 页面卸载时停止所有进行中的录音并释放麦克风 */
  function stopAllRec() {
    APP.$$('.rec').forEach(function (r) {
      if (r._rec && r._rec.active) { try { r._stopRec && r._stopRec(); } catch (e) {} }
    });
  }

  /* ------------------------------------------------ 标签页 */

  function initTabs(root) {
    const tabs = APP.$$('.tab', root);
    if (!tabs.length) return;

    let ink = root.querySelector('.tab__ink');
    if (!ink) {
      ink = document.createElement('div');
      ink.className = 'tab__ink';
      root.appendChild(ink);
    }
    ink.style.left = '0';
    ink.style.top = '0';

    function move(t) {
      const r = t.getBoundingClientRect();
      const rr = root.getBoundingClientRect();
      ink.style.width = r.width + 'px';
      ink.style.height = r.height + 'px';
      ink.style.transform = `translate(${r.left - rr.left}px, ${r.top - rr.top}px)`;
    }

    function activate(t) {
      tabs.forEach((x) => x.classList.toggle('is-active', x === t));
      move(t);
      const key = t.dataset.tab;
      APP.$$('[data-panel]').forEach((p) => {
        const on = p.dataset.panel === key;
        p.classList.toggle('is-shown', on);
        p.classList.toggle('hidden', !on);
      });
      document.dispatchEvent(new CustomEvent('tab:change', { detail: { key } }));
    }

    tabs.forEach((t) => t.addEventListener('click', () => activate(t)));

    const start = root.dataset.start ? tabs.find((t) => t.dataset.tab === root.dataset.start) : null;
    const current = start || tabs.find((t) => t.classList.contains('is-active')) || tabs[0];
    requestAnimationFrame(() => activate(current));
    window.addEventListener('resize', () => {
      const a = tabs.find((t) => t.classList.contains('is-active'));
      if (a) move(a);
    });
  }

  /* ------------------------------------------------ 折叠 */

  function initFolds() {
    APP.$$('.fold').forEach((f) => {
      const head = f.querySelector('.fold__head');
      head && head.addEventListener('click', () => f.classList.toggle('is-open'));
    });
  }

  /* ------------------------------------------------ 芯片 / 分段 */

  function initChips() {
    document.addEventListener('click', (e) => {
      const chip = e.target.closest('.chip');
      if (chip && !chip.hasAttribute('data-static')) {
        if (chip.dataset.group) {
          APP.$$(`.chip[data-group="${chip.dataset.group}"]`).forEach((c) => c.classList.remove('is-on'));
          chip.classList.add('is-on');
        } else {
          chip.classList.toggle('is-on');
        }
        document.dispatchEvent(new CustomEvent('chip:change', { detail: { el: chip } }));
      }

      const seg = e.target.closest('.seg__item');
      if (seg) {
        APP.$$('.seg__item', seg.parentElement).forEach((s) => s.classList.remove('is-on'));
        seg.classList.add('is-on');
        document.dispatchEvent(new CustomEvent('seg:change', { detail: { el: seg } }));
      }
    });
  }

  /* ------------------------------------------------ 选项判定 */

  function initOptions() {
    document.addEventListener('click', (e) => {
      const opt = e.target.closest('.opt');
      if (!opt) return;
      const group = opt.closest('[data-quiz]');
      if (!group || group.dataset.locked === '1') return;

      const opts = APP.$$('.opt', group);
      opts.forEach((o) => o.classList.remove('is-on'));
      opt.classList.add('is-on');

      const right = opt.dataset.right === '1';
      if (group.dataset.mode === 'instant') {
        if (right) {
          opt.classList.add('is-right');
          group.dataset.locked = '1';
          toast('答对了 —— 继续保持听觉判断', { icon: 'check' });
        } else {
          opt.classList.add('is-wrong');
          setTimeout(() => opt.classList.remove('is-wrong'), 600);
          const hint = group.querySelector('[data-hint]');
          if (hint) {
            hint.classList.remove('hidden');
            hint.classList.remove('pulse-once');
            void hint.offsetWidth;
            hint.classList.add('pulse-once');
          }
          toast('再听一次音频，注意调型走向', { icon: 'info' });
          setTimeout(() => {
            opts.forEach((o) => o.classList.remove('is-on'));
          }, 900);
        }
      }
      document.dispatchEvent(new CustomEvent('quiz:answer', { detail: { opt, group, right } }));
    });
  }

  /* ------------------------------------------------ 翻牌配对 */

  function initFlips() {
    const boards = APP.$$('[data-flip-board]');
    boards.forEach((board) => {
      const cards = APP.$$('.flip', board);
      let open = [];
      let matched = 0;
      let lock = false;

      cards.forEach((card) => {
        card.addEventListener('click', () => {
          if (lock || card.classList.contains('is-matched') || card.classList.contains('is-flipped')) return;
          card.classList.add('is-flipped');
          open.push(card);

          if (open.length === 2) {
            const [a, b] = open;
            if (a.dataset.pair === b.dataset.pair) {
              lock = true;
              setTimeout(() => {
                a.classList.add('is-matched');
                b.classList.add('is-matched');
                open = [];
                lock = false;
                matched++;
                const counter = board.parentElement.querySelector('[data-flip-count]');
                if (counter) counter.textContent = matched;
                if (matched === cards.length / 2) {
                  toast('配对全部完成，可以进入下一步', { icon: 'check' });
                  board.dispatchEvent(new CustomEvent('flip:done'));
                }
              }, 320);
            } else {
              lock = true;
              setTimeout(() => {
                a.classList.remove('is-flipped');
                b.classList.remove('is-flipped');
                open = [];
                lock = false;
              }, 820);
            }
          }
        });
      });
    });
  }

  /* ------------------------------------------------ 词块组句 */

  function initBuilders() {
    APP.$$('[data-builder]').forEach((box) => {
      const src = box.querySelector('[data-src]');
      const slot = box.querySelector('[data-slot]');
      if (!src || !slot) return;

      src.addEventListener('click', (e) => {
        const b = e.target.closest('.block');
        if (!b || b.classList.contains('is-used')) return;
        b.classList.add('is-used');
        const n = document.createElement('button');
        n.className = 'block pop';
        n.textContent = b.dataset.w;
        n.dataset.w = b.dataset.w;
        n.dataset.from = b.dataset.i;
        slot.appendChild(n);
        slot.scrollLeft = slot.scrollWidth;
      });

      slot.addEventListener('click', (e) => {
        const b = e.target.closest('.block');
        if (!b) return;
        const from = src.querySelector(`.block[data-i="${b.dataset.from}"]`);
        from && from.classList.remove('is-used');
        b.remove();
      });

      box._check = function () {
        const answer = (box.dataset.answer || '').split(',');
        const got = APP.$$('.block', slot).map((b) => b.dataset.w);
        const ok = got.length === answer.length && got.every((w, i) => w === answer[i]);
        slot.style.borderColor = ok ? 'rgba(21,127,118,.5)' : 'rgba(216,101,74,.5)';
        slot.style.background = ok ? 'rgba(220,239,235,.45)' : 'rgba(248,224,216,.4)';
        if (!ok) {
          slot.animate(
            [{ transform: 'translateX(0)' }, { transform: 'translateX(-5px)' },
             { transform: 'translateX(4px)' }, { transform: 'translateX(0)' }],
            { duration: 380, easing: 'ease-out' }
          );
        }
        return ok;
      };
    });
  }

  /* ------------------------------------------------ 星级 */

  function initStars() {
    APP.$$('[data-stars]').forEach((host) => {
      const stars = APP.$$('.star', host);
      let value = Number(host.dataset.value || 0);
      const paint = (v) => stars.forEach((s, i) => s.classList.toggle('is-on', i < v));
      paint(value);
      stars.forEach((s, i) => {
        s.addEventListener('click', () => {
          value = i + 1;
          paint(value);
          host.dataset.value = value;
          document.dispatchEvent(new CustomEvent('stars:change', { detail: { value } }));
        });
        s.addEventListener('mouseenter', () => paint(i + 1));
      });
      host.addEventListener('mouseleave', () => paint(value));
      APP.$$('[data-star-label]').forEach((l) => {
        if (l.dataset.starHost === host.id) l.textContent = value ? value + ' 星' : '未评价';
      });
    });
  }

  /* ------------------------------------------------ 开关 / 复制 */

  function initMisc() {
    document.addEventListener('click', (e) => {
      const sw = e.target.closest('.switch');
      if (sw) {
        sw.classList.toggle('is-on');
        toast(sw.classList.contains('is-on') ? '已开启' : '已关闭', { icon: 'check', duration: 1400 });
      }

      const cp = e.target.closest('[data-copy]');
      if (cp) {
        const text = cp.dataset.copy;
        const done = () => toast('已复制：' + text, { icon: 'copy', duration: 1600 });
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(done).catch(done);
        } else {
          done();
        }
      }
    });
  }

  /* ------------------------------------------------ 涟漪 */

  function initRipple() {
    document.addEventListener('pointerdown', (e) => {
      const btn = e.target.closest('.btn');
      if (!btn || btn.dataset.noRipple) return;
      const r = btn.getBoundingClientRect();
      const d = Math.max(r.width, r.height) * 1.1;
      const s = document.createElement('span');
      s.className = 'ripple';
      s.style.width = s.style.height = d + 'px';
      s.style.left = e.clientX - r.left - d / 2 + 'px';
      s.style.top = e.clientY - r.top - d / 2 + 'px';
      if (btn.classList.contains('btn--primary') || btn.classList.contains('btn--blue') ||
          btn.classList.contains('btn--coral') || btn.classList.contains('rec')) {
        s.style.background = 'rgba(255,255,255,.34)';
      }
      btn.appendChild(s);
      setTimeout(() => s.remove(), 660);
    });
  }

  /* ------------------------------------------------ 图表：雷达 */

  function radar(host, cfg) {
    const labels = cfg.labels;
    const values = cfg.values;
    const prev = cfg.prev;
    const max = cfg.max || 100;
    const W = 340, H = 300, cx = W / 2, cy = H / 2 + 4, R = 106;
    const n = labels.length;
    const pt = (i, v) => {
      const a = -Math.PI / 2 + (i / n) * Math.PI * 2;
      const r = (v / max) * R;
      return [cx + Math.cos(a) * r, cy + Math.sin(a) * r];
    };

    let rings = '';
    for (let g = 1; g <= 4; g++) {
      const pts = labels.map((_, i) => pt(i, (max * g) / 4).join(',')).join(' ');
      rings += `<polygon class="radar__grid${g === 4 ? ' radar__grid--outer' : ''}" points="${pts}"/>`;
    }

    let axes = '';
    labels.forEach((_, i) => {
      const [x, y] = pt(i, max);
      axes += `<line class="radar__axis" x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}"/>`;
    });

    const poly = values.map((v, i) => pt(i, v).join(',')).join(' ');
    const prevPoly = prev ? prev.map((v, i) => pt(i, v).join(',')).join(' ') : '';

    let dots = '';
    values.forEach((v, i) => {
      const [x, y] = pt(i, v);
      dots += `<circle class="radar__dot" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="3.6"/>`;
    });

    let texts = '';
    labels.forEach((l, i) => {
      const [x, y] = pt(i, max * 1.19);
      const anchor = x > cx + 6 ? 'start' : x < cx - 6 ? 'end' : 'middle';
      texts += `<text class="radar__label" x="${x.toFixed(1)}" y="${(y + 3).toFixed(1)}" text-anchor="${anchor}">${l}</text>`;
      const [vx, vy] = pt(i, values[i] * 0.62);
      texts += `<text class="radar__value" x="${vx.toFixed(1)}" y="${(vy + 3).toFixed(1)}" text-anchor="middle">${values[i]}</text>`;
    });

    host.innerHTML = `
      <svg class="radar" viewBox="0 0 ${W} ${H}" role="img" aria-label="五维能力雷达图">
        <defs>
          <radialGradient id="radarFill" cx="50%" cy="45%" r="60%">
            <stop offset="0" stop-color="#2aa79b" stop-opacity=".34"/>
            <stop offset="1" stop-color="#157f76" stop-opacity=".12"/>
          </radialGradient>
        </defs>
        ${rings}${axes}
        ${prevPoly ? `<polygon class="radar__shape--prev" points="${prevPoly}"/>` : ''}
        <polygon class="radar__shape" points="${poly}"/>
        ${dots}${texts}
      </svg>`;
  }

  /* ------------------------------------------------ 图表：折线 */

  function line(host, cfg) {
    const data = cfg.data;
    const labels = cfg.labels || [];
    const W = 480, H = 168, pad = 26;
    const max = Math.max.apply(null, data) * 1.12;
    const min = Math.min.apply(null, data) * 0.82;
    const x = (i) => pad + (i / (data.length - 1)) * (W - pad * 2);
    const y = (v) => H - pad - ((v - min) / (max - min || 1)) * (H - pad * 2);

    const pts = data.map((v, i) => [x(i), y(v)]);
    const d = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ');
    const area = d + ` L ${pts[pts.length - 1][0].toFixed(1)} ${H - pad} L ${pts[0][0].toFixed(1)} ${H - pad} Z`;

    let grid = '';
    for (let i = 0; i <= 3; i++) {
      const gy = pad + (i / 3) * (H - pad * 2);
      grid += `<line class="chart-axis" x1="${pad}" y1="${gy}" x2="${W - pad}" y2="${gy}"/>`;
    }

    let dots = '';
    pts.forEach((p, i) => {
      dots += `<circle class="chart-dot" cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="3.4" stroke="${cfg.color || '#157f76'}"/>`;
    });

    let lbls = '';
    labels.forEach((l, i) => {
      lbls += `<text class="chart-label" x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="middle">${l}</text>`;
    });

    host.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="进步曲线">
        <defs>
          <linearGradient id="areaFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stop-color="${cfg.color || '#157f76'}" stop-opacity=".26"/>
            <stop offset="1" stop-color="${cfg.color || '#157f76'}" stop-opacity="0"/>
          </linearGradient>
        </defs>
        ${grid}
        <path class="chart-area" d="${area}"/>
        <path class="chart-line" d="${d}" stroke="${cfg.color || '#157f76'}"
          pathLength="1" style="stroke-dasharray:1;stroke-dashoffset:1;transition:stroke-dashoffset 1.6s cubic-bezier(.22,1,.36,1)"/>
        ${dots}${lbls}
      </svg>`;

    const p = host.querySelector('.chart-line');
    requestAnimationFrame(() => { p.style.strokeDashoffset = '0'; });
  }

  /* ------------------------------------------------ 进度条列表 */

  function hbars(host, items, opts) {
    host.innerHTML = items
      .map(
        (it) => `<div class="hbar">
          <span class="hbar__label" title="${it.k}">${it.k}</span>
          <span class="hbar__track"><span class="hbar__fill" data-bar data-v="${it.v}"
            style="--c:${it.color || 'var(--teal)'};--delay:${(opts && opts.delay) || 0}"></span></span>
          <span class="hbar__val">${it.v}${it.unit || '%'}</span>
        </div>`
      )
      .join('');
    /* 异步渲染的进度条不会经过 motion.initBars，这里立即按真实数值填充 */
    requestAnimationFrame(function () {
      host.querySelectorAll('[data-bar]').forEach(function (el) {
        var v = Number(el.dataset.v || 0);
        el.style.width = Math.max(0, Math.min(100, v)) + '%';
      });
    });
  }

  /* ------------------------------------------------ 帮助弹窗（全局复用） */

  /* 教师端消息提醒：真实待办（待批阅录音 + 未发布课程） */
  function openMessages() {
    showModal({
      title: '消息提醒',
      sub: 'MESSAGES',
      icon: 'bell',
      body: '<div class="list"><div class="list__row"><div class="list__main">' +
        '<div class="t-s t-dim">正在加载…</div></div></div></div>',
      actions: [{ label: '去批阅', kind: 'blue' }, { label: '稍后处理', kind: 'ghost' }]
    });
    const tone = { coral: 'coral', gold: 'gold', violet: 'violet', blue: 'blue' };
    fetch('/api/teacher/notifications', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (res) {
        const box = document.querySelector('#modal-inner .modal__body .list');
        if (!box) return;
        const items = (res && res.items) || [];
        if (!items.length) {
          box.innerHTML = '<div class="list__row"><div class="list__main">' +
            '<div class="t-s t-dim">暂无新的待办：学生提交录音、课程待发布时会出现在这里。</div>' +
            '</div></div>';
          return;
        }
        box.innerHTML = items.map(function (it) {
          return '<a class="list__row" href="' + (it.href || '#') + '" style="text-decoration:none;color:inherit">' +
            '<div class="avatar avatar--' + (tone[it.tone] || 'blue') + ' avatar--s">' + (it.avatar || '·') + '</div>' +
            '<div class="list__main"><div class="t-s t-bold">' + it.title + '</div>' +
            '<div class="t-xs t-faint">' + (it.sub || '') + '</div></div></a>';
        }).join('');
        const dot = document.getElementById('msgDot');
        if (dot) dot.hidden = true;
      })
      .catch(function () {
        const box = document.querySelector('#modal-inner .modal__body .list');
        if (box) {
          box.innerHTML = '<div class="list__row"><div class="list__main">' +
            '<div class="t-s t-dim">消息加载失败，请刷新后重试。</div></div></div>';
        }
      });
  }

  function helpModal() {
    showModal({
      title: '使用说明',
      sub: 'HƯỚNG DẪN SỬ DỤNG · 中文 / Tiếng Việt',
      icon: 'help',
      size: 'wide',
      body: `
        <div class="grid grid--2" style="gap:14px">
          <div class="card" style="padding:14px">
            <div class="t-xs t-faint ls-wide" style="margin-bottom:8px">听 / NGHE</div>
            <ul class="stack-xs t-s t-dim" style="line-height:1.9">
              <li>· 所有练习先给音频，文本默认折叠</li>
              <li>· 顶部可调「慢速」与「循环」</li>
              <li>· 点击波形可跳到对应位置</li>
              <li>· Các bài tập ưu tiên nghe trước, văn bản thu gọn</li>
            </ul>
          </div>
          <div class="card" style="padding:14px">
            <div class="t-xs t-faint ls-wide" style="margin-bottom:8px">说 / NÓI</div>
            <ul class="stack-xs t-s t-dim" style="line-height:1.9">
              <li>· 按住录音按钮开始，松开结束</li>
              <li>· 首次使用需允许麦克风权限</li>
              <li>· 录音仅用于课堂练习</li>
              <li>· Giữ nút để ghi âm, thả ra để kết thúc</li>
            </ul>
          </div>
          <div class="card" style="padding:14px">
            <div class="t-xs t-faint ls-wide" style="margin-bottom:8px">选节 / CHỌN MỤC</div>
            <ul class="stack-xs t-s t-dim" style="line-height:1.9">
              <li>· 六个任务无先后限制，任意进入</li>
              <li>· 状态只有「未练习 / 已完成」</li>
              <li>· 达标后会发放积分与徽章</li>
              <li>· Không có thứ tự bắt buộc giữa các mục</li>
            </ul>
          </div>
          <div class="card" style="padding:14px">
            <div class="t-xs t-faint ls-wide" style="margin-bottom:8px">积分 / ĐIỂM</div>
            <ul class="stack-xs t-s t-dim" style="line-height:1.9">
              <li>· 听辨答对 +10，组句拼对 +15</li>
              <li>· 完成录音 +15，整节达标 +30</li>
              <li>· 连击加成，答错清零</li>
              <li>· Điểm và huy hiệu chỉ áp dụng cho học viên</li>
            </ul>
          </div>
        </div>`,
      actions: [{ label: '开始练习', kind: 'primary' }]
    });
  }

  /* ------------------------------------------------ 初始化 */

  function init() {
    APP.$$('.audio').forEach(initAudio);
    APP.$$('.rec').forEach(initRec);
    APP.$$('.tabs').forEach(initTabs);
    initFolds();
    initChips();
    initOptions();
    initFlips();
    initBuilders();
    initStars();
    initMisc();
    initRipple();

    /* 页面跳转 / 切任务 / 切到后台时停止所有音频与录音，避免多个同时播放 */
    window.addEventListener('pagehide', function () { stopAllAudio(); stopAllRec(); });
    window.addEventListener('beforeunload', function () { stopAllAudio(); stopAllRec(); });
    document.addEventListener('tab:change', function () { stopAllAudio(); });
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) { stopAllAudio(); stopAllRec(); }
    });

    document.addEventListener('click', (e) => {
      const t = e.target.closest('[data-modal]');
      if (!t) return;
      e.preventDefault();
      const id = t.dataset.modal;
      if (id === 'help') helpModal();
      else if (id === 'messages') openMessages();
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') { closeModal(); closeDrawer(); }
    });
  }

  /* 对外：让页面在“提交任务”时主动上传某段录音 */
  function uploadRecording(el) {
    if (el && typeof el._upload === 'function') return el._upload();
    return Promise.resolve({ skipped: true });
  }

  return {
    init, toast, showModal, closeModal, showDrawer, closeDrawer, confirm,
    helpModal, initAudio, initRec, initTabs, fmtTime, uploadRecording,
    radar, line, hbars,
    speak, stopAudio: stopAllAudio
  };
})();

/* ==========================================================================
   boot —— 页面统一启动流程：外壳 → 页面渲染 → 交互 → 动效
   ========================================================================== */
APP.boot = function (render) {
  function run() {
    const ctx = APP.shell();
    try {
      if (typeof render === 'function') render(ctx);
    } catch (err) {
      console.error('[page render]', err);
    }
    APP.ui.init();
    APP.motion.init();
    if (APP.i18n) APP.i18n.init();
    document.dispatchEvent(new CustomEvent('app:ready', { detail: ctx }));

    /* 调试：?debug=1 时把溢出的元素写进 DOM，便于自查移动端布局 */
    if (/[?&]debug=1/.test(location.search)) {
      setTimeout(function () {
        const vw = window.innerWidth;
        const wide = [];
        document.querySelectorAll('*').forEach(function (el) {
          const r = el.getBoundingClientRect();
          if (r.width > 0 && r.right > vw + 1) {
            wide.push((el.tagName.toLowerCase() + '.' + (el.className || '')).slice(0, 60) +
              ' right=' + Math.round(r.right) + ' w=' + Math.round(r.width));
          }
        });
        const tr = document.querySelector('.lane__track');
        const trc = tr ? getComputedStyle(tr).gridAutoColumns + ' | w=' + Math.round(tr.getBoundingClientRect().width) + ' | first=' + Math.round((tr.firstElementChild||{getBoundingClientRect:()=>({width:0})}).getBoundingClientRect().width) : 'none';
        wide.unshift('TRACK ' + trc);
        const ab = document.querySelector('.actionbar');
        const abr = ab ? ab.getBoundingClientRect() : null;
        const sbr = document.querySelector('.sidebar').getBoundingClientRect();
        wide.unshift('ACTIONBAR ' + (abr ? ('top=' + Math.round(abr.top) + ' h=' + Math.round(abr.height) + ' disp=' + getComputedStyle(ab).display + ' pos=' + getComputedStyle(ab).position + ' z=' + getComputedStyle(ab).zIndex) : 'MISSING') + ' | SIDEBAR top=' + Math.round(sbr.top) + ' h=' + Math.round(sbr.height));
        const pre = document.createElement('pre');
        pre.id = 'dbg';
        pre.style.cssText = 'position:fixed;left:0;top:0;right:0;z-index:99999;max-height:60vh;overflow:auto;margin:0;padding:6px;background:#000;color:#0f0;font:11px/1.35 monospace;white-space:pre-wrap';
        pre.textContent = 'VW=' + vw + ' SCROLLW=' + document.documentElement.scrollWidth +
          '\n' + wide.slice(0, 24).join('\n');
        document.body.appendChild(pre);
      }, 500);
    }
  }

  /* 第二阶段：受保护页面先校验真实登录状态与角色 */
  document.addEventListener('DOMContentLoaded', function () {
    var need = (window.APP && APP.auth && APP.auth.guardRole) ? APP.auth.guardRole() : null;
    if (!need) { run(); return; }
    document.documentElement.style.visibility = 'hidden';
    APP.auth.ensure(need).then(function () {
      /* 学生课程以后端授权结果为准；请求失败时停止渲染，绝不回退静态课程。 */
      if (need === 'student' && APP.api && APP.api.loadStudentCourses) {
        return APP.api.loadStudentCourses();
      }
    }).then(function () {
      document.documentElement.style.visibility = '';
      run();
    }).catch(function (err) {
      if (err && err.status === 401) return; /* 已跳转登录页 */
      document.documentElement.style.visibility = '';
      var d = document.createElement('div');
      d.style.cssText = 'position:fixed;inset:0;display:flex;align-items:center;justify-content:center;padding:24px;font:15px/1.7 system-ui;color:#134e4a;background:#f0f7f5;text-align:center;z-index:99999';
      d.innerHTML = '<div><b>暂时无法连接服务器</b><br>请确认已通过“启动网站.bat”启动网站，然后刷新页面重试。</div>';
      document.body.appendChild(d);
    });
  });
};
