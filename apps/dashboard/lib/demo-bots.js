import fs from "node:fs/promises";
import path from "node:path";

const FILE = path.join(process.cwd(), ".data", "demo-bots.json");
const initial = () => ({
  GOLD: { enabled: false, riskPercent: 0.25, maxDailyLossPercent: 1, maxTradesPerDay: 3, status: null, history: [] },
  ZEC: { enabled: false, riskPercent: 0.25, maxDailyLossPercent: 1, maxTradesPerDay: 3, status: null, history: [] },
});
let cache;
let writes = Promise.resolve();

export function hasFreshDemoHeartbeat(bot, now = Date.now()) {
  const updatedAt = Date.parse(bot?.status?.updatedAt || "");
  const age = now - updatedAt;
  return bot?.status?.accountMode === "DEMO" && Number.isFinite(age) && age >= 0 && age <= 10_000;
}

export async function getBotStore() {
  if (cache) return cache;
  try {
    const saved = JSON.parse(await fs.readFile(FILE, "utf8"));
    const defaults = initial();
    cache = Object.fromEntries(Object.keys(defaults).map((key) => [key, { ...defaults[key], ...(saved[key] || {}) }]));
  } catch { cache = initial(); }
  return cache;
}

async function save(store) {
  await fs.mkdir(path.dirname(FILE), { recursive: true });
  const tmp = `${FILE}.tmp`;
  await fs.writeFile(tmp, JSON.stringify(store));
  await fs.rename(tmp, FILE);
}

export async function updateBot(instrument, update) {
  const operation = writes.then(async () => {
    const store = await getBotStore();
    store[instrument] = { ...store[instrument], ...update };
    await save(store);
    return store[instrument];
  });
  writes = operation.catch(() => {});
  return operation;
}

export async function appendBotEvent(instrument, event) {
  const store = await getBotStore();
  const previous = store[instrument].history || [];
  return updateBot(instrument, { history: [...previous, event].slice(-200) });
}
