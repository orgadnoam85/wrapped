#!/usr/bin/env node
// Pictures of the story, to look at before handing it over. Also reports every error the page threw.
//   node look.mjs page.html outdir [--size 1440x900,390x844] [--slides start,tools] [--at 700,2500]   (without --at: the finished slide)
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { delimiter, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [page, out, ...rest] = process.argv.slice(2), opt = (n, d) => { const i = rest.indexOf('--' + n); return i < 0 ? d : rest[i + 1]; };
const sizes = opt('size', '1440x900').split(',').map((s) => s.split('x').map(Number)), times = opt('at', 'end').split(',');
const names = ['chromium', 'google-chrome', 'chromium-browser', 'brave-browser', 'microsoft-edge'], paths = process.env.PATH.split(delimiter);
const browser = names.flatMap((n) => paths.map((p) => join(p, n))).find(existsSync); if (!browser) { console.error('No Chromium browser found.'); process.exit(3); }
mkdirSync(out, { recursive: true }); const home = mkdtempSync(join(tmpdir(), 'look-')), url = pathToFileURL(resolve(page)).href;
const app = spawn(browser, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${home}`, '--hide-scrollbars', '--no-first-run', '--disable-extensions', '--disable-background-networking', '--proxy-server=127.0.0.1:9', '--mute-audio', '--enable-unsafe-swiftshader', 'about:blank'], { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms)); let port; for (let i = 0; i < 100 && !port; i++) { await sleep(100); try { port = readFileSync(join(home, 'DevToolsActivePort'), 'utf8').split('\n')[0]; } catch {} }
const problems = new Set();
async function tab() {
  const t = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json(), ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise((r) => (ws.onopen = r)); let id = 0; const open = new Map();
  ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id) { open.get(d.id)?.(d.result ?? d.error); open.delete(d.id); } else if (d.method === 'Runtime.exceptionThrown') problems.add(d.params.exceptionDetails.exception?.description ?? d.params.exceptionDetails.text); else if (d.method === 'Log.entryAdded' && d.params.entry.level === 'error') problems.add(d.params.entry.text); };
  const send = (method, params = {}) => new Promise((r) => { open.set(++id, r); ws.send(JSON.stringify({ id, method, params })); }); await send('Page.enable'); await send('Runtime.enable'); await send('Log.enable');
  return { send, run: async (code) => (await send('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true })).result?.value };
}
try {
  const probe = await tab(); await probe.send('Page.navigate', { url: url + '#still' }); await sleep(900);
  const all = await probe.run('SLIDES.map((s) => s.id)'), wanted = opt('slides', null)?.split(',') ?? ['cover', ...all], jobs = sizes.flatMap((s) => wanted.flatMap((n) => times.map((t) => [s, n, t])));
  const work = async () => {
    const t = await tab();
    for (let j; (j = jobs.shift());) {
      const [[w, h], name, at] = j; await t.send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: w < h });
      await t.send('Page.navigate', { url: 'about:blank' }); await t.send('Page.navigate', { url: `${url}#${at === 'end' ? 'still&' : ''}${name === 'cover' ? '' : 'slide=' + name}` });
      await t.run('new Promise((r) => { const go = () => (typeof ready !== "undefined" && ready ? r() : setTimeout(go, 20)); go(); })'); await sleep(at === 'end' ? 260 : +at);
      const p = await t.send('Page.captureScreenshot', { format: 'png' }); writeFileSync(join(out, `${name}-${w}x${h}${at === 'end' ? '' : '-' + at}.png`), Buffer.from(p.data, 'base64'));
    }
  };
  await Promise.all(Array.from({ length: 4 }, work)); console.log(`${sizes.length * wanted.length * times.length} pictures in ${out}`); if (problems.size) { console.log('ERRORS'); for (const p of problems) console.log(' ', p); process.exitCode = 1; }
} finally { app.kill(); await sleep(300); rmSync(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); }
