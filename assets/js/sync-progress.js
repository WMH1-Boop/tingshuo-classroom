/* 第四阶段：进入学生页面时先用后端真实进度刷新本地缓存（换浏览器/重新登录也能正确显示） */
(function () {
  if (!window.APP || !APP.api || !APP.learning) return;
  var path = location.pathname;
  var id = new URLSearchParams(location.search).get('id');
  var flagKey = 'ts.progress.synced.v4.' + path + '.' + (id || 'all');

  function reloadOnce(done) {
    if (sessionStorage.getItem(flagKey)) return;
    done().then(function () {
      sessionStorage.setItem(flagKey, '1');
      location.reload();
    }).catch(function () {});
  }

  if (/\/student\/(map|speaking)\.html$/.test(path) && id) {
    reloadOnce(function () { return APP.learning.hydrateProgress(id); });
  } else if (/\/student\/courses\.html$/.test(path)) {
    reloadOnce(function () {
      return APP.api.loadOverview().then(function (res) {
        (res.courses || []).forEach(function (c) {
          Object.keys(c.tasks || {}).forEach(function (key) {
            Object.keys(c.tasks[key].items || {}).forEach(function (item) {
              APP.progress.setItem(c.course_id, key, item, !!c.tasks[key].items[item]);
            });
            APP.progress.setDone(c.course_id, key, !!c.tasks[key].done);
          });
        });
        return res;
      });
    });
  }
})();
