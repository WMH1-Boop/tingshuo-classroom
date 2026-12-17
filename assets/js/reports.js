/* 第七阶段：教师学习数据报表接入真实报告接口（GET /api/teacher/reports/summary） */
APP.boot(function () {
  var state = { classId: '', courseId: '', data: null, classes: [], courses: [] };
  var selects = document.querySelectorAll('.panel select');
  var classSel = selects[0];
  var courseSel = selects[1];
  var rangeSel = selects[2];

  function fmtMinutes(seconds) {
    return Math.round((seconds || 0) / 60) + ' 分钟';
  }

  function fmtScore(score) {
    return score === null || score === undefined ? '—' : score;
  }

  function esc(text) {
    return String(text == null ? '' : text)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function fillSelect(sel, placeholder, items, valueKey, labelKey, stateKey) {
    if (!sel) return;
    sel.innerHTML = '<option value="">' + placeholder + '</option>' + items.map(function (it) {
      var label = it[labelKey] + (it.member_count !== undefined ? '（' + it.member_count + ' 人）' : '');
      return '<option value="' + it[valueKey] + '">' + label + '</option>';
    }).join('');
    sel.value = state[stateKey] || '';
  }

  function load() {
    APP.api.loadTeacherReportSummary(state.classId || null, state.courseId || null).then(function (res) {
      state.data = res;
      state.classes = res.classes || [];
      state.courses = res.courses || [];
      fillSelect(classSel, '全部班级', state.classes, 'id', 'name', 'classId');
      fillSelect(courseSel, '全部课程', state.courses, 'id', 'name', 'courseId');
      if (rangeSel) {
        rangeSel.innerHTML = '<option>全部真实记录</option>';
        rangeSel.disabled = true;
      }
      render(res);
    }).catch(function (err) {
      var rows = document.getElementById('stuRows');
      if (rows) {
        rows.innerHTML = '<tr><td colspan="5" class="t-s t-faint">数据读取失败：' +
          ((err && err.message) || '请稍后重试') + '</td></tr>';
      }
    });
  }

  function render(res) {
    var summary = res.summary || {};
    var students = res.students || [];
    var taskAccuracy = summary.task_accuracy || [];

    var desc = document.querySelector('.page-desc');
    if (desc) {
      desc.textContent = '当前范围：' + summary.student_count + ' 名学生，' + summary.participated +
        ' 人已参与学习，' + summary.completed + ' 人完成全部课程任务。所有数据来自学生真实学习记录。';
    }

    /* 各任务正确率（真实作答） */
    var rates = document.getElementById('rates');
    if (rates) {
      APP.ui.hbars(rates, taskAccuracy.map(function (t) {
        return { k: t.title, v: t.accuracy, color: 'var(--teal)' };
      }));
    }

    /* 高频偏误：按错误次数排序取前 5 */
    var errs = document.getElementById('errs');
    if (errs) {
      var errRows = taskAccuracy.filter(function (t) { return t.errors > 0; })
        .sort(function (a, b) { return b.errors - a.errors; }).slice(0, 5);
      if (!errRows.length) {
        errs.innerHTML = '<div class="t-s t-faint" style="padding:10px 0">暂无错题记录</div>';
      } else {
        var max = errRows[0].errors || 1;
        APP.ui.hbars(errs, errRows.map(function (t) {
          return { k: t.title + ' · ' + t.errors + ' 次', v: Math.round(t.errors / max * 100), color: 'var(--coral)' };
        }));
      }
    }

    /* 待评价任务 */
    var spoken = document.getElementById('spokenBars');
    if (spoken) {
      var pending = summary.pending_by_task || {};
      var titles = {};
      taskAccuracy.forEach(function (t) { titles[t.key] = t.title; });
      var pend = Object.keys(pending).map(function (key) {
        return { key: key, count: pending[key] };
      }).filter(function (x) { return x.count > 0; });
      var totalPend = pend.reduce(function (a, x) { return a + x.count; }, 0);
      if (!totalPend) {
        spoken.innerHTML = '<div class="t-s t-faint" style="padding:10px 0">暂无待评价任务</div>';
      } else {
        APP.ui.hbars(spoken, pend.map(function (x) {
          return {
            k: (titles[x.key] || x.key) + ' · 待评价 ' + x.count + ' 项',
            v: Math.round(x.count / totalPend * 100),
            color: 'var(--sage)'
          };
        }));
      }
    }

    /* 小测平均分曲线 */
    var trend = document.getElementById('trend');
    if (trend) {
      var series = summary.assessment_trend || [];
      if (series.length < 2) {
        trend.innerHTML = '<div class="t-s t-faint" style="padding:18px 0">暂无足够的小测记录，' +
          '学生完成更多次小测后生成平均分曲线。</div>';
      } else {
        APP.ui.line(trend, {
          data: series,
          labels: summary.assessment_labels || [],
          color: '#3c6ad0'
        });
      }
    }

    /* 学生汇总表 */
    var rows = document.getElementById('stuRows');
    var stuPanel = rows && rows.closest('.panel');
    var pill = stuPanel ? stuPanel.querySelector('.panel__head .pill') : null;
    if (pill) pill.textContent = students.length + ' 人';
    if (!rows) return;
    if (!students.length) {
      rows.innerHTML = '<tr><td colspan="5" class="t-s t-faint" style="padding:18px">' +
        (state.classes.length ? '该范围内暂无学生真实学习数据' : '你还没有创建班级，暂无学情数据') +
        '</td></tr>';
      return;
    }
    rows.innerHTML = students.map(function (s, i) {
      var delta = Number(s.score_delta) || 0;
      var deltaText = delta > 0 ? '+' + delta : (delta < 0 ? String(delta) : '');
      var deltaColor = delta < 0 ? 'var(--coral)' : 'var(--teal)';
      var weak = s.weak_task
        ? '<span class="pill pill--coral">' + s.weak_task + '</span>'
        : '<span class="t-xs t-faint">无明显偏误</span>';
      return '<tr data-stu="' + s.student_id + '" style="cursor:pointer">' +
        '<td><div class="row" style="gap:9px">' +
          '<div class="avatar avatar--' + ['blue', 'coral', 'teal', 'violet', 'gold'][i % 5] + ' avatar--s">' + s.display_name.charAt(0) + '</div>' +
          '<div><div class="t-s">' + s.display_name + '</div>' +
          '<div class="t-xs t-faint">' + (s.class_name || '') + ' · ' + s.username + '</div></div>' +
        '</div></td>' +
        '<td class="t-right"><span class="t-num t-s">' + s.percent + '%</span>' +
          '<div class="t-xs t-faint">任务 ' + s.tasks_done + '/' + s.tasks_total + '</div></td>' +
        '<td class="t-right"><span class="t-num t-s">' + fmtScore(s.latest_score) + '</span>' +
          (deltaText ? '<span class="t-xs t-num" style="margin-left:4px;color:' + deltaColor + '">' + deltaText + '</span>' : '') +
          '<div class="t-xs t-faint">正确率 ' + s.accuracy + '%</div></td>' +
        '<td>' + weak +
          '<div class="t-xs t-faint">待评价 ' + s.pending_count + ' 项 · 学习 ' + fmtMinutes(s.study_seconds) + '</div></td>' +
        '<td class="t-right"><button class="btn btn--xs btn--quiet">查看报告</button></td>' +
      '</tr>';
    }).join('');
  }

  /* 六项任务：浅色为前值，实色为当前值 */
  function dimRows(dims) {
    return (dims || []).map(function (d) {
      var delta = Number(d.delta) || 0;
      var deltaText = delta > 0 ? '+' + delta : (delta < 0 ? String(delta) : '持平');
      var color = delta < 0 ? 'var(--coral)' : (delta > 0 ? 'var(--teal)' : 'var(--ink-3)');
      return '<div class="row" style="gap:10px;margin-bottom:8px">' +
        '<span class="t-xs" style="width:52px">' + d.title + '</span>' +
        '<div style="flex:1;min-width:0">' +
          '<div class="bar bar--thin" style="background:rgba(15,26,38,.05)">' +
            '<div class="bar__fill" style="width:' + Math.max(0, Math.min(100, d.prev_accuracy)) + '%;background:rgba(15,26,38,.16)"></div>' +
          '</div>' +
          '<div class="bar bar--thin" style="margin-top:3px">' +
            '<div class="bar__fill" style="width:' + Math.max(0, Math.min(100, d.accuracy)) + '%"></div>' +
          '</div>' +
        '</div>' +
        '<span class="t-xs t-num" style="width:36px;text-align:right">' + d.accuracy + '%</span>' +
        '<span class="t-xs t-num" style="width:36px;text-align:right;color:' + color + '">' + deltaText + '</span>' +
      '</div>';
    }).join('') || '<p class="t-s t-faint">暂无作答记录</p>';
  }

  function showStudentReport(sid, name) {
    APP.api.loadTeacherStudentReport(sid, state.courseId || null).then(function (detail) {
      var stats = detail.stats || {};
      var student = detail.student || {};
      var courseRows = (detail.courses || []).map(function (c) {
        return '<div class="edit-row"><span class="edit-row__text">' + c.name + '</span>' +
          '<span class="t-xs t-faint">' + c.percent + '% · 任务 ' + c.tasks_done + '/' + c.tasks_total + '</span></div>';
      }).join('') || '<p class="t-s t-faint">暂无课程学习记录</p>';
      var badges = (detail.badges || []).map(function (b) {
        return '<span class="pill pill--gold">' + b.name + '</span>';
      }).join('') || '<span class="t-xs t-faint">暂无徽章</span>';
      var wrongs = (detail.wrongs || []).map(function (w) {
        return '<div class="wrong-item">' +
          '<span class="pill pill--coral" style="height:20px;font-size:10.5px">' + w.title + '</span>' +
          '<span class="wrong-item__q truncate" title="' + esc(w.prompt || '') + '">' +
            (w.prompt || '') + ' · 学生答案 ' + ((w.your || []).join('/') || '未作答') + '</span></div>';
      }).join('') || '<p class="t-s t-faint">暂无错题记录</p>';
      var advice = (detail.advice || []).map(function (text, i) {
        return '<div class="edit-row" style="align-items:flex-start">' +
          '<span class="task-no" style="width:22px;height:22px;border-radius:7px;flex:none">' + (i + 1) + '</span>' +
          '<span class="edit-row__text t-s t-dim" style="line-height:1.75">' + text + '</span></div>';
      }).join('') || '<p class="t-s t-faint">暂无学习建议</p>';
      var rec = detail.recordings || {};

      APP.ui.showModal({
        title: (student.display_name || name) + ' · 学习报告',
        sub: (student.class_name || '') + ' · ' + (student.username || ''),
        icon: 'chart',
        size: 'wide',
        body: '<div class="grid grid--3" style="gap:10px;margin-bottom:14px">' +
          '<div class="card" style="padding:12px"><div class="t-xs t-faint">最新小测分</div><div class="t-num t-l">' + fmtScore(stats.latest_score) + '</div></div>' +
          '<div class="card" style="padding:12px"><div class="t-xs t-faint">客观题正确率</div><div class="t-num t-l">' + stats.accuracy + '%</div></div>' +
          '<div class="card" style="padding:12px"><div class="t-xs t-faint">任务完成</div><div class="t-num t-l">' + stats.tasks_done + '/' + stats.tasks_total + '</div></div>' +
          '</div>' +
          '<div class="t-s t-bold" style="margin-bottom:8px">六项任务正确率（浅色为前值）</div>' + dimRows(detail.dims) +
          '<div class="t-s t-bold" style="margin:14px 0 6px">小测成绩趋势</div><div id="stuTrend"></div>' +
          '<div class="t-s t-bold" style="margin:14px 0 6px">最近错题</div>' + wrongs +
          '<div class="t-s t-bold" style="margin:14px 0 6px">学习建议</div>' + advice +
          '<div class="t-s t-bold" style="margin:14px 0 6px">课程进度</div>' + courseRows +
          '<div class="t-s t-bold" style="margin:14px 0 6px">已获得徽章</div><div class="row row--wrap" style="gap:6px">' + badges + '</div>' +
          '<p class="t-xs t-faint" style="margin-top:12px">录音 ' + (rec.total || 0) + ' 条（已批阅 ' +
          (rec.reviewed || 0) + ' 条，待批阅 ' + (rec.pending || 0) + ' 条） · 小测 ' +
          (stats.assessment_count || 0) + ' 次 · 学习时长 ' + (stats.study_minutes || 0) + ' 分钟</p>',
        actions: [{ label: '关闭', kind: 'ghost' }]
      });

      setTimeout(function () {
        var host = document.getElementById('stuTrend');
        if (!host) return;
        var series = detail.trend || [];
        if (series.length < 2) {
          host.innerHTML = '<div class="t-s t-faint" style="padding:10px 0">该学生的小测记录不足 2 次，暂无曲线。</div>';
          return;
        }
        APP.ui.line(host, {
          data: series,
          labels: detail.trendLabels || [],
          color: '#157f76'
        });
      }, 120);
    }).catch(function (err) {
      APP.ui.toast((err && err.message) || '读取学生报告失败', { icon: 'info' });
    });
  }

  var stuRows = document.getElementById('stuRows');
  if (stuRows) {
    stuRows.addEventListener('click', function (e) {
      var tr = e.target.closest('[data-stu]');
      if (!tr || !state.data) return;
      var sid = Number(tr.dataset.stu);
      var s = (state.data.students || []).filter(function (x) { return x.student_id === sid; })[0];
      showStudentReport(sid, s ? s.display_name : '');
    });
  }

  if (classSel) classSel.addEventListener('change', function () { state.classId = classSel.value; load(); });
  if (courseSel) courseSel.addEventListener('change', function () { state.courseId = courseSel.value; load(); });

  document.getElementById('exportReport').addEventListener('click', function () {
    if (!state.data) return;
    var lines = [['学生', '班级', '任务完成', '完成率', '答题次数', '正确率', '最新小测分', '最高分', '薄弱项', '积分', '学习秒数', '最近学习']];
    (state.data.students || []).forEach(function (s) {
      lines.push([s.display_name, s.class_name, s.tasks_done + '/' + s.tasks_total, s.percent + '%',
        s.attempt_total, s.accuracy + '%', fmtScore(s.latest_score), fmtScore(s.best_score),
        s.weak_task || '无明显偏误', s.points, s.study_seconds, s.last_study_at || '']);
    });
    var csv = lines.map(function (row) {
      return row.map(function (c) { return '"' + String(c == null ? '' : c).replace(/"/g, '""') + '"'; }).join(',');
    }).join('\r\n');
    var blob = new Blob(['\ufeff' + csv], { type: 'text/csv;charset=utf-8' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = '学习与测评报告.csv';
    a.click();
    APP.ui.toast('已导出学习与测评报告 CSV', { icon: 'download' });
  });

  load();
});
