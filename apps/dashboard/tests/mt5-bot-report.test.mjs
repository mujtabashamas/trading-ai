import test from "node:test";
import assert from "node:assert/strict";
import { normalizeBotPositions, normalizeBotTradeHistory, normalizeDemoTradeHistory } from "../lib/mt5-bot-report.mjs";

test("position reports retain only bounded broker fields and numeric values", () => {
  const rows = normalizeBotPositions([
    { ticket: "42", side: "BUY", lots: "0.01", entry: "2500.1", pnl: "-1.5", private: "ignore" },
    null,
    { ticket: "broken", lots: "NaN" },
  ]);
  assert.deepEqual(rows, [
    { ticket: 42, side: "BUY", lots: 0.01, entry: 2500.1, pnl: -1.5 },
    {},
  ]);
  assert.equal(normalizeBotPositions(Array.from({ length: 25 }, () => ({}))).length, 20);
});

test("deal history is capped and unsafe fields are discarded", () => {
  const rows = normalizeBotTradeHistory([{ ticket: 7, source: "BOT", magic: 76092601, entry: "CLOSE", side: "SELL", price: 98, time: 100, extra: "ignore" }]);
  assert.deepEqual(rows, [{ ticket: 7, source: "BOT", magic: 76092601, entry: "CLOSE", side: "SELL", price: 98, time: 100 }]);
  assert.deepEqual(normalizeBotTradeHistory(null), []);
  assert.equal(normalizeBotTradeHistory(Array.from({ length: 45 }, () => ({}))).length, 40);
});

test("demo history keeps manual source labels and supports a larger audit trail", () => {
  const rows = normalizeDemoTradeHistory([{ ticket: 9, source: "MANUAL", magic: 0, entry: "OPEN", side: "BUY", price: 1542.17, lots: 0.01 }]);
  assert.deepEqual(rows, [{ ticket: 9, source: "MANUAL", magic: 0, entry: "OPEN", side: "BUY", lots: 0.01, price: 1542.17 }]);
  assert.equal(normalizeDemoTradeHistory(Array.from({ length: 90 }, () => ({}))).length, 80);
});
