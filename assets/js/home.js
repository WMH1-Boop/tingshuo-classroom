/* 第四阶段：学生首页接入真实学习数据（替换 data.js 演示数据） */
APP.boot(function () {
  var me = APP.identity.student();
  var TITLES = {
    voice: '语音感知', hanzi: '汉字认读', words: '词语听辨',
    sentence: '句子操练', passage: '篇章听读', social: '情景交际'
  };
  var ICONS = {
    voice: '<path d="M4 13.5c2.2 0 2.2-5 4.4-5s2.2 8 4.4 8 2.2-6 4.4-6 1.6 3 2.8 3"/>',
    hanzi: '<path d="M5 5h14M12 5v14M8 19h8"/>',
    words: '<path d="M4 6h16M4 12h10M4 18h13"/>',
    sentence: '<path d="M4 7h10M4 12h7M4 17h13"/>',
    passage: '<path d="M5 4.5h9a3 3 0 0 1 3 3V20a2.5 2.5 0 0 0-2.5-2.5H5z"/><path d="M5 4.5V20"/>',
    social: '<path d="M20 4H4a1 1 0 0 0-1 1v11a1 1 0 0 0 1 1h3v4l5-4h8a1 1 0 0 0 1-1V5a1 1 0 0 0-1-1z"/>'
  };
  var STATUS = { not_started: '未开始', in_progress: '学习中', pending: '待评价', completed: '已完成' };
  var currentCourse = null;

  function greet(name) {
    var vi = APP.i18n && APP.i18n.current() === 'vi';
    document.getElementById('greetTitle').innerHTML = vi
      ? name + ', hôm nay muốn luyện <span class="accent">phần nào</span>?'
      : name + '，今天想先练<span class="accent">哪一段</span>？';
  }

  function setText(id, value) {
    var el = document.getElementById(id);
    if (el) el.textContent = value;
  }

  function pickCourse(res) {
    var list = res.courses || [];
    var wanted = APP.progress.current();
    currentCourse = list.filter(function (c) { return c.course_id === wanted; })[0] ||
      list.filter(function (c) { return c.status === 'in_progress' || c.status === 'pending'; })[0] ||
      list[0] || null;
    return currentCourse;
  }

  function renderTasks(course) {
    var host = document.getElementById('sec-track');
    if (!host) return;
    if (!course) {
      host.innerHTML = '<div class="t-s t-faint" style="padding:18px">暂无可学习的课程，请先加入班级或等待老师发布课程。</div>';
      return;
    }
    var map = course.tasks || {};
    host.innerHTML = Object.keys(TITLES).map(function (key) {
      var done = !!(map[key] && map[key].done);
      var href = APP.course.href(key === 'social' ? 'speaking.html' : 'lesson.html', course.course_id, key);
      return '<a class="section-card ' + (done ? 'section-card--done' : '') + '" href="' + href + '">' +
        '<div class="section-card__top">' +
          '<span class="section-card__icon" style="background:' + (done ? 'var(--teal-soft)' : 'rgba(15,26,38,.05)') + ';color:' + (done ? 'var(--teal-2)' : 'var(--ink-3)') + '">' +
            '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' + ICONS[key] + '</svg>' +
          '</span>' +
          '<div style="flex:1;min-width:0"><div class="section-card__name">' + TITLES[key] + '</div>' +
          '<div class="section-card__tag" style="color:' + (done ? 'var(--teal-2)' : 'var(--ink-3)') + '">' + (done ? '已完成' : '未练习') + '</div></div>' +
        '</div>' +
        '<div class="section-card__tasks"><span>' + (map[key] ? map[key].done_count + ' / ' + map[key].total + ' 项' : '0 / 0 项') + '</span></div>' +
        '<div class="section-card__foot"><span class="btn btn--sm ' + (done ? '' : 'btn--primary') + ' btn--block">' + (done ? '再练一次' : '开始练习') + '</span></div>' +
      '</a>';
    }).join('');
  }

  function renderBadges(list) {
    var host = document.getElementById('badge-track');
    if (!host) return;
    var badges = Array.isArray(list) ? list : [];
    var got = badges.filter(function (b) { return b.got; }).length;
    var gotEl = document.getElementById('badgeGot');
    var totalEl = document.getElementById('badgeTotal');
    if (gotEl) gotEl.textContent = got;
    if (totalEl) totalEl.textContent = badges.length;
    if (!badges.length) {
      host.innerHTML = '<div class="t-s t-faint" style="padding:18px">徽章数据加载失败，请刷新重试</div>';
      return;
    }
    host.innerHTML = badges.map(function (b) {
      var when = b.awarded_at ? new Date(b.awarded_at).toLocaleDateString('zh-CN') : '';
      var pendingEval = b.code === 'pianwu';
      var meta = b.got
        ? ('已获得 · ' + (when ? when + ' · ' : '') + (b.reason || '真实学习行为'))
        : ((pendingEval ? '待教师评价后发放 · ' : '未获得 · ') + b.description);
      return '<div class="badge ' + (b.got ? '' : 'badge--locked') + '" title="' +
        (b.got ? '已获得' : (pendingEval ? '需教师真实评价，暂不自动发放' : '尚未获得：' + b.description)) + '">' +
        '<img src="../assets/img/badge/' + b.code + '.svg" alt="' + b.name + '">' +
        '<div style="min-width:0"><div class="badge__name">' + b.name +
          (b.got ? ' <span class="pill pill--teal" style="height:18px;font-size:10px">已获得</span>' : '') +
        '</div>' +
        '<div class="badge__meta truncate">' + meta + '</div>' +
        '</div></div>';
    }).join('');
  }

  function renderNotice(res) {
    var title = document.getElementById('noticeTitle');
    var text = document.getElementById('noticeText');
    var link = document.getElementById('noticeLink');
    var recent = (res.recent_events || [])[0];
    if (!recent) {
      title.textContent = '暂无真实学习记录';
      text.textContent = '完成一道客观题或一次跟读录音后，这里会显示你的最近学习活动。';
      link.textContent = '去练习';
      link.href = currentCourse ? APP.course.href('lesson.html', currentCourse.course_id, 'voice') : 'courses.html';
      return;
    }
    var course = (res.courses || []).filter(function (c) { return c.course_id === recent.course_id; })[0];
    title.textContent = (course ? course.name : recent.course_id) + ' · ' +
      (TITLES[recent.task_key] || recent.task_key) + (recent.is_correct ? ' 答对了' : ' 已记录');
    text.textContent = '题目 ' + recent.question_key + ' · ' + (recent.is_correct ? '判定正确' : '判定错误，可再试一次');
    link.textContent = '查看课程';
    link.href = APP.course.href('lesson.html', recent.course_id, recent.task_key);
  }

  function setStat(el, value, formatter) {
    if (!el) return;
    var text = formatter ? formatter(value) : String(value);
    el.dataset.count = String(value);
    el.textContent = text;
    /* 首屏数字动画会读取 data-count 覆盖异步结果，动画结束后再校正一次 */
    setTimeout(function () {
      el.removeAttribute('data-count');
      el.textContent = text;
    }, 1600);
  }

  function render(res) {
    var name = (res.student && res.student.display_name) || me.name;
    document.title = '学习首页 · ' + name + ' · 听说课堂';
    greet(name);
    document.addEventListener('lang:change', function () { greet(name); });

    setText('heroName', name);
    var heroName = document.getElementById('heroName');
    if (heroName) heroName.innerHTML = name + ' <span class="t-s t-faint t-med" style="letter-spacing:.04em">已登录学生</span>';

    var totals = res.totals || {};
    var pointsEl = document.querySelector('.mini-stat__v .t-num[data-count="1280"]') ||
      document.querySelector('.mini-stat__v .t-num');
    if (pointsEl) {
      setStat(pointsEl, res.points || 0, APP.fmt.num);
      var foot = document.getElementById('pointsFoot');
      if (foot) foot.textContent = '后端统一累计';
    }
    var taskEl = document.querySelector('.mini-stat__v .t-num[data-count="10"]');
    if (taskEl) {
      setStat(taskEl, totals.tasks_done || 0);
      var totalEl = document.getElementById('taskTotal');
      if (totalEl) totalEl.textContent = '/' + (totals.tasks_total || 0);
    }
    var todayMinutes = Math.round((res.today_seconds || 0) / 60);
    var todayEl = document.querySelector('.mini-stat__v .t-num[data-count="26"]');
    if (todayEl) {
      setStat(todayEl, todayMinutes);
    }
    var todayBar = document.getElementById('todayBar');
    if (todayBar) {
      var barPct = Math.max(0, Math.min(100, Math.round(todayMinutes / 30 * 100)));
      todayBar.dataset.v = String(barPct);
      todayBar.style.width = barPct + '%';
    }
    var doing = (res.courses || []).filter(function (c) {
      return c.status === 'in_progress' || c.status === 'pending';
    }).length;
    setText('homeDoing', doing + ' 门课进行中');

    var pillLive = document.querySelector('.hero-band .pill--live');
    if (pillLive) pillLive.innerHTML = '<span class="pill__dot"></span>今日有效学习 ' + Math.round((res.today_seconds || 0) / 60) + ' 分钟';

    var course = pickCourse(res);
    var continueBtn = document.getElementById('continueBtn');
    var continueText = document.getElementById('continueText');
    if (course) {
      continueBtn.href = APP.course.href('map.html', course.course_id);
      continueText.textContent = '继续' + course.name;
      setText('heroNote', course.last_study_at
        ? '最近学习：' + new Date(course.last_study_at).toLocaleString('zh-CN') + '，六项任务已完成 ' + course.done_count + ' 项。'
        : '《' + course.name + '》还没有真实学习记录，建议从「语音感知」开始。');
      setText('laneNo', '01 / ' + course.name);
      setText('laneDesc', '六项任务无先后门槛，任选其一 · ' + STATUS[course.status]);
      setText('homeDoneCount', course.done_count);
    } else {
      continueBtn.href = 'courses.html';
      continueText.textContent = '查看课程';
      setText('heroNote', '尚未加入班级或暂无课程。');
      setText('laneNo', '01 / 暂无课程');
      setText('laneDesc', '等待老师发布课程或使用加入码加入班级');
      setText('homeDoneCount', 0);
    }
    renderTasks(course);
    renderNotice(res);

    if (APP.learning) {
      APP.learning.startHeartbeat(course ? course.course_id : null);
      APP.learning.refreshTopbar();
    }
  }

  function renderEmpty() {
    document.getElementById('sec-track').innerHTML =
      '<div class="t-s t-faint" style="padding:18px">学习数据暂时无法读取，请刷新页面重试。</div>';
    document.getElementById('badge-track').innerHTML =
      '<div class="t-s t-faint" style="padding:18px">暂无徽章记录</div>';
  }

  function renderClasses(list) {
    var el = document.getElementById('heroClass');
    if (!el) return;
    if (!list || !list.length) {
      el.textContent = '尚未加入班级';
      el.title = '使用加入码加入班级后即可显示真实班级';
      return;
    }
    el.textContent = list.map(function (c) { return c.name; }).join(' · ');
    el.title = '老师：' + (list[0].teacher || '') + '（共 ' + list.length + ' 个班级）';
  }

  if (APP.api) {
    APP.api.loadOverview().then(render).catch(renderEmpty);
    APP.api.loadBadges().then(renderBadges).catch(function () {
      renderBadges([]);
    });
    APP.api.loadStudentClasses().then(renderClasses).catch(function () {
      var el = document.getElementById('heroClass');
      if (el) {
        el.textContent = '班级信息加载失败，请刷新重试';
        el.title = '';
      }
    });
  }

  document.getElementById('joinClassBtn').addEventListener('click', function () {
    APP.ui.showModal({
      title: '加入班级',
      sub: '输入老师提供的班级加入码',
      icon: 'key',
      body: '<div class="stack-m"><div class="field">' +
        '<label class="field__label">班级加入码 <span class="req">*</span></label>' +
        '<input class="input" id="joinCode" placeholder="例如：TS-AB12CD" style="text-transform:uppercase"></div>' +
        '<div id="joinError" style="display:none;padding:9px 12px;border-radius:10px;background:rgba(220,80,80,.10);color:#b42318;font-size:13px"></div>' +
        '<p class="t-xs t-faint" style="line-height:1.7">加入成功后，你可以在课程列表看到该班级发布的课程。</p></div>',
      actions: [
        { label: '取消', kind: 'ghost' },
        { label: '加入班级', kind: 'blue', onClick: function () {
          var el = document.getElementById('joinCode');
          var errEl = document.getElementById('joinError');
          var code = (el.value || '').trim();
          if (!code) {
            errEl.style.display = 'block';
            errEl.textContent = '请输入班级加入码';
            el.focus();
            return false;
          }
          APP.api.joinClass(code).then(function (res) {
            APP.ui.toast('已加入「' + (res['class'] ? res['class'].name : '班级') + '」', { icon: 'check' });
            setTimeout(function () { location.reload(); }, 700);
          }).catch(function (err) {
            errEl.style.display = 'block';
            errEl.textContent = err.message || '加入失败，请稍后重试';
            return false;
          });
          return false;
        } }
      ]
    });
  });
});
