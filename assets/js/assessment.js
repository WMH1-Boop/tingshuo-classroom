/* 第七阶段：学习测评页接入真实学习报告（GET /api/student/report） */
APP.boot(function () {
  var TITLES = {
    voice: '语音', hanzi: '汉字', words: '词语', sentence: '句子', passage: '篇章', social: '交际'
  };
  var course = null;
  var questions = [];
  var report = null;

  function setText(id, text) {
    var el = document.getElementById(id);
    if (el) el.textContent = text;
  }

  function clamp(v) {
    return Math.max(0, Math.min(100, Number(v) || 0));
  }

  function fmtDate(iso) {
    if (!iso) return '';
    var d = new Date(iso);
    return isNaN(d.getTime()) ? '' : d.toLocaleDateString('zh-CN');
  }

  function esc(text) {
    return String(text == null ? '' : text)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  /* 听力题才放音频：优先真实音频，其次朗读「听力材料」（不朗读选项，避免泄露答案） */
  function audioHtml(q) {
    if (q.audio_url) {
      return '<button type="button" class="btn btn--sm" data-audio="' + esc(q.audio_url) +
        '" style="margin:2px 0 8px">▶ 播放本题音频</button>';
    }
    if (q.needs_audio && q.read_text) {
      return '<button type="button" class="btn btn--sm btn--quiet" data-speak="' +
        esc(q.read_text) + '" style="margin:2px 0 8px">🔊 播放听力材料</button>';
    }
    return '';
  }

  function optionHtml(q, idx) {
    var opts = (q.options || []).map(function (o) {
      var key = o.key || o.hz || o.text || o.w || o.tone || '';
      var main = o.text || o.hz || o.w || o.key || key;
      var extras = [];
      if (o.hz && o.hz !== main && o.hz !== o.text) extras.push(o.hz);
      if (o.py && o.py !== main) extras.push(o.py);
      if (o.tone) extras.push(o.tone);
      if (o.air) extras.push(o.air);
      var extra = extras.length
        ? ' <span class="t-xs t-faint">' + esc(extras.join(' · ')) + '</span>' : '';
      return '<button type="button" class="chip" data-static="1" data-opt="' + esc(key) + '">' + esc(main) + extra + '</button>';
    }).join('');
    var hint = q.vi_hint
      ? '<div class="t-xs t-faint" style="margin:2px 0 8px">' + esc(q.vi_hint) + '</div>' : '';
    var note = q.needs_audio && !q.audio_url && !q.read_text
      ? '<div class="t-xs" style="margin:2px 0 8px;color:var(--coral)">本题听力材料缺失，请按文字提示作答</div>' : '';
    var audio = audioHtml(q);
    return '<div class="quiz-q" data-q="' + idx + '" style="margin-bottom:16px">' +
      '<div class="t-s t-bold" style="margin-bottom:6px">' + (idx + 1) + '. ' +
      esc(q.prompt || (q.task_key + '/' + q.question_key)) +
      (q.type === 'multi' ? ' <span class="pill pill--teal" style="height:18px;font-size:10px">多选</span>' : '') +
      '</div>' + hint + note + audio +
      '<div class="row row--wrap" style="gap:8px">' + opts + '</div></div>';
  }

  var quizAudio = null;

  function playQuestionAudio(btn) {
    var url = btn.dataset.audio;
    if (!url) return;
    if (quizAudio) {
      quizAudio.pause();
      quizAudio = null;
    }
    document.querySelectorAll('[data-audio].is-on').forEach(function (b) {
      b.classList.remove('is-on');
      b.textContent = '▶ 播放本题音频';
    });
    quizAudio = new Audio(url);
    btn.classList.add('is-on');
    btn.textContent = '播放中…';
    quizAudio.onended = function () {
      btn.classList.remove('is-on');
      btn.textContent = '▶ 播放本题音频';
      quizAudio = null;
    };
    quizAudio.onerror = function () {
      btn.classList.remove('is-on');
      btn.textContent = '▶ 播放本题音频';
      APP.ui.toast('音频播放失败，请检查文件格式', { icon: 'info' });
    };
    quizAudio.play().catch(function () {
      btn.classList.remove('is-on');
      btn.textContent = '▶ 播放本题音频';
      APP.ui.toast('浏览器阻止了自动播放，请再点一次', { icon: 'info' });
    });
  }

  function updateQuizMeta() {
    var meta = document.getElementById('quizMeta');
    if (!meta) return;
    var boxes = document.querySelectorAll('#quizBox .quiz-q');
    var done = 0;
    boxes.forEach(function (qbox) {
      if (qbox.querySelector('[data-opt].is-on')) done += 1;
    });
    meta.textContent = '已答 ' + done + ' / ' + boxes.length + ' 题 · 多选题可选多个选项';
  }

  function submitQuiz(btn) {
    var answers = [];
    var boxes = document.querySelectorAll('#quizBox .quiz-q');
    var unanswered = 0;
    var firstMissing = null;
    boxes.forEach(function (qbox) {
      var picked = Array.prototype.map.call(
        qbox.querySelectorAll('[data-opt].is-on'),
        function (c) { return c.dataset.opt; }
      );
      if (!picked.length) {
        unanswered += 1;
        if (!firstMissing) firstMissing = qbox;
        return;
      }
      var q = questions[Number(qbox.dataset.q)];
      answers.push({ task_key: q.task_key, question_key: q.question_key, answer: picked });
    });
    if (unanswered > 0) {
      APP.ui.toast('还有 ' + unanswered + ' 题未作答，请完成全部 ' + boxes.length + ' 题后再提交', { icon: 'info' });
      if (firstMissing && firstMissing.scrollIntoView) {
        firstMissing.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
      return;
    }
    if (btn) {
      btn.disabled = true;
      btn.textContent = '提交中…';
    }
    APP.api.submitQuiz(course.id, answers).then(function (res) {
      APP.learning.toastReward(res);
      APP.ui.showModal({
        title: '小测成绩 ' + res.score + ' 分',
        sub: '答对 ' + res.correct + ' / ' + res.total + ' 题 · 已保存真实答题记录',
        icon: 'chart',
        body: '<div class="bar" style="margin:10px 0"><div class="bar__fill" style="width:' + res.score + '%"></div></div>' +
          '<p class="t-s t-dim" style="line-height:1.8">本次成绩已写入你的个人学习档案，刷新本页即可看到最新报告。</p>',
        actions: [{ label: '查看报告', kind: 'primary', onClick: function () { location.reload(); } }]
      });
    }).catch(function (err) {
      if (btn) {
        btn.disabled = false;
        btn.textContent = '提交小测';
      }
      APP.ui.toast(err.message || '小测提交失败', { icon: 'info' });
    });
  }

  /* 事件委托：弹窗内容会被 showModal 重新渲染，绑在容器上容易失效 */
  var quizBound = false;
  function bindQuiz() {
    if (quizBound) return;
    quizBound = true;
    document.addEventListener('click', function (e) {
      var target = e.target;
      if (!target || !target.closest) return;
      var audioBtn = target.closest('#quizBox [data-audio]');
      if (audioBtn) {
        playQuestionAudio(audioBtn);
        return;
      }
      var speakBtn = target.closest('#quizBox [data-speak]');
      if (speakBtn) {
        if (APP.ui && APP.ui.speak) APP.ui.speak(speakBtn.dataset.speak || '');
        return;
      }
      var chip = target.closest('#quizBox [data-opt]');
      if (!chip) return;
      var qbox = chip.closest('.quiz-q');
      var q = questions[Number(qbox.dataset.q)];
      if (q && q.type === 'multi') {
        chip.classList.toggle('is-on');
      } else {
        var wasOn = chip.classList.contains('is-on');
        qbox.querySelectorAll('[data-opt]').forEach(function (c) { c.classList.remove('is-on'); });
        if (!wasOn) chip.classList.add('is-on');
      }
      updateQuizMeta();
    });
  }

  function openQuiz() {
    if (!questions.length) {
      APP.ui.toast('本课程暂无可用的小测客观题', { icon: 'info' });
      return;
    }
    if (quizAudio) {
      quizAudio.pause();
      quizAudio = null;
    }
    APP.ui.showModal({
      title: (course ? course.name : '课程') + ' · 单元小测',
      sub: '共 ' + questions.length + ' 道客观题 · 提交后由后端判分',
      icon: 'flag',
      size: 'wide',
      body: '<div id="quizMeta" class="t-xs t-faint" style="margin-bottom:10px">已答 0 / ' +
        questions.length + ' 题 · 多选题可选多个选项</div>' +
        '<div id="quizBox">' + questions.map(optionHtml).join('') + '</div>',
      actions: [
        { label: '关闭', kind: 'ghost' },
        { label: '提交小测', kind: 'primary', onClick: function (btn) { submitQuiz(btn); return false; } }
      ]
    });
    updateQuizMeta();
  }

  /* 六项任务：浅色为前值，实色为当前值，右侧显示百分比与变化 */
  function renderDims(dims) {
    var host = document.getElementById('dimBars');
    if (!host) return;
    host.innerHTML = (dims || []).map(function (d) {
      var delta = Number(d.delta) || 0;
      var deltaText = delta > 0 ? '+' + delta : (delta < 0 ? String(delta) : '持平');
      var deltaColor = delta < 0 ? 'var(--coral)' : (delta > 0 ? 'var(--teal)' : 'var(--ink-3)');
      return '<div class="row" style="gap:10px">' +
        '<span class="t-s" style="width:34px;color:var(--ink-2)">' + (TITLES[d.key] || d.title) + '</span>' +
        '<div style="flex:1;min-width:0">' +
          '<div class="bar bar--thin" style="background:rgba(15,26,38,.05)">' +
            '<div class="bar__fill" style="width:' + clamp(d.prev_accuracy) + '%;background:rgba(15,26,38,.16)"></div>' +
          '</div>' +
          '<div class="bar bar--thin" style="margin-top:3px">' +
            '<div class="bar__fill" style="width:' + clamp(d.accuracy) + '%"></div>' +
          '</div>' +
        '</div>' +
        '<span class="t-xs t-num" style="width:34px;text-align:right">' + d.accuracy + '%</span>' +
        '<span class="t-xs t-num" style="width:34px;text-align:right;color:' + deltaColor + '">' + deltaText + '</span>' +
      '</div>';
    }).join('');
  }

  function renderTrend(data) {
    var host = document.getElementById('trend');
    if (!host) return;
    var trend = (data && data.trend) || [];
    if (trend.length < 2) {
      host.innerHTML = '<div class="t-s t-faint" style="padding:18px 0">完成更多次小测后生成曲线</div>';
      return;
    }
    APP.ui.line(host, {
      data: trend,
      labels: (data && data.trendLabels) || [],
      color: '#157f76'
    });
  }

  function renderWrongs(wrongs) {
    var host = document.getElementById('wrongList');
    if (!host) return;
    var list = wrongs || [];
    host.innerHTML = list.length ? list.map(function (w) {
      var your = (w.your || []).join('/') || '未作答';
      return '<div class="wrong-item">' +
        '<span class="pill pill--coral" style="height:20px;font-size:10.5px">' + (w.title || TITLES[w.task_key] || w.task_key) + '</span>' +
        '<span class="wrong-item__q truncate" title="' + esc(w.prompt || '') + ' · 你的答案 ' + esc(your) + '">' +
          (w.prompt || '') + ' · 你的答案 ' + your + '</span>' +
        '<span class="t-xs t-faint t-nowrap">' + fmtDate(w.at) + '</span></div>';
    }).join('') : '<div class="t-s t-faint" style="padding:10px 0">暂无错题记录</div>';

    var panel = host.closest('.panel');
    var pill = panel ? panel.querySelector('.panel__head .pill') : null;
    if (pill) pill.textContent = list.length + ' 题';
  }

  function renderAdvice(advice) {
    var host = document.getElementById('advice');
    if (!host) return;
    var list = advice || [];
    host.innerHTML = list.length ? list.map(function (text, i) {
      return '<div class="edit-row" style="align-items:flex-start"><span class="task-no" style="width:22px;height:22px;border-radius:7px;flex:none">' +
        (i + 1) + '</span><span class="edit-row__text t-s t-dim" style="line-height:1.75">' + text + '</span></div>';
    }).join('') : '<div class="t-s t-faint" style="padding:10px 0">暂无学习建议</div>';

    var panel = host.closest('.panel');
    var pill = panel ? panel.querySelector('.panel__head .pill') : null;
    if (pill) pill.textContent = list.length + ' 条';
  }

  function renderScore(stats) {
    var score = stats && stats.latest_score !== null && stats.latest_score !== undefined
      ? stats.latest_score : null;
    var big = document.querySelector('.score-big span');
    if (big) {
      if (score === null) {
        big.removeAttribute('data-count');
        big.textContent = '—';
      } else {
        var num = String(Math.round(score));
        big.dataset.count = num;
        big.textContent = num;
        setTimeout(function () {
          big.removeAttribute('data-count');
          big.textContent = num;
        }, 1600);
      }
    }
    var sub = document.querySelector('.score-big small');
    if (sub) sub.textContent = '分';
    var lastWrap = document.querySelector('.quiz-card .t-num.t-2xl');
    if (lastWrap) {
      lastWrap.innerHTML = (score === null ? '—' : Math.round(score)) + '<span class="t-s t-faint">/100</span>';
    }
    var update = document.querySelector('.quiz-card .t-xs.t-teal');
    if (update) update.textContent = score === null ? '暂无小测记录' : '最近一次真实小测';
  }

  function renderCompare(data) {
    var el = document.getElementById('scoreCompare');
    if (!el) return;
    var trend = (data && data.trend) || [];
    if (trend.length >= 2) {
      var last = trend[trend.length - 1];
      var prev = trend[trend.length - 2];
      var delta = Math.round((last - prev) * 10) / 10;
      el.textContent = '上次 ' + prev + ' 分 → 本次 ' + last + ' 分（' +
        (delta > 0 ? '+' : '') + delta + '）';
    } else if (trend.length === 1) {
      el.textContent = '已完成 1 次小测（' + trend[0] + ' 分），再测一次即可看到前后对比。';
    } else {
      el.textContent = '暂无历史对比数据，完成小测后由后端生成。';
    }
  }

  function renderReport(data) {
    report = data;
    renderDims(data.dims);
    renderTrend(data);
    renderWrongs(data.wrongs);
    renderAdvice(data.advice);
    renderScore(data.stats);
    renderCompare(data);
  }

  APP.api.loadStudentCourses().then(function (list) {
    var qid = new URLSearchParams(location.search).get('id') || APP.progress.current();
    course = (list || []).filter(function (c) { return c.id === qid; })[0] || (list || [])[0];
    if (!course) {
      setText('quizCourse', '暂无课程');
      return;
    }
    APP.course.setCurrent(course.id);
    setText('quizCourse', course.name);
    document.title = course.name + ' · 学习测评 · 听说课堂';
    APP.api.loadStudentReport(course.id).then(renderReport).catch(function (err) {
      APP.ui.toast((err && err.message) || '学习报告读取失败', { icon: 'info' });
    });
    APP.learning.startHeartbeat(course.id);
    APP.learning.refreshTopbar();
    APP.api.loadQuiz(course.id).then(function (res) {
      questions = res.questions || [];
      var meta = document.querySelector('.quiz-card .t-xs.t-faint');
      if (meta) meta.textContent = '听力客观题 ' + questions.length + ' 道 · 后端判分';
      var summary = document.getElementById('quizSummary');
      if (summary) {
        summary.textContent = questions.length
          ? '共 ' + questions.length + ' 道客观题 · 提交后即时出分并逐题解析'
          : '本课程暂无可用的小测题目';
      }
      var countPill = document.getElementById('quizCountPill');
      if (countPill) countPill.textContent = '听力客观题 ' + questions.length + ' 道';
    }).catch(function () {
      var summary = document.getElementById('quizSummary');
      if (summary) summary.textContent = '题目读取失败，请刷新页面重试';
    });
  }).catch(function () {});

  bindQuiz();
  document.getElementById('startQuiz').addEventListener('click', openQuiz);

  document.getElementById('reportBtn').addEventListener('click', function () {
    if (!report) {
      APP.ui.toast('学习报告还在加载，请稍后重试', { icon: 'info' });
      return;
    }
    var stats = report.stats || {};
    APP.ui.showModal({
      title: '我的真实学习报告',
      sub: (course ? course.name : '') + ' · 仅本人可见',
      icon: 'chart',
      size: 'wide',
      body: '<div class="grid grid--2" style="gap:14px">' +
        '<div class="card" style="padding:14px"><div class="t-xs t-faint">本课程任务完成</div>' +
        '<div class="t-num t-xl">' + (stats.tasks_done || 0) + ' / ' + (stats.tasks_total || 6) + '</div></div>' +
        '<div class="card" style="padding:14px"><div class="t-xs t-faint">小测次数</div>' +
        '<div class="t-num t-xl">' + (stats.assessment_count || 0) + '</div></div>' +
        '<div class="card" style="padding:14px"><div class="t-xs t-faint">客观题正确率</div>' +
        '<div class="t-num t-xl">' + (stats.accuracy || 0) + '%</div></div>' +
        '<div class="card" style="padding:14px"><div class="t-xs t-faint">有效学习时长</div>' +
        '<div class="t-num t-xl">' + (stats.study_minutes || 0) + ' 分钟</div></div></div>' +
        '<p class="t-s t-dim" style="margin-top:16px;line-height:1.8">报告仅统计真实作答与学习记录，' +
        '未完成或待评价的项目不会生成演示分数。</p>',
      actions: [{ label: '关闭', kind: 'primary' }]
    });
  });
});
