import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import net from "node:net";
import { spawn } from "node:child_process";

const ORIGIN = process.env.DASHBOARD_ORIGIN || "http://127.0.0.1:3000";
const CHROME = process.env.CHROME_PATH || "/opt/google/chrome/chrome";

function envValue(name) {
  const line = requireEnv.split(/\r?\n/).find((row) => row.startsWith(`${name}=`));
  if (!line) throw new Error(`${name} is missing from .env.local`);
  return line.slice(name.length + 1).trim().replace(/^['"]|['"]$/g, "");
}

function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      server.close(() => resolve(port));
    });
  });
}

async function poll(fn, message, timeout = 25_000) {
  const deadline = Date.now() + timeout;
  let last;
  while (Date.now() < deadline) {
    try { if (await fn()) return; } catch (error) { last = error; }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`${message}${last ? `: ${last.message}` : ""}`);
}

class CDP {
  constructor(socket) {
    this.socket = socket;
    this.id = 0;
    this.pending = new Map();
    socket.onmessage = ({ data }) => {
      const message = JSON.parse(data);
      if (!message.id) return;
      const entry = this.pending.get(message.id);
      if (!entry) return;
      this.pending.delete(message.id);
      if (message.error) entry.reject(new Error(message.error.message));
      else entry.resolve(message.result);
    };
  }

  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.socket.send(JSON.stringify({ id, method, params }));
    });
  }

  async value(expression) {
    const result = await this.send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.text || "Browser expression failed");
    return result.result.value;
  }
}

const requireEnv = await readFile(new URL("../.env.local", import.meta.url), "utf8");
const password = envValue("SITE_PASSWORD");
await fetch(`${ORIGIN}/`).then((response) => assert.equal(response.ok, true, "dashboard server is unavailable"));
const authHeaders = { "x-password": password };
if (process.env.SKIP_LIVE_MT5 !== "1") {
  const botStatus = await fetch(`${ORIGIN}/api/bots/status`, { headers: authHeaders }).then((response) => response.json());
  for (const instrument of ["GOLD", "ZEC"]) {
    assert.equal(botStatus[instrument]?.status?.reportVersion, 2, `${instrument} EA reporter is outdated`);
    assert.equal(botStatus[instrument]?.status?.accountMode, "DEMO", `${instrument} EA is not on a demo account`);
    assert.ok(Date.now() - Date.parse(botStatus[instrument]?.status?.updatedAt) < 15_000, `${instrument} EA heartbeat is stale`);
    const market = await fetch(`${ORIGIN}/api/mt5/market?coin=${instrument}&interval=15m&limit=300`, { headers: authHeaders }).then((response) => response.json());
    assert.ok(market.candles?.length >= 56, `${instrument} needs at least 56 completed M15 candles`);
    assert.ok(Date.now() - Date.parse(market.lastReceived) < 15_000, `${instrument} quote bridge heartbeat is stale`);
    for (const [timeframe, minimum] of [["1h", 500], ["1d", 250]]) {
      const history = await fetch(`${ORIGIN}/api/mt5/market?coin=${instrument}&interval=${timeframe}&limit=1000`, { headers: authHeaders }).then((response) => response.json());
      assert.ok(history.candles?.length >= minimum, `${instrument} needs deeper native ${timeframe} broker history`);
      const times = history.candles.map((candle) => candle.time);
      assert.equal(new Set(times).size, times.length, `${instrument} ${timeframe} history contains duplicate timestamps`);
      assert.deepEqual(times, [...times].sort((left, right) => left - right), `${instrument} ${timeframe} history is not chronological`);
    }
  }
  const zecSeconds = await fetch(`${ORIGIN}/api/mt5/market?coin=ZEC&interval=1S&limit=300`, { headers: authHeaders }).then((response) => response.json());
  assert.ok(zecSeconds.candles?.length >= 30, "ZEC second-bar stream has insufficient live history");
}

const port = await freePort();
const profile = await mkdtemp(path.join(tmpdir(), "acme-e2e-"));
const chrome = spawn(CHROME, [
  "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
  `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, "--window-size=1920,1080", "about:blank",
], { stdio: "ignore" });

try {
  let target;
  await poll(async () => {
    const targets = await fetch(`http://127.0.0.1:${port}/json/list`).then((response) => response.json());
    target = targets.find((item) => item.type === "page");
    return Boolean(target?.webSocketDebuggerUrl);
  }, "Chrome DevTools did not start");

  const socket = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });
  const cdp = new CDP(socket);
  await Promise.all([cdp.send("Page.enable"), cdp.send("Runtime.enable")]);

  async function navigate(route) {
    await cdp.send("Page.navigate", { url: `${ORIGIN}${route}` });
    await poll(() => cdp.value("document.readyState === 'complete'"), `Page did not load: ${route}`);
  }

  async function waitText(text, route) {
    await poll(() => cdp.value(`document.body.innerText.toLowerCase().includes(${JSON.stringify(text.toLowerCase())})`), `Missing ${JSON.stringify(text)} on ${route}`);
  }

  async function screenshot(file) {
    const capture = await cdp.send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
    await writeFile(file, Buffer.from(capture.data, "base64"));
  }

  await navigate("/");
  await cdp.value(`sessionStorage.setItem('trading_auth', ${JSON.stringify(JSON.stringify({ pw: password, exp: Date.now() + 3_600_000 }))}); localStorage.setItem('chart-source-zec', 'vantage'); true`);

  await navigate("/binance/zec");
  await waitText("Vantage MT5 · 15M", "/binance/zec");
  await poll(() => cdp.value("document.querySelectorAll('iframe').length > 0"), "ZEC chart iframe did not render");
  assert.equal(await cdp.value("document.documentElement.scrollWidth <= window.innerWidth + 1"), true, "ZEC workspace overflows horizontally");
  assert.equal(await cdp.value("document.body.innerText.includes('No data here')"), false, "ZEC page shows an empty chart error");
  assert.equal(await cdp.value("document.body.innerText.includes('Need at least')"), false, "ZEC indicators lack history");
  await screenshot("/tmp/acme-zec-layout.png");

  await navigate("/bots");
  await waitText("Account audit live", "/bots");
  await waitText("MANUAL", "/bots");
  await cdp.value("history.back(); true");
  await poll(() => cdp.value("location.pathname === '/binance/zec'"), "Browser back did not return to ZEC");
  await waitText("Vantage MT5 · 15M", "ZEC after browser back");
  await poll(() => cdp.value("document.querySelectorAll('iframe').length > 0"), "ZEC chart did not recover after browser back");

  await navigate("/gold");
  await waitText("Technical Indicators", "/gold");
  await poll(() => cdp.value("document.querySelectorAll('iframe').length > 0"), "Gold chart iframe did not render");
  assert.equal(await cdp.value("document.documentElement.scrollWidth <= window.innerWidth + 1"), true, "Gold workspace overflows horizontally");
  assert.equal(await cdp.value("window.scrollX === 0"), true, "Gold workspace retained a horizontal scroll offset");
  const indicatorFits = await cdp.value(`(() => {
    const heading = [...document.querySelectorAll('h3')].find((node) => node.textContent.trim() === 'Technical Indicators');
    if (!heading) return false;
    const panel = heading.parentElement;
    const rect = panel.getBoundingClientRect();
    return rect.left >= 0 && rect.right <= window.innerWidth + 1;
  })()`);
  assert.equal(indicatorFits, true, "Gold technical indicator panel is clipped by the viewport");
  assert.equal(await cdp.value("document.body.innerText.includes('No data here')"), false, "Gold page shows an empty chart error");
  await cdp.value(`(() => {
    const heading = [...document.querySelectorAll('h3')].find((node) => node.textContent.trim() === 'Technical Indicators');
    heading?.parentElement?.scrollIntoView({ block: 'center' });
    return true;
  })()`);
  await screenshot("/tmp/acme-gold-layout.png");

  await navigate("/bots");
  await waitText("Account audit live", "/bots final");
  await screenshot("/tmp/acme-dashboard-e2e.png");
  socket.close();
  console.log("E2E PASS: ZEC chart, browser back recovery, Gold chart, MT5 account audit");
  console.log("Screenshot: /tmp/acme-dashboard-e2e.png");
} finally {
  chrome.kill("SIGTERM");
  await Promise.race([
    new Promise((resolve) => chrome.once("exit", resolve)),
    new Promise((resolve) => setTimeout(resolve, 2_000)),
  ]);
  await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 }).catch(() => {});
}
