import fs from "node:fs/promises";
import path from "node:path";

const DATA_DIR = path.join(process.cwd(), ".data");
const NATIVE_TIMEFRAMES = ["5m", "15m", "1h", "4h", "1d"];
const emptyStore = () => ({ quote: null, currentSecond: null, seconds: [], bars: [], timeframes: {} });
const stores = new Map();
let queue = Promise.resolve();

function pathsFor(instrument) {
  const suffix = instrument === "GOLD" ? "" : `-${instrument.toLowerCase()}`;
  return {
    bars: path.join(DATA_DIR, `mt5${suffix}-bars.json`),
    live: path.join(DATA_DIR, `mt5${suffix}-live.json`),
    seconds: path.join(DATA_DIR, `mt5${suffix}-seconds.jsonl`),
  };
}

function timeframePath(instrument, timeframe) {
  const instrumentSuffix = instrument === "GOLD" ? "" : `-${instrument.toLowerCase()}`;
  return path.join(DATA_DIR, `mt5${instrumentSuffix}-${timeframe}-bars.json`);
}

async function writeAtomic(file, contents) {
  const temp = `${file}.tmp`;
  await fs.writeFile(temp, contents);
  await fs.rename(temp, file);
}

async function loadStore(instrument = "GOLD") {
  if (stores.has(instrument)) return stores.get(instrument);
  const paths = pathsFor(instrument);
  await fs.mkdir(DATA_DIR, { recursive: true });
  const loaded = emptyStore();
  try { loaded.bars = JSON.parse(await fs.readFile(paths.bars, "utf8")); } catch { /* first run */ }
  loaded.timeframes["1m"] = loaded.bars;
  for (const timeframe of NATIVE_TIMEFRAMES) {
    try { loaded.timeframes[timeframe] = JSON.parse(await fs.readFile(timeframePath(instrument, timeframe), "utf8")); }
    catch { loaded.timeframes[timeframe] = []; }
  }
  try {
    const live = JSON.parse(await fs.readFile(paths.live, "utf8"));
    loaded.quote = live.quote || null;
    loaded.currentSecond = live.currentSecond || null;
  } catch { /* first run */ }
  try {
    const lines = (await fs.readFile(paths.seconds, "utf8")).trim().split("\n").filter(Boolean).slice(-100_000);
    loaded.seconds = lines.map((line) => JSON.parse(line));
  } catch { /* first run */ }
  stores.set(instrument, loaded);
  return loaded;
}

export async function writeMt5Snapshot(payload) {
  const instrument = payload.instrument || "GOLD";
  const paths = pathsFor(instrument);
  const operation = queue.then(async () => {
    const current = await loadStore(instrument);
    current.quote = { ...payload.quote, symbol: payload.symbol, digits: payload.digits, point: payload.point, tickSize: payload.tickSize, tickValue: payload.tickValue, contractSize: payload.contractSize, receivedAt: Date.now() };
    let barsChanged = false;
    if ((payload.bars || []).length >= 100) {
      current.bars = [...payload.bars].sort((a, b) => a.time - b.time).slice(-5000);
      barsChanged = true;
    } else for (const bar of payload.bars || []) {
      const index = current.bars.findIndex((item) => item.time === bar.time);
      if (index < 0) { current.bars.push(bar); barsChanged = true; }
      else if (JSON.stringify(current.bars[index]) !== JSON.stringify(bar)) { current.bars[index] = bar; barsChanged = true; }
    }
    if (barsChanged) {
      current.bars.sort((a, b) => a.time - b.time);
      current.bars = current.bars.slice(-5000);
      await writeAtomic(paths.bars, JSON.stringify(current.bars));
      current.timeframes["1m"] = current.bars;
    }

    for (const timeframe of NATIVE_TIMEFRAMES) {
      const incoming = payload.histories?.[timeframe];
      if (!Array.isArray(incoming) || incoming.length === 0) continue;
      current.timeframes[timeframe] = [...incoming].sort((a, b) => a.time - b.time).slice(-5000);
      await writeAtomic(timeframePath(instrument, timeframe), JSON.stringify(current.timeframes[timeframe]));
    }

    for (const bar of payload.seconds || []) {
      if (!current.currentSecond) { current.currentSecond = bar; continue; }
      if (bar.time === current.currentSecond.time) current.currentSecond = bar;
      else if (bar.time > current.currentSecond.time) {
        const closed = current.currentSecond;
        current.seconds.push(closed);
        if (current.seconds.length > 100_000) current.seconds = current.seconds.slice(-100_000);
        await fs.appendFile(paths.seconds, `${JSON.stringify(closed)}\n`);
        current.currentSecond = bar;
      }
    }
    await writeAtomic(paths.live, JSON.stringify({ quote: current.quote, currentSecond: current.currentSecond }));
    return current;
  });
  queue = operation.catch(() => {});
  return operation;
}

export async function getMt5Market(instrument = "GOLD") {
  return loadStore(instrument);
}

export function makeBars(data, intervalSeconds, from, to, limit, timeframe = null) {
  if (intervalSeconds < 60) {
    const buckets = new Map();
    const seconds = data.currentSecond ? [...data.seconds, data.currentSecond] : data.seconds;
    for (const sample of seconds) {
      const time = Math.floor(sample.time / intervalSeconds) * intervalSeconds;
      if ((from != null && time < from) || (to != null && time > to)) continue;
      const bucket = buckets.get(time);
      if (!bucket) buckets.set(time, { time, open: sample.open, high: sample.high, low: sample.low, close: sample.close, volume: sample.volume || 0 });
      else { bucket.high = Math.max(bucket.high, sample.high); bucket.low = Math.min(bucket.low, sample.low); bucket.close = sample.close; bucket.volume += sample.volume || 0; }
    }
    return [...buckets.values()].slice(-limit);
  }
  const native = timeframe && timeframe !== "1m" ? data.timeframes?.[timeframe] : null;
  if (native?.length) {
    return native.filter((candle) => (from == null || candle.time >= from) && (to == null || candle.time <= to)).slice(-limit);
  }
  const bars = new Map();
  for (const candle of data.bars) {
    const time = Math.floor(candle.time / intervalSeconds) * intervalSeconds;
    if ((from != null && time < from) || (to != null && time > to)) continue;
    const bucket = bars.get(time);
    if (!bucket) bars.set(time, { ...candle, time });
    else { bucket.high = Math.max(bucket.high, candle.high); bucket.low = Math.min(bucket.low, candle.low); bucket.close = candle.close; bucket.volume += candle.volume || 0; }
  }
  return [...bars.values()].slice(-limit);
}
