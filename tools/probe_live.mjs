// 探针：打开线上页面，输出标题/正文长度/控制台错误/失败请求
import { spawn } from 'node:child_process';
import fs from 'node:fs';

const URL_ = process.argv[2] || 'http://49.233.210.164/student/home.html';
const PORT = 9933;
const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';

const extra = (process.env.CHROME_FLAGS || '').split(' ').filter(Boolean);
const chrome = spawn(CHROME, [
  '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
  `--remote-debugging-port=${PORT}`,
  `--user-data-dir=${process.env.TEMP}\\cdp-probe-${PORT}`,
  ...extra,
  'about:blank'
], { stdio: 'ignore' });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  for (let i = 0; i < 80; i++) {
    try { const r = await fetch(`http://127.0.0.1:${PORT}/json/version`); if (r.ok) break; } catch {}
    await sleep(150);
  }
  const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
  const page = list.find((t) => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));

  let id = 0;
  const pending = new Map();
  const events = [];
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
    else if (m.method) events.push(m);
  };
  const send = (method, params = {}) => new Promise((res) => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });

  await send('Runtime.enable');
  await send('Log.enable');
  await send('Network.enable');
  await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: URL_ });
  await sleep(5000);

  const info = await send('Runtime.evaluate', {
    expression: `JSON.stringify({
      url: location.href,
      title: document.title,
      ready: document.readyState,
      bodyLen: document.body ? document.body.innerHTML.length : -1,
      hasApp: typeof window.APP,
      bgDiv: !!document.getElementById('bg'),
      sidebar: !!document.querySelector('#sidebar .side__nav'),
      css: [...document.styleSheets].map(s => s.href ? s.href.split('/').pop() : 'inline').slice(0, 8)
    })`,
    returnByValue: true
  });
  console.log('PAGE:', info.result.result.value);

  const errs = events.filter((e) => e.method === 'Runtime.exceptionThrown');
  console.log('EXCEPTIONS:', errs.length);
  errs.slice(0, 5).forEach((e) => console.log('  !', e.params.exceptionDetails.exception?.description?.split('\n')[0] || e.params.exceptionDetails.text));

  const logs = events.filter((e) => e.method === 'Log.entryAdded' && e.params.entry.level === 'error');
  console.log('CONSOLE ERRORS:', logs.length);
  logs.slice(0, 6).forEach((l) => console.log('  !', l.params.entry.text, l.params.entry.url || ''));

  const failed = events.filter((e) => e.method === 'Network.loadingFailed');
  console.log('FAILED REQUESTS:', failed.length);
  failed.slice(0, 6).forEach((f) => console.log('  !', f.params.errorText, f.params.blockedReason || ''));

  ws.close();
  chrome.kill();
  process.exit(0);
})();
