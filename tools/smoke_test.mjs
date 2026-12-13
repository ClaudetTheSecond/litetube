// Smoke test for LiteTube in headless Chrome (Node 18+, no packages).
//   node tools/smoke_test.mjs <chrome.exe> <site url ending in index.html> <pack.zip>...
// Open the site from a folder WITHOUT a videos/ folder: a videos folder makes every video count as saved.
// Prints JSON: button and banner text, chips, one video per category playing, captions, search, errors,
// and every origin the page contacted (only the site itself and "null" for blob: are allowed).
import { spawn } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [chromePath, site, ...zips] = process.argv.slice(2);
const port = 9400 + Math.floor(Math.random() * 400);
const chrome = spawn(chromePath, ["--headless=new", "--remote-debugging-port=" + port, "--user-data-dir=" + mkdtempSync(join(tmpdir(), "lt-")),
  "--window-size=1400,900", "--autoplay-policy=no-user-gesture-required", "--mute-audio", "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let targets;
for (let i = 0; i < 50 && !targets; i++) { try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); } catch { await sleep(200); } }
const ws = new WebSocket(targets.find((x) => x.type === "page").webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r));
let id = 0; const pending = new Map(); const errors = []; const origins = new Set();
ws.addEventListener("message", (e) => {
  const m = JSON.parse(e.data);
  if (pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  if (m.method === "Runtime.exceptionThrown") errors.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
  if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") errors.push("console: " + m.params.args.map((a) => a.value ?? a.description).join(" "));
  if (m.method === "Network.requestWillBeSent") origins.add(new URL(m.params.request.url).origin);
});
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (x) => { const r = await send("Runtime.evaluate", { expression: x, awaitPromise: true, returnByValue: true }); return r.result.result?.value ?? r.result.exceptionDetails?.exception?.description; };
const waitFor = async (x, ms = 15000) => { const s = Date.now(); while (Date.now() - s < ms) { if (await ev(x)) return true; await sleep(250); } return false; };
await send("Runtime.enable"); await send("Page.enable"); await send("DOM.enable"); await send("Network.enable");
const pick = async (files) => {
  const d = await send("DOM.getDocument");
  const n = await send("DOM.querySelector", { nodeId: d.result.root.nodeId, selector: "#pack-input" });
  await send("DOM.setFileInputFiles", { nodeId: n.result.nodeId, files });
  await sleep(2000);
};
const state = `({btn: document.getElementById('packs-btn').textContent,
  banner: document.getElementById('banner').hidden ? '' : document.getElementById('banner').innerText.split('\\n')[0],
  chips: [...document.querySelectorAll('.chip')].map(c => c.textContent).join(', '),
  side: document.getElementById('side').hidden ? 'hidden' : [...document.querySelectorAll('#side a span')].map(s => s.textContent).join(', '),
  cards: document.querySelectorAll('.feed .card').length})`;
const out = {};
await send("Page.navigate", { url: site + "#/" }); await sleep(1500);
out.empty = await ev(state);
await pick(zips);
out.loaded = await ev(state);
for (const chip of ["gaming", "science", "animation", "cartoons"]) {
  await ev(`location.hash = '#/c/${chip}'`); await sleep(500);
  const href = await ev(`document.querySelector('.feed .card')?.getAttribute('href') || ''`);
  if (!href) { out["play:" + chip] = "no cards"; continue; }
  await ev(`location.hash = ${JSON.stringify(href)}`);
  const ok = await waitFor(`document.querySelector('video.player')?.readyState >= 3`);
  out["play:" + chip] = { href, ok, src: await ev(`document.querySelector('video.player')?.currentSrc.slice(0, 5)`), cc: await ev(`!!document.querySelector('.cc')`) };
}
// Captions on a video that has a caption file.
const capId = await ev(`(LIBRARY.find(v => v.id === 'ParkCons1938') || {}).id || ''`);
await ev(`location.hash = '#/watch/' + encodeURIComponent('Motivati1948')`);
await waitFor(`!!document.querySelector('.cc')`, 8000);
out.captions = await ev(`(() => { const b = document.querySelector('.cc'); if (!b) return 'no CC button';
  const before = b.getAttribute('aria-pressed'); b.click(); const t = document.querySelector('video.player').textTracks[0];
  return { before, after: b.getAttribute('aria-pressed'), mode: t && t.mode, cues: t && t.cues && t.cues.length }; })()`);
await ev(`location.hash = '#/search?q=mario'`); await sleep(600);
out.searchMario = await ev(`[...document.querySelectorAll('.feed .card .title')].slice(0, 3).map(x => x.textContent)`);
out.origins = [...origins];
out.errors = errors;
console.log(JSON.stringify(out, null, 1));
ws.close(); chrome.kill(); process.exit(0);
