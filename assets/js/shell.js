/* ==========================================================================
   shell.js —— 注入背景层 / 侧边栏 / 顶栏 / 页脚，并提供通用工具
   ========================================================================== */

window.APP = window.APP || {};

/* ---------- 图标库（1.8px 线性，统一 24 格） ---------- */
APP.ICONS = {
  home: '<path d="M4 10.5 12 4l8 6.5V19a1.5 1.5 0 0 1-1.5 1.5h-4V14h-5v6.5h-4A1.5 1.5 0 0 1 4 19z"/>',
  book: '<path d="M4 5.5A1.5 1.5 0 0 1 5.5 4H11v16H5.5A1.5 1.5 0 0 1 4 18.5z"/><path d="M13 4h5.5A1.5 1.5 0 0 1 20 5.5v13a1.5 1.5 0 0 1-1.5 1.5H13z"/>',
  target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="1"/>',
  chat: '<path d="M20 4H4a1 1 0 0 0-1 1v11a1 1 0 0 0 1 1h3v4l5-4h8a1 1 0 0 0 1-1V5a1 1 0 0 0-1-1z"/>',
  chart: '<path d="M4 19V5M4 19h16"/><path d="M8 16v-5M12 16V8M16 16v-3M20 16V6"/>',
  grid: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.6"/>',
  users: '<circle cx="9" cy="8" r="3.2"/><path d="M3.5 20c0-3.2 2.5-5.2 5.5-5.2s5.5 2 5.5 5.2"/><path d="M16 5.4A3.2 3.2 0 0 1 16 11M17.5 14.9c2 .5 3.2 2.2 3.2 5.1"/>',
  mic: '<path d="M12 3.5a2.8 2.8 0 0 1 2.8 2.8v5.2a2.8 2.8 0 0 1-5.6 0V6.3A2.8 2.8 0 0 1 12 3.5z"/><path d="M6 11.2a6 6 0 0 0 12 0M12 17.2V20M9 20h6"/>',
  folder: '<path d="M3.5 7.5A1.5 1.5 0 0 1 5 6h4l2 2.5h8A1.5 1.5 0 0 1 20.5 10v7.5A1.5 1.5 0 0 1 19 19H5a1.5 1.5 0 0 1-1.5-1.5z"/>',
  help: '<circle cx="12" cy="12" r="8.5"/><path d="M9.6 9.4a2.5 2.5 0 1 1 3.4 2.3c-.7.3-1 .9-1 1.6v.4"/><circle cx="12" cy="17" r=".9" fill="currentColor" stroke="none"/>',
  bell: '<path d="M18 15V10a6 6 0 1 0-12 0v5l-1.6 2.2A.6.6 0 0 0 4.9 18h14.2a.6.6 0 0 0 .5-.8z"/><path d="M9.5 21a2.6 2.6 0 0 0 5 0"/>',
  play: '<path d="M8 5.5v13l11-6.5z" fill="currentColor" stroke="none"/>',
  pause: '<path d="M8 5h3v14H8zM13 5h3v14h-3z" fill="currentColor" stroke="none"/>',
  repeat: '<path d="M4 9V8a3 3 0 0 1 3-3h10l-2.5-2.5M20 15v1a3 3 0 0 1-3 3H7l2.5 2.5"/>',
  slow: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  arrowRight: '<path d="M5 12h13M13 6.5 18.5 12 13 17.5"/>',
  arrowLeft: '<path d="M19 12H6M11 6.5 5.5 12 11 17.5"/>',
  chevronDown: '<path d="M6 9.5 12 15l6-5.5"/>',
  chevronRight: '<path d="M9.5 6l5.5 6-5.5 6"/>',
  chevronLeft: '<path d="M14.5 6 9 12l5.5 6"/>',
  check: '<path d="M5 12.5 9.5 17 19 7"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  minus: '<path d="M5 12h14"/>',
  edit: '<path d="M4 20h4L20 8l-4-4L4 16z"/><path d="M14.5 5.5 18.5 9.5"/>',
  eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.6"/>',
  copy: '<rect x="8.5" y="8.5" width="11" height="11" rx="2"/><path d="M15.5 5.5h-9a2 2 0 0 0-2 2v9"/>',
  trash: '<path d="M4.5 6.5h15M9 6.5V4.8A1.3 1.3 0 0 1 10.3 3.5h3.4A1.3 1.3 0 0 1 15 4.8v1.7M6.5 6.5 7.4 19a1.5 1.5 0 0 0 1.5 1.4h6.2a1.5 1.5 0 0 0 1.5-1.4l.9-12.5"/>',
  upload: '<path d="M12 16V4.5M7.5 9 12 4.5 16.5 9"/><path d="M4.5 15v3.5A1.5 1.5 0 0 0 6 20h12a1.5 1.5 0 0 0 1.5-1.5V15"/>',
  download: '<path d="M12 4.5V16M7.5 11.5 12 16l4.5-4.5"/><path d="M4.5 15v3.5A1.5 1.5 0 0 0 6 20h12a1.5 1.5 0 0 0 1.5-1.5V15"/>',
  star: '<path d="m12 3.6 2.6 5.4 5.9.8-4.3 4.1 1.1 5.9L12 17l-5.3 2.8 1.1-5.9L3.5 9.8l5.9-.8z"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3.2 2"/>',
  filter: '<path d="M4 6h16M7 12h10M10 18h4"/>',
  search: '<circle cx="10.5" cy="10.5" r="6"/><path d="m15 15 5 5"/>',
  logout: '<path d="M15 5.5h3.5A1.5 1.5 0 0 1 20 7v10a1.5 1.5 0 0 1-1.5 1.5H15"/><path d="M11 8.5 14.5 12 11 15.5M4 12h10.5"/>',
  spark: '<path d="M12 3v5M12 16v5M4.5 12h5M14.5 12h5M6.8 6.8l3 3M14.2 14.2l3 3M17.2 6.8l-3 3M9.8 14.2l-3 3"/>',
  flame: '<path d="M12 21c3.6 0 6-2.4 6-5.6 0-4.2-3.4-6-4.2-9.4-.2-.9-1.3-1.2-1.8-.4C10.6 7.8 9 9.6 9 11.4c0 1.4.7 2.4 1.6 3.1-1.5.2-2.6-.6-3.2-1.7-.4-.7-1.4-.5-1.6.3-.3 1.2-.4 1.9-.4 2.3C5.4 18.6 8.4 21 12 21z"/>',
  crown: '<path d="M4 8.5 7.5 16h9L20 8.5l-4 2.5-4-5-4 5z"/><path d="M7.5 19h9"/>',
  layers: '<path d="M12 3.5 21 8l-9 4.5L3 8z"/><path d="m3 12.5 9 4.5 9-4.5M3 17l9 4.5L21 17"/>',
  flag: '<path d="M6 21V4M6 4h10l-1.5 3.5L16 11H6"/>',
  mail: '<rect x="3.5" y="5.5" width="17" height="13" rx="2"/><path d="m4 7 8 5.5L20 7"/>',
  info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.5"/><circle cx="12" cy="8.2" r=".9" fill="currentColor" stroke="none"/>',
  warn: '<path d="M12 4.5 21 19.5H3z"/><path d="M12 10v4"/><circle cx="12" cy="16.8" r=".9" fill="currentColor" stroke="none"/>',
  wave: '<path d="M4 12c2 0 2-5 4-5s2 10 4 10 2-8 4-8 2 4 4 4"/>',
  key: '<circle cx="8" cy="8" r="3.5"/><path d="m10.5 10.5 8 8M15.5 15.5l2-2M18 18l2-2"/>',
  refresh: '<path d="M20 9a8 8 0 0 0-13.7-3.7L4 7.5"/><path d="M4 15a8 8 0 0 0 13.7 3.7L20 16.5"/><path d="M4 4v3.5h3.5M20 20v-3.5h-3.5"/>',
  save: '<path d="M5 4h11l3 3v13H5z"/><path d="M8 4v5h7V4M8 14h8v6H8z"/>',
  send: '<path d="M4 12 20 4l-6 16-3-6.5z"/>',
  scale: '<path d="M12 4v16M6 8h12"/><path d="M6 8 3.5 14h5zM18 8l-2.5 6h5z"/>',
  book2: '<path d="M5 4.5h9a3 3 0 0 1 3 3V20a2.5 2.5 0 0 0-2.5-2.5H5z"/><path d="M5 4.5V20"/>'
};

APP.icon = function (name, size) {
  const p = APP.ICONS[name] || APP.ICONS.info;
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"
    stroke-linecap="round" stroke-linejoin="round" ${size ? `width="${size}" height="${size}"` : ''}
    aria-hidden="true">${p}</svg>`;
};

/* ---------- 身份（登录页写入，学生端读取） ---------- */
APP.identity = {
  KEY: 'tingstuo.identity',
  get: function () {
    try {
      return JSON.parse(window.localStorage.getItem(APP.identity.KEY) || 'null');
    } catch (e) {
      return null;
    }
  },
  set: function (v) {
    try {
      window.localStorage.setItem(APP.identity.KEY, JSON.stringify(v));
    } catch (e) { /* file:// 或隐私模式下静默降级 */ }
  },
  clear: function () {
    try {
      window.localStorage.removeItem(APP.identity.KEY);
    } catch (e) { /* ignore */ }
  },
  /* 学生显示名与班级：优先真实登录用户，缺省回落到示例账号 */
  student: function () {
    var u = window.APP && APP.auth && APP.auth.current;
    if (u) {
      var dn = u.display_name || u.username || '同学';
      return {
        name: dn,
        cls: (u.role === 'teacher' ? '教师' : '学生'),
        initial: dn.slice(-1),
        demo: false,
        logged: true,
        role: u.role
      };
    }
    var id = APP.identity.get();
    var name = (id && id.name) ? id.name : '阮氏兰';
    var cls = (id && id.cls) ? id.cls : '中文 2024 级 1 班';
    return {
      name: name,
      cls: cls,
      initial: name.slice(-1),
      demo: !!(id && id.demo),
      logged: !!id
    };
  }
};

/* ---------- 真实后端认证（第二阶段） ---------- */
APP.auth = (function () {
  var current = null;

  function getCookie(name) {
    var m = document.cookie.match(new RegExp('(?:^|; )' + name.replace(/([.$?*|{}()\[\]\\\/\+^])/g, '\\$1') + '=([^;]*)'));
    return m ? decodeURIComponent(m[1]) : null;
  }

  function csrf() { return getCookie('ts_csrf'); }

  function ensureCsrf() {
    if (csrf()) return Promise.resolve(csrf());
    return fetch('/api/auth/csrf', { credentials: 'same-origin' })
      .then(function (r) { return r.json(); })
      .then(function (j) { return j.csrf_token; });
  }

  function request(url, opts) {
    opts = opts || {};
    opts.credentials = 'same-origin';
    var method = (opts.method || 'GET').toUpperCase();
    opts.headers = opts.headers || {};
    if (opts.body && !(typeof FormData !== 'undefined' && opts.body instanceof FormData) && !opts.headers['Content-Type']) {
      opts.headers['Content-Type'] = 'application/json';
    }
    if (method !== 'GET' && method !== 'HEAD') {
      var t = csrf();
      if (t) opts.headers['X-CSRF-Token'] = t;
    }
    return fetch(url, opts).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        if (!res.ok) {
          var msg = (data && data.error && data.error.message) ||
            (data && typeof data.detail === 'string' && data.detail) ||
            ('请求失败（' + res.status + '）');
          var err = new Error(msg);
          err.status = res.status;
          err.data = data;
          throw err;
        }
        return data;
      });
    });
  }

  /* 受保护页面判定：/student/* 需学生，/teacher/* 需教师；登录/注册页公开 */
  function guardRole() {
    var p = location.pathname;
    if (/\/login\.html$/i.test(p) || /\/register\.html$/i.test(p)) return null;
    if (/\/teacher\//i.test(p)) return 'teacher';
    if (/\/student\//i.test(p)) return 'student';
    return null;
  }

  function me() { return request('/api/auth/me'); }

  /* 守卫：校验会话与角色，失败则跳转对应登录页 */
  function ensure(role) {
    return me().then(function (res) {
      current = res.user;
      if (role && current.role !== role) {
        location.replace(role === 'teacher' ? '/teacher/login.html' : '/login.html');
        throw new Error('role mismatch');
      }
      return current;
    }).catch(function (err) {
      if (err && err.status === 401) {
        var next = encodeURIComponent(location.pathname + location.search);
        location.replace(role === 'teacher'
          ? '/teacher/login.html'
          : '/login.html?next=' + next);
      }
      throw err;
    });
  }

  function login(username, password) {
    return ensureCsrf().then(function (t) {
      return request('/api/auth/login', {
        method: 'POST',
        headers: { 'X-CSRF-Token': t },
        body: JSON.stringify({ username: username, password: password })
      });
    }).then(function (res) { current = res.user; return res.user; });
  }

  function register(payload) {
    return ensureCsrf().then(function (t) {
      return request('/api/auth/register', {
        method: 'POST',
        headers: { 'X-CSRF-Token': t },
        body: JSON.stringify(payload)
      });
    });
  }

  function logout(redirect) {
    var target = (current && current.role === 'teacher') ? '/teacher/login.html' : '/login.html';
    var clear = function () { current = null; try { APP.identity.clear(); } catch (e) {} };
    var after = function () { if (redirect !== false) location.replace(target); };
    /* 始终确保拿到 CSRF 令牌，避免缺少 Cookie 时登出失败 */
    return ensureCsrf().then(function (t) {
      return request('/api/auth/logout', { method: 'POST', headers: { 'X-CSRF-Token': t } });
    }).then(function () { clear(); after(); }, function () { clear(); after(); });
  }

  return {
    get current() { return current; },
    set current(v) { current = v; },
    guardRole: guardRole,
    ensure: ensure,
    me: me,
    request: request,
    login: login,
    register: register,
    logout: logout,
    csrf: csrf,
    ensureCsrf: ensureCsrf
  };
})();

/* ---------- 第三阶段：真实后端数据接口 ---------- */
APP.api = (function () {
  function req(url, method, body) {
    var opts = { method: method || 'GET' };
    if (body !== undefined) opts.body = JSON.stringify(body);
    return APP.auth.request(url, opts);
  }

  function toCard(c) {
    var published = '';
    if (c.published_at) {
      var d = new Date(c.published_at);
      published = isNaN(d.getTime()) ? '' : (d.getMonth() + 1) + ' 月 ' + d.getDate() + ' 日';
    }
    return {
      id: c.id,
      cover: c.cover || 'l1',
      isSample: !!(c.is_sample || c.is_template),
      kind: c.kind || (c.is_template ? '示例课' : '教师课程'),
      name: c.name,
      topic: c.topic || '',
      source: c.source || '',
      desc: c.desc || c.description || '',
      tags: c.tags || [],
      opened: true,
      total: 6,
      done: 0,
      teacher: c.owner_name || (c.is_template ? '示例教研组' : '系统'),
      published: published || '已发布',
      status: c.status,
      content: c.content || null
    };
  }

  /* 学生端：从后端加载可见课程，替换 data.js 的静态数据 */
  function loadStudentCourses() {
    APP.data.courses.length = 0;
    Object.keys(APP.coursesContent).forEach(function (k) { delete APP.coursesContent[k]; });
    return req('/api/student/courses').then(function (res) {
      var list = (res.courses || []).map(toCard);
      list.forEach(function (c) { APP.data.courses.push(c); });
      list.forEach(function (c) {
        if (c.content) {
          APP.coursesContent[c.id] = c.content;
          delete c.content;
        }
      });
      return list;
    });
  }

  function loadStudentClasses() {
    return req('/api/student/classes').then(function (res) { return res.classes || []; });
  }

  function joinClass(code) {
    return req('/api/student/classes/join', 'POST', { code: code });
  }

  function loadTeacherClasses() {
    return req('/api/teacher/classes').then(function (res) { return res.classes || []; });
  }

  function loadTeacherCourses() {
    return req('/api/teacher/courses').then(function (res) { return res.courses || []; });
  }

  /* 第四阶段 4.1：真实答题记录与学习进度 */
  function submitAnswer(courseId, taskKey, questionKey, answer) {
    return req('/api/student/attempts', 'POST', {
      course_id: courseId,
      task_key: taskKey,
      question_key: questionKey,
      answer: answer
    });
  }

  function loadStudentProgress(courseId) {
    return req('/api/student/progress/' + encodeURIComponent(courseId));
  }

  /* 第四阶段：真实学习行为、积分、徽章、学习时长与学情 */
  function submitActivity(courseId, taskKey, itemKey, kind) {
    return req('/api/student/activities', 'POST', {
      course_id: courseId, task_key: taskKey, item_key: itemKey, kind: kind || 'record'
    });
  }

  function loadOverview() { return req('/api/student/overview'); }
  function loadPoints() { return req('/api/student/points'); }
  function loadBadges() {
    return req('/api/student/badges').then(function (res) { return res.badges || []; });
  }
  function loadAnswers(courseId, limit) {
    var q = '/api/student/answers?limit=' + (limit || 50);
    if (courseId) q += '&course_id=' + encodeURIComponent(courseId);
    return req(q);
  }

  function heartbeat(courseId) {
    return req('/api/student/heartbeat', 'POST', {
      course_id: courseId || null,
      visible: document.visibilityState === 'visible'
    });
  }

  function loadQuiz(courseId) { return req('/api/student/quiz/' + encodeURIComponent(courseId)); }
  function loadAssessments(courseId) {
    var q = '/api/student/assessments';
    if (courseId) q += '?course_id=' + encodeURIComponent(courseId);
    return req(q);
  }
  function submitQuiz(courseId, answers) {
    return req('/api/student/quiz/' + encodeURIComponent(courseId) + '/submit', 'POST', { answers: answers });
  }

  function analytics(classId, courseId, studentId) {
    var q = [];
    if (classId) q.push('class_id=' + encodeURIComponent(classId));
    if (courseId) q.push('course_id=' + encodeURIComponent(courseId));
    if (studentId) q.push('student_id=' + encodeURIComponent(studentId));
    return req('/api/teacher/analytics' + (q.length ? '?' + q.join('&') : ''));
  }

  function studentDetail(studentId, courseId) {
    var q = courseId ? '?course_id=' + encodeURIComponent(courseId) : '';
    return req('/api/teacher/analytics/students/' + studentId + q);
  }

  /* 第七阶段：学习测评与报告 */
  function loadStudentReport(courseId) {
    var q = courseId ? '?course_id=' + encodeURIComponent(courseId) : '';
    return req('/api/student/report' + q);
  }

  function loadTeacherReportSummary(classId, courseId) {
    var q = [];
    if (classId) q.push('class_id=' + encodeURIComponent(classId));
    if (courseId) q.push('course_id=' + encodeURIComponent(courseId));
    return req('/api/teacher/reports/summary' + (q.length ? '?' + q.join('&') : ''));
  }

  function loadTeacherStudentReport(studentId, courseId) {
    var q = courseId ? '?course_id=' + encodeURIComponent(courseId) : '';
    return req('/api/teacher/reports/students/' + studentId + q);
  }

  /* 第五阶段：真实录音上传与教师批阅 */
  function uploadRecording(courseId, taskKey, itemKey, blob, seconds) {
    var type = (blob && blob.type) || 'audio/webm';
    var ext = type.indexOf('mp4') >= 0 ? 'm4a'
      : type.indexOf('ogg') >= 0 ? 'ogg'
      : type.indexOf('mpeg') >= 0 ? 'mp3'
      : type.indexOf('wav') >= 0 ? 'wav'
      : type.indexOf('aac') >= 0 ? 'aac' : 'webm';
    var fd = new FormData();
    fd.append('file', blob, 'recording.' + ext);
    fd.append('course_id', courseId);
    fd.append('task_key', taskKey);
    fd.append('item_key', itemKey);
    if (seconds) fd.append('duration_sec', String(seconds));
    return APP.auth.ensureCsrf().then(function () {
      return APP.auth.request('/api/student/recordings', { method: 'POST', body: fd });
    });
  }

  function loadMyRecordings(courseId) {
    var q = courseId ? '?course_id=' + encodeURIComponent(courseId) : '';
    return req('/api/student/recordings' + q);
  }

  function loadReviewOptions() { return req('/api/teacher/review/options'); }

  function loadReviewRecordings(filters) {
    filters = filters || {};
    var q = [];
    ['class_id', 'course_id', 'task_key', 'status', 'student_id'].forEach(function (k) {
      if (filters[k] !== undefined && filters[k] !== null && filters[k] !== '') {
        q.push(k + '=' + encodeURIComponent(filters[k]));
      }
    });
    return req('/api/teacher/review/recordings' + (q.length ? '?' + q.join('&') : ''));
  }

  function saveReview(recordingId, content, errorTypes) {
    return req('/api/teacher/review/recordings/' + recordingId + '/comment', 'POST', {
      content: content || '',
      error_types: errorTypes || []
    });
  }

  function reviewAudioUrl(recordingId, download) {
    return '/api/teacher/review/recordings/' + recordingId + '/audio' + (download ? '?download=1' : '');
  }

  /* 第六阶段：教材上传、解析状态与课程生成 */
  function uploadMaterial(file, onProgress) {
    return APP.auth.ensureCsrf().then(function () {
      return new Promise(function (resolve, reject) {
        var xhr = new XMLHttpRequest();
        xhr.open('POST', '/api/teacher/materials');
        xhr.withCredentials = true;
        var token = APP.auth.csrf();
        if (token) xhr.setRequestHeader('X-CSRF-Token', token);
        xhr.upload.onprogress = function (e) {
          if (e.lengthComputable && typeof onProgress === 'function') {
            onProgress(Math.min(100, Math.round((e.loaded / e.total) * 100)));
          }
        };
        xhr.onload = function () {
          var data = {};
          try { data = JSON.parse(xhr.responseText || '{}'); } catch (e) {}
          if (xhr.status >= 200 && xhr.status < 300) { resolve(data); return; }
          var msg = (data && data.error && data.error.message) ||
            (data && typeof data.detail === 'string' && data.detail) ||
            ('上传失败（' + xhr.status + '）');
          var err = new Error(msg);
          err.status = xhr.status;
          err.data = data;
          reject(err);
        };
        xhr.onerror = function () { reject(new Error('网络异常，上传失败')); };
        var fd = new FormData();
        fd.append('file', file, file.name || 'textbook');
        xhr.send(fd);
      });
    });
  }

  function loadMaterials() {
    return req('/api/teacher/materials').then(function (res) { return res.materials || []; });
  }

  function loadMaterial(id) {
    return req('/api/teacher/materials/' + id).then(function (res) { return res.material; });
  }

  function createCourseFromMaterial(id, body) {
    return req('/api/teacher/materials/' + id + '/course', 'POST', body || {});
  }

  function deleteMaterial(id) {
    return req('/api/teacher/materials/' + id, 'DELETE');
  }

  function materialFileUrl(id) {
    return '/api/teacher/materials/' + id + '/file';
  }

  return {
    request: req,
    loadStudentCourses: loadStudentCourses,
    loadStudentClasses: loadStudentClasses,
    joinClass: joinClass,
    submitAnswer: submitAnswer,
    loadStudentProgress: loadStudentProgress,
    submitActivity: submitActivity,
    loadOverview: loadOverview,
    loadPoints: loadPoints,
    loadBadges: loadBadges,
    loadAnswers: loadAnswers,
    heartbeat: heartbeat,
    loadQuiz: loadQuiz,
    loadAssessments: loadAssessments,
    submitQuiz: submitQuiz,
    analytics: analytics,
    studentDetail: studentDetail,
    loadStudentReport: loadStudentReport,
    loadTeacherReportSummary: loadTeacherReportSummary,
    loadTeacherStudentReport: loadTeacherStudentReport,
    uploadRecording: uploadRecording,
    loadMyRecordings: loadMyRecordings,
    loadReviewOptions: loadReviewOptions,
    loadReviewRecordings: loadReviewRecordings,
    saveReview: saveReview,
    reviewAudioUrl: reviewAudioUrl,
    uploadMaterial: uploadMaterial,
    loadMaterials: loadMaterials,
    loadMaterial: loadMaterial,
    createCourseFromMaterial: createCourseFromMaterial,
    deleteMaterial: deleteMaterial,
    materialFileUrl: materialFileUrl,
    loadTeacherClasses: loadTeacherClasses,
    loadTeacherCourses: loadTeacherCourses,
    getCourse: function (id) { return req('/api/teacher/courses/' + encodeURIComponent(id)); },
    createCourse: function (body) { return req('/api/teacher/courses', 'POST', body); },
    patchCourse: function (id, body) { return req('/api/teacher/courses/' + encodeURIComponent(id), 'PATCH', body); },
    duplicateCourse: function (id) { return req('/api/teacher/courses/' + encodeURIComponent(id) + '/duplicate', 'POST', {}); },
    publishCourse: function (id, classIds) { return req('/api/teacher/courses/' + encodeURIComponent(id) + '/publish', 'POST', { class_ids: classIds }); },
    republishCourse: function (id, classIds) { return req('/api/teacher/courses/' + encodeURIComponent(id) + '/republish', 'POST', { class_ids: classIds }); },
    unpublishCourse: function (id) { return req('/api/teacher/courses/' + encodeURIComponent(id) + '/unpublish', 'POST', {}); },
    previewCourse: function (id) { return req('/api/teacher/courses/' + encodeURIComponent(id) + '/preview'); },
    deleteCourse: function (id) { return req('/api/teacher/courses/' + encodeURIComponent(id), 'DELETE'); },
    createClass: function (body) { return req('/api/teacher/classes', 'POST', body); },
    patchClass: function (id, body) { return req('/api/teacher/classes/' + id, 'PATCH', body); },
    archiveClass: function (id) { return req('/api/teacher/classes/' + id + '/archive', 'POST', {}); },
    classDetail: function (id) { return req('/api/teacher/classes/' + id); },
    removeMember: function (id, sid) { return req('/api/teacher/classes/' + id + '/members/' + sid, 'DELETE'); },
    resetClassCode: function (id) { return req('/api/teacher/classes/' + id + '/codes', 'POST', {}); },
    assignCourse: function (classId, courseId) { return req('/api/teacher/classes/' + classId + '/courses/' + encodeURIComponent(courseId), 'POST', {}); },
    unassignCourse: function (classId, courseId) { return req('/api/teacher/classes/' + classId + '/courses/' + encodeURIComponent(courseId), 'DELETE'); }
  };
})();

/* ---------- 第四阶段：前端学习行为通用能力 ---------- */
APP.learning = (function () {
  var timer = null;
  var lastActive = Date.now();

  function touch() { lastActive = Date.now(); }
  ['click', 'keydown', 'touchstart', 'scroll', 'pointerdown'].forEach(function (ev) {
    document.addEventListener(ev, touch, { passive: true });
  });

  /* 只有页面可见且最近 5 分钟有操作才上报，后台闲置不会累计学习时长 */
  function heartbeat(courseId) {
    if (document.visibilityState !== 'visible') return Promise.resolve(null);
    if (Date.now() - lastActive > 5 * 60 * 1000) return Promise.resolve(null);
    return APP.api.heartbeat(courseId).catch(function () { return null; });
  }

  function startHeartbeat(courseId) {
    touch();
    if (timer) clearInterval(timer);
    timer = setInterval(function () { heartbeat(courseId); }, 60000);
    heartbeat(courseId);
  }

  function toastReward(res) {
    if (!res) return;
    var parts = [];
    if (res.points_awarded) parts.push('积分 +' + res.points_awarded);
    (res.badges || []).forEach(function (b) { parts.push('解锁徽章「' + b.name + '」'); });
    if (parts.length) APP.ui.toast(parts.join(' · '), { icon: 'star', duration: 2600 });
  }

  /* 把后端真实进度写回本地缓存，页面刷新 / 换浏览器后仍以数据库为准 */
  function hydrateProgress(courseId) {
    return APP.api.loadStudentProgress(courseId).then(function (res) {
      Object.keys(res.tasks || {}).forEach(function (key) {
        var task = res.tasks[key] || {};
        Object.keys(task.items || {}).forEach(function (item) {
          APP.progress.setItem(courseId, key, item, !!task.items[item]);
        });
        APP.progress.setDone(courseId, key, !!task.done);
      });
      return res;
    });
  }

  function refreshTopbar() {
    return APP.api.loadOverview().then(function (res) {
      var p = document.getElementById('topPoints');
      var t = document.getElementById('topToday');
      if (p) p.textContent = APP.fmt.num(res.points || 0);
      if (t) t.textContent = Math.round((res.today_seconds || 0) / 60);
      return res;
    }).catch(function () { return null; });
  }

  return {
    heartbeat: heartbeat,
    startHeartbeat: startHeartbeat,
    toastReward: toastReward,
    hydrateProgress: hydrateProgress,
    refreshTopbar: refreshTopbar
  };
})();

/* ---------- 导航配置 ---------- */
const NAV = {
  student: [
    { key: 'home', label: '学习首页', href: 'student/home.html', icon: 'home' },
    { key: 'courses', label: '单元听说课堂', href: 'student/courses.html', icon: 'book' },
    { key: 'workshop', label: '专项纠偏工坊', href: 'student/workshop.html', icon: 'target' },
    { key: 'assessment', label: '学习测评', href: 'student/assessment.html', icon: 'chart' }
  ],
  teacher: [
    { key: 'dashboard', label: '工作台', href: 'teacher/dashboard.html', icon: 'grid' },
    { key: 'courses', label: '课程管理', href: 'teacher/courses.html', icon: 'book' },
    { key: 'classes', label: '班级管理', href: 'teacher/classes.html', icon: 'users' },
    { key: 'review', label: '录音批阅', href: 'teacher/review.html', icon: 'mic' },
    { key: 'reports', label: '学习数据报表', href: 'teacher/reports.html', icon: 'chart' },
    { key: 'library', label: '素材库', href: 'teacher/library.html', icon: 'folder' }
  ]
};

const BRAND_MARK = `<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor"
  stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <path d="M4 13.5c2.2 0 2.2-5 4.4-5s2.2 8 4.4 8 2.2-6 4.4-6 1.6 3 2.8 3"/></svg>`;

APP.shell = function () {
  const body = document.body;
  const role = body.dataset.role || 'student';
  const active = body.dataset.active || '';
  const bg = body.dataset.bg || role;
  const page = body.dataset.page || '';
  const sub = body.dataset.sub || '';
  const B = body.dataset.base || '';
  /* 当前登录学生（登录页写入；未登录时回落到示例账号） */
  const me = APP.identity.student();

  /* ---- 背景 ---- */
  const bgHost = document.getElementById('bg');
  if (bgHost) {
    bgHost.className = 'bg' + (bg === 'hero' ? ' bg--dark' : '');
    bgHost.innerHTML = `
      <div class="bg__img" style="background-image:url(${B}assets/img/bg/${bg}.jpg)"></div>
      <div class="bg__veil"></div>
      <div class="bg__orb bg__orb--a"></div>
      <div class="bg__orb bg__orb--b"></div>
      <div class="bg__grain"></div>`;
  }

  /* ---- 侧边栏 ---- */
  const sb = document.getElementById('sidebar');
  if (sb) {
    const items = (NAV[role] || []).map((it) => {
      const isT = role === 'teacher';
      return `<a class="nav__item${isT ? ' nav__item--teacher' : ''}${it.key === active ? ' is-active' : ''}"
        href="${B}${it.href}">
        ${APP.icon(it.icon)}<span>${it.label}</span></a>`;
    }).join('');

    const who = role === 'student'
      ? `<div class="who">
           <div class="avatar">${me.initial}</div>
           <div class="who__text">
             <div class="who__name">${me.name}</div>
             <div class="who__meta">${me.cls}</div>
           </div>
         </div>`
      : `<div class="who">
           <div class="avatar avatar--blue">${me.initial}</div>
           <div class="who__text">
             <div class="who__name">${me.name}</div>
             <div class="who__meta">听说课主讲</div>
           </div>
         </div>`;

    const footLink = role === 'student'
      ? `<a class="nav__item" href="${B}login.html" data-logout>${APP.icon('logout')}<span>退出登录</span></a>`
      : `<a class="nav__item" href="${B}teacher/login.html" data-logout>${APP.icon('logout')}<span>退出登录</span></a>`;

    sb.className = 'sidebar';
    sb.innerHTML = `
      <div class="sidebar__panel">
        <a class="brand" href="${B}index.html">
          <span class="brand__mark">${BRAND_MARK}</span>
          <span class="brand__text">
            <span class="brand__name">听说课堂</span>
            <span class="brand__sub">${role === 'student' ? 'STUDENT' : 'TEACHER'} · 听说专项</span>
          </span>
        </a>
        <nav class="nav" aria-label="主导航">
          <div class="nav__label">${role === 'student' ? '学习' : '教学'}</div>
          ${items}
        </nav>
        <div class="sidebar__foot">
          ${who}
          ${footLink}
        </div>
      </div>`;

    const lo = sb.querySelector('[data-logout]');
    if (lo) lo.setAttribute('data-logout', '1');
  }
  /* 退出登录：文档级事件委托，任意页面均可触发真实登出 */
  if (!window.__tsLogoutBound) {
    window.__tsLogoutBound = true;
    document.addEventListener('click', function (e) {
      var el = e.target && e.target.closest ? e.target.closest('[data-logout]') : null;
      if (!el) return;
      e.preventDefault();
      if (APP.auth) APP.auth.logout();
      else { APP.identity.clear(); location.replace('/login.html'); }
    });
  }

  /* ---- 顶栏 ---- */
  const tb = document.getElementById('topbar');
  if (tb) {
    const crumb = `<div class="crumb">
        <a href="${B}${role === 'student' ? 'student/home.html' : 'teacher/dashboard.html'}">${role === 'student' ? '学生端' : '教师端'}</a>
        ${page ? `<span>/</span><b>${page}</b>` : ''}
        ${sub ? `<span>/</span><span>${sub}</span>` : ''}
      </div>`;

    const langBtn = `<button class="lang" data-lang-toggle title="切换语言 / Đổi ngôn ngữ"
        aria-label="切换语言">
        <span data-lang-zh class="is-on">中</span><span data-lang-vi>越</span>
      </button>`;

    const tools = role === 'student'
      ? `<span class="pill pill--gold" title="积分">${APP.icon('star', 13)} <b class="t-num" id="topPoints">0</b></span>
         <span class="pill pill--teal" title="今日有效学习">${APP.icon('flame', 13)} <b class="t-num" id="topToday">0</b> 分钟</span>
         ${langBtn}
         <button class="btn btn--icon btn--sm btn--quiet" data-modal="help" title="帮助">${APP.icon('help', 16)}</button>
         <div class="avatar" title="${me.name} · ${me.cls}">${me.initial}</div>`
      : `${langBtn}
         <button class="btn btn--icon btn--sm btn--quiet topline-trigger" data-modal="messages" title="消息" style="position:relative">
           ${APP.icon('bell', 16)}
           <span id="msgDot" hidden style="position:absolute;top:5px;right:6px;width:6px;height:6px;border-radius:50%;background:var(--coral)"></span>
         </button>
         <button class="btn btn--icon btn--sm btn--quiet" data-modal="help" title="帮助">${APP.icon('help', 16)}</button>
         <div class="avatar avatar--blue" title="${me.name}">${me.initial}</div>`;

    tb.className = 'topbar';
    tb.innerHTML = `${crumb}<div class="topbar__spacer"></div><div class="topbar__tools">${tools}</div>`;

    /* 教师端：按真实待办点亮消息红点 */
    if (role !== 'student') {
      fetch('/api/teacher/notifications', { credentials: 'same-origin' })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (res) {
          const dot = document.getElementById('msgDot');
          if (dot && res && res.unread > 0) {
            dot.hidden = false;
            dot.title = res.unread + ' 条待办';
          }
        })
        .catch(function () {});
    }
  }

  /* ---- 页脚 ---- */
  const ft = document.getElementById('foot');
  if (ft) {
    ft.className = 'foot';
    ft.innerHTML = `
      <span>中文听说课堂 · 面向越南留学生的听说专项训练</span>
      <span class="foot__dot"></span>
      <div class="foot__rules">
        <span>音频优先</span><span>自由选节</span><span>激励仅学生端</span>
      </div>
      <span class="spacer"></span>
      <span>v0.4 · 账号与学习数据已接入后端，禁止使用演示成绩</span>`;
  }

  return { role, active, B };
};

/* ---------- 小工具 ---------- */
APP.fmt = {
  pct: (a, b) => (b ? Math.round((a / b) * 100) : 0),
  num: (n) => n.toLocaleString('zh-CN')
};

APP.$ = (sel, root) => (root || document).querySelector(sel);
APP.$$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

/* 渲染完成后派发 app:ready，供页面脚本接管 */
APP.ready = function (fn) {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => fn(APP.shell()));
  } else {
    fn(APP.shell());
  }
};
