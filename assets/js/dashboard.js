/* 第四阶段：教师工作台接入真实学情 */
APP.boot(function () {
  function fmtMinutes(sec) { return Math.round((sec || 0) / 60) + ' 分钟'; }

  APP.api.analytics().then(function (res) {
    var summary = res.summary || {};
    var students = res.students || [];
    var classes = res.classes || [];
    var totalTasks = students.reduce(function (n, s) { return n + s.tasks_done; }, 0);
    var totalAttempts = students.reduce(function (n, s) { return n + s.attempt_total; }, 0);
    var totalCorrect = students.reduce(function (n, s) { return n + s.correct_total; }, 0);
    var pending = students.reduce(function (n, s) { return n + s.pending_count; }, 0);
    var accuracy = totalAttempts ? Math.round(totalCorrect / totalAttempts * 100) : 0;

    var title = document.querySelector('.page-title');
    var teacherName = (APP.auth && APP.auth.current && APP.auth.current.display_name) || '老师';
    if (title) {
      title.innerHTML = teacherName + '，有 <span class="accent">' + students.length + '</span> 名真实学生';
    }
    var desc = document.querySelector('.page-desc');
    if (desc) {
      desc.textContent = '当前共 ' + classes.length + ' 个班级，' + summary.active_count +
        ' 人已参与学习，' + summary.completed_count + ' 人完成全部课程任务，' + pending + ' 项口语/录音待评价。';
    }

    /* 关键数据 */
    var kpis = [
      { k: '管理班级', v: classes.length, unit: '个', foot: '仅统计你创建的班级', href: 'classes.html' },
      { k: '真实学生', v: students.length, unit: '人', foot: classes.length ? '来自班级成员' : '尚未创建班级', href: 'classes.html' },
      { k: '参与学习', v: summary.active_count || 0, unit: '人', foot: '有真实学习记录', href: 'reports.html' },
      { k: '完成任务', v: totalTasks, unit: '项', foot: '六项任务累计', href: 'reports.html' },
      { k: '平均正确率', v: accuracy, unit: '%', foot: '客观题真实作答', href: 'reports.html' },
      { k: '待评价', v: pending, unit: '项', foot: '口语/录音待批', href: 'reports.html' }
    ];
    var host = document.getElementById('kpis');
    if (host) {
      host.innerHTML = kpis.map(function (k) {
        return '<a class="kpi card--hover" href="' + k.href + '" style="display:block">' +
          '<div class="kpi__label">' + k.k + '</div>' +
          '<div class="kpi__value"><span>' + k.v + '</span><small>' + k.unit + '</small></div>' +
          '<div class="kpi__foot">' + k.foot + '</div></a>';
      }).join('');
    }

    /* 待评价列表（真实占位，不生成假录音） */
    var todo = document.getElementById('todoRec');
    if (todo) {
      var list = [];
      Object.keys(summary.pending_by_task || {}).forEach(function (key) {
        var count = summary.pending_by_task[key];
        if (count > 0) list.push({ key: key, count: count });
      });
      var names = { voice: '语音感知', hanzi: '汉字认读', words: '词语听辨', sentence: '句子操练', passage: '篇章听读', social: '情景交际' };
      todo.innerHTML = list.length ? list.slice(0, 3).map(function (x) {
        return '<div class="list__row"><div class="list__main">' +
          '<div class="t-s t-bold">' + (names[x.key] || x.key) + '</div>' +
          '<div class="t-xs t-faint">' + x.count + ' 项待评价（录音仍保存在学生本机）</div></div></div>';
      }).join('') : '<div class="list__row"><div class="list__main"><div class="t-s t-faint">暂无待评价任务</div></div></div>';
      var card = todo.closest('.card');
      var pill = card && card.querySelector('.pill');
      if (pill) pill.textContent = String(pending);
    }

    /* 班级完成率（按真实学生平均） */
    var byClass = {};
    students.forEach(function (s) {
      var name = s.class_name || '未分班';
      byClass[name] = byClass[name] || { sum: 0, n: 0 };
      byClass[name].sum += s.percent;
      byClass[name].n += 1;
    });
    var rateHost = document.getElementById('classRates');
    if (rateHost) {
      var keys = Object.keys(byClass);
      rateHost.innerHTML = keys.length ? keys.map(function (name) {
        var rate = Math.round(byClass[name].sum / byClass[name].n);
        return '<div><div class="row" style="justify-content:space-between;margin-bottom:6px">' +
          '<span class="t-s">' + name + '</span><span class="t-xs t-num t-dim">' + rate + '%</span></div>' +
          '<div class="bar bar--thin"><div class="bar__fill" data-bar data-v="' + rate + '"></div></div></div>';
      }).join('') : '<div class="t-s t-faint">暂无班级学习数据</div>';
      rateHost.querySelectorAll('[data-bar]').forEach(function (b) { b.style.width = b.dataset.v + '%'; });
    }

    /* 高频偏误（真实错题次数） */
    var errHost = document.getElementById('errBars');
    if (errHost) {
      var names2 = { voice: '语音感知', hanzi: '汉字认读', words: '词语听辨', sentence: '句子操练', passage: '篇章听读', social: '情景交际' };
      var errs = Object.keys(summary.error_by_task || {}).map(function (k) {
        return { k: names2[k] || k, v: summary.error_by_task[k] };
      }).filter(function (x) { return x.v > 0; }).sort(function (a, b) { return b.v - a.v; });
      if (!errs.length) {
        errHost.innerHTML = '<div class="t-s t-faint" style="padding:10px 0">暂无错题记录</div>';
      } else {
        var max = errs[0].v || 1;
        APP.ui.hbars(errHost, errs.slice(0, 5).map(function (x) {
          return { k: x.k, v: Math.round(x.v / max * 100), color: 'var(--coral)' };
        }));
      }
    }

    /* 待完善课程（真实状态） */
    APP.api.loadTeacherCourses().then(function (list) {
      var pendingCourses = (list || []).filter(function (c) {
        return c.status === 'draft' || c.status === 'incomplete';
      });
      var cards = document.querySelectorAll('.lane--fill .card');
      if (cards.length > 1) {
        var courseCard = cards[1];
        var badge = courseCard.querySelector('.pill');
        if (badge) badge.textContent = String(pendingCourses.length);
        var body = courseCard.querySelector('.list');
        if (body) {
          body.innerHTML = pendingCourses.length ? pendingCourses.slice(0, 3).map(function (c) {
            return '<div class="list__row"><div class="list__main">' +
              '<div class="t-s t-bold">' + c.name + '</div>' +
              '<div class="t-xs t-faint">' + (c.status === 'draft' ? '草稿' : '待完善') + ' · 尚未发布</div></div>' +
              '<a class="btn btn--sm btn--quiet" href="editor.html?id=' + encodeURIComponent(c.id) + '">去完善</a></div>';
          }).join('') : '<div class="list__row"><div class="list__main"><div class="t-s t-faint">暂无待完善课程</div></div></div>';
        }
      }
      /* 快捷入口真实计数 */
      var quicks = document.querySelectorAll('#quicks .quick__meta');
      if (quicks.length >= 6) {
        quicks[1].textContent = (list || []).length + ' 门课程';
        quicks[2].textContent = classes.length + ' 个班 · ' + students.length + ' 人';
        quicks[3].textContent = pending + ' 项待评价';
      }
    }).catch(function () {});
  }).catch(function (err) {
    var rows = document.getElementById('kpis');
    if (rows) rows.innerHTML = '<div class="t-s t-faint" style="padding:18px">学情数据读取失败：' + (err.message || '请稍后重试') + '</div>';
  });
});
