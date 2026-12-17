// 用有头 Chrome 打开线上地址并截图，确认普通浏览器里的真实表现
import { spawn } from 'node:child_process';

const URL_ = process.argv[2] || 'http://49.233.210.164/';
const OUT = process.argv[3] || 'headed.png';
const PORT = 9944;
const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';

const chrome = spawn(CHROME, [
  `--remote-debugging-port=${PORT}`,
  `--user-data-dir=${process.env.TEMP}\\cdp-headed-${PORT}`,
  '--no-first-run', '--no-default-browser-check',
  '--window-size=1440,900', '--window-position=40,40',
  'about:blank'
], { stdio: 'ignore', detached: false });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  for (let i = 0; i < 90; i++) {
    try { const r = await fetch(`http://127.0.0.1:${PORT}/json/version`); if (r.ok) break; } catch {}
    await sleep(200);
  }
  const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
  const page = list.find((t) => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));

  let id = 0;
  const pending = new Map();
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  };
  const send = (method, params = {}) => new Promise((res) => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });

  await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: URL_ });
  await sleep(6000);

  const info = await send('Runtime.evaluate', {
    expression: `JSON.stringify({url: location.href, title: document.title, bodyLen: document.body ? document.body.innerHTML.length : -1})`,
    returnByValue: true
  });
  console.log('HEADED:', info.result.result.value);

  const shot = await send('Page.captureScreenshot', { format: 'png' });
  const fs = await import('node:fs');
  fs.writeFileSync(OUT, Buffer.from(shot.result.data, 'base64'));
  console.log('SAVED:', OUT);

  ws.close();
  try { chrome.kill(); } catch {}
  process.exit(0);
})();
