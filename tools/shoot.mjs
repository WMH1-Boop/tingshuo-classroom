/**
 * shoot.mjs —— 用 CDP 精确模拟设备截图（解决 --window-size 受系统 DPI 缩放影响的问题）
 *
 * 用法:
 *   node tools/shoot.mjs <url> <out.png> [width] [height] [dsf] [mobile:0|1] [full:0|1]
 * 例:
 *   node tools/shoot.mjs http://127.0.0.1:8123/student/home.html shot.png 390 844 3 1
 *   node tools/shoot.mjs http://127.0.0.1:8123/index.html shot.png 1440 900 1 0
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const [url, out, w, h, dsf, mobile, full] = process.argv.slice(2);
if (!url || !out) {
  console.error('usage: node shoot.mjs <url> <out.png> [w] [h] [dsf] [mobile] [full]');
  process.exit(1);
}

const W = Number(w || 390);
const H = Number(h || 844);
const DSF = Number(dsf || 2);
const MOBILE = mobile === undefined ? 1 : Number(mobile);
const FULL = Number(full || 0);

const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const PORT = 9333 + Math.floor(Math.random() * 300);
const profile = path.join(__dirname, '_cdp' + PORT);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitPort() {
  for (let i = 0; i < 60; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PORT}/json/version`);
      if (r.ok) return await r.json();
    } catch (e) { /* not ready */ }
    await sleep(120);
  }
  throw new Error('devtools port timeout');
}

const extraFlags = (process.env.CHROME_FLAGS || '').split(' ').filter(Boolean);

const chrome = spawn(CHROME, [
  '--headless=new',
  ...extraFlags,
  '--disable-gpu',
  '--hide-scrollbars',
  '--no-first-run',
  '--no-default-browser-check',
  `--remote-debugging-port=${PORT}`,
  `--user-data-dir=${profile}`,
  'about:blank'
], { stdio: 'ignore' });

let ws;
try {
  await waitPort();
  const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
  const page = list.find((t) => t.type === 'page');
  if (!page) throw new Error('no page target');

  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

  let id = 0;
  const pending = new Map();
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? reject(new Error(msg.method + ': ' + msg.error.message)) : resolve(msg.result);
    }
  };
  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      const i = ++id;
      pending.set(i, { resolve, reject });
      ws.send(JSON.stringify({ id: i, method, params }));
    });

  await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', {
    width: W, height: H, deviceScaleFactor: DSF, mobile: !!MOBILE,
    screenWidth: W, screenHeight: H,
    screenOrientation: { angle: 0, type: 'portraitPrimary' }
  });
  await send('Emulation.setTouchEmulationEnabled', { enabled: !!MOBILE, maxTouchPoints: 5 });
  await send('Emulation.setEmulatedMedia', {
    features: [{ name: 'prefers-reduced-motion', value: 'reduce' }]
  });

  await send('Page.navigate', { url });
  await sleep(2600);

  let clip;
  if (FULL) {
    const m = await send('Page.getLayoutMetrics');
    const cs = m.cssContentSize || m.contentSize;
    clip = { x: 0, y: 0, width: Math.round(cs.width), height: Math.round(cs.height), scale: 1 };
  }

  const shot = await send('Page.captureScreenshot', {
    format: 'png',
    captureBeyondViewport: !!FULL,
    ...(clip ? { clip } : {})
  });

  fs.writeFileSync(out, Buffer.from(shot.data, 'base64'));
  console.log('OK ' + path.basename(out) + '  ' + W + 'x' + H + ' @' + DSF + 'x  mobile=' + MOBILE +
    '  ' + Math.round(fs.statSync(out).size / 1024) + 'KB');
} catch (err) {
  console.error('FAIL ' + (err && err.message ? err.message : err));
  process.exitCode = 1;
} finally {
  try { ws && ws.close(); } catch (e) { /* ignore */ }
  chrome.kill();
  await sleep(200);
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch (e) { /* ignore */ }
}
