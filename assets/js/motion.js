/* ==========================================================================
   motion.js —— 滚动入场 / 3D 倾斜 / 磁吸 / 视差 / 数字滚动 / 泳道拖拽 / 彩带
   ========================================================================== */

window.APP = window.APP || {};

APP.motion = (function () {
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fine = window.matchMedia('(hover: hover) and (pointer: fine)').matches;

  /* ------------------------------------------------ 滚动入场 */

  function initReveal() {
    const els = APP.$$('[data-reveal]');
    if (!els.length) return;

    els.forEach((el, i) => {
      el.classList.add('reveal');
      const kind = el.dataset.reveal;
      if (kind && kind !== 'up') el.classList.add('reveal--' + kind);
      if (!el.style.getPropertyValue('--d')) {
        const group = el.dataset.revealGroup;
        const idx = group ? Number(el.dataset.revealIndex || 0) : 0;
        el.style.setProperty('--d', (idx * 0.07).toFixed(2) + 's');
      }
    });

    if (reduce || !('IntersectionObserver' in window)) {
      els.forEach((el) => el.classList.add('is-in'));
      return;
    }

    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            e.target.classList.add('is-in');
            io.unobserve(e.target);
          }
        });
      },
      { threshold: 0.08, rootMargin: '0px 0px -6% 0px' }
    );
    els.forEach((el) => io.observe(el));
  }

  /* 同组交错：给 [data-reveal-group] 的子项编序号 */
  function initGroups() {
    APP.$$('[data-reveal-group]').forEach((host) => {
      Array.from(host.children).forEach((child, i) => {
        if (!child.hasAttribute('data-reveal')) child.setAttribute('data-reveal', 'up');
        child.dataset.revealGroup = host.dataset.revealGroup || 'g';
        child.dataset.revealIndex = i;
      });
    });
  }

  /* ------------------------------------------------ 3D 倾斜 */

  function initTilt() {
    if (!fine || reduce) return;
    APP.$$('[data-tilt]').forEach((el) => {
      const max = Number(el.dataset.tilt) || 5;
      const glare = el.querySelector('.tilt__glare');

      el.addEventListener('pointerenter', () => el.classList.add('is-tracking'));
      el.addEventListener('pointermove', (e) => {
        const r = el.getBoundingClientRect();
        const px = (e.clientX - r.left) / r.width;
        const py = (e.clientY - r.top) / r.height;
        const rx = (0.5 - py) * max * 2;
        const ry = (px - 0.5) * max * 2;
        el.style.setProperty('--rx', rx.toFixed(2) + 'deg');
        el.style.setProperty('--ry', ry.toFixed(2) + 'deg');
        el.style.setProperty('--sc', el.dataset.tiltScale || '1.012');
        el.style.setProperty('--mx', (px * 100).toFixed(1) + '%');
        el.style.setProperty('--my', (py * 100).toFixed(1) + '%');
        if (glare) {
          glare.style.setProperty('--mx', (px * 100).toFixed(1) + '%');
          glare.style.setProperty('--my', (py * 100).toFixed(1) + '%');
        }
      });
      el.addEventListener('pointerleave', () => {
        el.classList.remove('is-tracking');
        el.style.setProperty('--rx', '0deg');
        el.style.setProperty('--ry', '0deg');
        el.style.setProperty('--sc', '1');
      });
    });
  }

  /* ------------------------------------------------ 磁吸 */

  function initMagnet() {
    if (!fine || reduce) return;
    APP.$$('[data-magnet]').forEach((el) => {
      const strength = Number(el.dataset.magnet) || 5;
      el.classList.add('magnet');
      el.addEventListener('pointerenter', () => el.classList.add('is-tracking'));
      el.addEventListener('pointermove', (e) => {
        const r = el.getBoundingClientRect();
        const dx = ((e.clientX - r.left) / r.width - 0.5) * strength * 2;
        const dy = ((e.clientY - r.top) / r.height - 0.5) * strength * 2;
        el.style.transform = `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px)`;
      });
      el.addEventListener('pointerleave', () => {
        el.classList.remove('is-tracking');
        el.style.transform = '';
      });
    });
  }

  /* ------------------------------------------------ 背景视差 */

  function initParallax() {
    const img = APP.$('.bg__img');
    if (!img || reduce || !fine) return;
    let raf = null;
    let tx = 0, ty = 0;

    window.addEventListener('pointermove', (e) => {
      tx = (e.clientX / window.innerWidth - 0.5) * -22;
      ty = (e.clientY / window.innerHeight - 0.5) * -16;
      if (raf) return;
      raf = requestAnimationFrame(() => {
        img.style.setProperty('--bgx', tx.toFixed(1) + 'px');
        img.style.setProperty('--bgy', ty.toFixed(1) + 'px');
        raf = null;
      });
    }, { passive: true });
  }

  /* ------------------------------------------------ 数字滚动 */

  function animateCount(el) {
    const target = Number(el.dataset.count);
    const dur = Number(el.dataset.countDur) || 1300;
    const dec = Number(el.dataset.countDec || 0);
    const suffix = el.dataset.countSuffix || '';
    const start = performance.now();

    function tick(now) {
      const p = Math.min(1, (now - start) / dur);
      const e = 1 - Math.pow(1 - p, 3);
      const v = target * e;
      el.textContent = (dec ? v.toFixed(dec) : Math.round(v).toLocaleString('zh-CN')) + suffix;
      if (p < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  function initCounters() {
    const els = APP.$$('[data-count]');
    if (!els.length) return;
    if (reduce || !('IntersectionObserver' in window)) {
      els.forEach((el) => {
        el.textContent = el.dataset.count + (el.dataset.countSuffix || '');
      });
      return;
    }
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (e.isIntersecting) {
          animateCount(e.target);
          io.unobserve(e.target);
        }
      });
    }, { threshold: 0.4 });
    els.forEach((el) => io.observe(el));
  }

  /* ------------------------------------------------ 进度条 / 环形 */

  function initBars() {
    const run = (el) => {
      const v = Number(el.dataset.v || 0);
      el.style.width = Math.max(0, Math.min(100, v)) + '%';
    };
    const bars = APP.$$('[data-bar]');
    if (!bars.length) return;

    if (!('IntersectionObserver' in window)) {
      bars.forEach(run);
      return;
    }
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (e.isIntersecting) {
          setTimeout(() => run(e.target), Number(e.target.dataset.barDelay || 80));
          io.unobserve(e.target);
        }
      });
    }, { threshold: 0.2 });
    bars.forEach((el) => io.observe(el));
  }

  function initRings() {
    const rings = APP.$$('[data-ring]');
    rings.forEach((el) => {
      const v = Number(el.dataset.ring) || 0;
      const circle = el.querySelector('.ring__val');
      if (!circle) return;
      const r = circle.r.baseVal.value;
      const c = 2 * Math.PI * r;
      circle.style.strokeDasharray = c;
      circle.style.strokeDashoffset = c;
      const go = () => {
        circle.style.strokeDashoffset = c * (1 - Math.min(100, Math.max(0, v)) / 100);
      };
      if ('IntersectionObserver' in window) {
        const io = new IntersectionObserver((es) => {
          es.forEach((e) => {
            if (e.isIntersecting) { setTimeout(go, 120); io.unobserve(e.target); }
          });
        }, { threshold: 0.3 });
        io.observe(el);
      } else go();
    });
  }

  /* ------------------------------------------------ 泳道 */

  function initLanes() {
    APP.$$('.lane').forEach((lane) => {
      const body = lane.querySelector('.lane__body');
      const track = lane.querySelector('.lane__track');
      if (!body || !track) return;

      /* 箭头 */
      if (!lane.classList.contains('lane--fill') && !body.querySelector('.lane__nav')) {
        const nav = document.createElement('div');
        nav.className = 'lane__nav';
        nav.innerHTML = `
          <button class="lane__btn" data-lane="prev" aria-label="向左">${APP.icon('chevronLeft', 14)}</button>
          <button class="lane__btn" data-lane="next" aria-label="向右">${APP.icon('chevronRight', 14)}</button>`;
        body.appendChild(nav);

        const prev = nav.querySelector('[data-lane="prev"]');
        const next = nav.querySelector('[data-lane="next"]');
        const step = () => Math.min(track.clientWidth * 0.8, 620);

        prev.addEventListener('click', () => track.scrollBy({ left: -step(), behavior: 'smooth' }));
        next.addEventListener('click', () => track.scrollBy({ left: step(), behavior: 'smooth' }));

        const sync = () => {
          const max = track.scrollWidth - track.clientWidth - 2;
          const noScroll = track.scrollWidth <= track.clientWidth + 2;
          prev.disabled = track.scrollLeft <= 2;
          next.disabled = noScroll || track.scrollLeft >= max;
          lane.classList.toggle('is-end', noScroll || track.scrollLeft >= max);
        };
        track.addEventListener('scroll', sync, { passive: true });
        window.addEventListener('resize', sync);
        setTimeout(sync, 60);
      }

      /* 拖拽滑动 */
      if (!fine) return;
      let down = false, moved = false, sx = 0, sl = 0;

      track.addEventListener('pointerdown', (e) => {
        if (e.button !== 0) return;
        down = true; moved = false;
        sx = e.clientX; sl = track.scrollLeft;
      });
      track.addEventListener('pointermove', (e) => {
        if (!down) return;
        const dx = e.clientX - sx;
        if (!moved && Math.abs(dx) > 6) {
          moved = true;
          track.classList.add('is-dragging');
        }
        if (moved) {
          track.scrollLeft = sl - dx;
          e.preventDefault();
        }
      });
      const end = () => {
        if (moved) setTimeout(() => track.classList.remove('is-dragging'), 0);
        down = false;
      };
      track.addEventListener('pointerup', end);
      track.addEventListener('pointerleave', end);
      track.addEventListener('pointercancel', end);

      /* 拖拽后抑制点击 */
      track.addEventListener('click', (e) => {
        if (moved) { e.preventDefault(); e.stopPropagation(); moved = false; }
      }, true);
    });
  }

  /* ------------------------------------------------ 彩带 */

  let canvas, ctx, parts = [], rafId = null;

  function ensureCanvas() {
    if (canvas) return;
    canvas = document.createElement('canvas');
    canvas.id = 'confetti';
    document.body.appendChild(canvas);
    ctx = canvas.getContext('2d');
    resize();
    window.addEventListener('resize', resize);
  }
  function resize() {
    if (!canvas) return;
    const d = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = window.innerWidth * d;
    canvas.height = window.innerHeight * d;
    canvas.style.width = window.innerWidth + 'px';
    canvas.style.height = window.innerHeight + 'px';
    ctx.setTransform(d, 0, 0, d, 0, 0);
  }

  const COLORS = ['#157f76', '#4aada1', '#c9a05c', '#d8654a', '#7367b8', '#8fd8cd'];

  function confetti(n) {
    if (reduce) return;
    ensureCanvas();
    const count = n || 90;
    for (let i = 0; i < count; i++) {
      parts.push({
        x: window.innerWidth * (0.3 + Math.random() * 0.4),
        y: window.innerHeight * 0.42 + Math.random() * 40,
        vx: (Math.random() - 0.5) * 9,
        vy: -6 - Math.random() * 8,
        w: 4 + Math.random() * 5,
        h: 6 + Math.random() * 7,
        rot: Math.random() * Math.PI,
        vr: (Math.random() - 0.5) * 0.28,
        c: COLORS[(Math.random() * COLORS.length) | 0],
        life: 1
      });
    }
    if (!rafId) loop();
  }

  function loop() {
    ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);
    parts.forEach((p) => {
      p.vy += 0.24;
      p.vx *= 0.995;
      p.x += p.vx;
      p.y += p.vy;
      p.rot += p.vr;
      p.life -= 0.006;
      ctx.save();
      ctx.globalAlpha = Math.max(0, p.life);
      ctx.translate(p.x, p.y);
      ctx.rotate(p.rot);
      ctx.fillStyle = p.c;
      ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
      ctx.restore();
    });
    parts = parts.filter((p) => p.life > 0 && p.y < window.innerHeight + 60);
    if (parts.length) {
      rafId = requestAnimationFrame(loop);
    } else {
      ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);
      rafId = null;
    }
  }

  /* ------------------------------------------------ 顶部进度条 */

  let topline;
  function busy(on) {
    if (!topline) {
      topline = document.createElement('div');
      topline.className = 'topline';
      document.body.appendChild(topline);
    }
    requestAnimationFrame(() => {
      if (on) {
        topline.classList.remove('is-busy');
        void topline.offsetWidth;
        topline.classList.add('is-busy');
      } else {
        topline.style.transform = 'scaleX(1)';
        setTimeout(() => {
          topline.classList.remove('is-busy');
          topline.style.transform = '';
        }, 260);
      }
    });
  }

  /* ------------------------------------------------ 打字机（用于大字标题） */

  function splitText(el, delay) {
    if (reduce) return;
    const text = el.textContent;
    el.textContent = '';
    el.classList.add('split');
    Array.from(text).forEach((ch, i) => {
      const s = document.createElement('span');
      s.textContent = ch === ' ' ? '\u00A0' : ch;
      s.style.setProperty('--d', ((delay || 0) + i * 0.045).toFixed(2) + 's');
      el.appendChild(s);
    });
  }

  /* ------------------------------------------------ 入口 */

  function init() {
    initGroups();
    initReveal();
    initTilt();
    initMagnet();
    initParallax();
    initCounters();
    initBars();
    initRings();
    initLanes();
  }

  return { init, confetti, busy, splitText, animateCount, reduce, fine };
})();
