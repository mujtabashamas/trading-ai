const POSITION_FIELDS = { ticket: "number", source: "text", magic: "number", side: "text", lots: "number", entry: "number", stop: "number", target: "number", pnl: "number", time: "number" };
const DEAL_FIELDS = { ticket: "number", positionId: "number", source: "text", magic: "number", side: "text", entry: "text", lots: "number", price: "number", pnl: "number", commission: "number", swap: "number", time: "number" };

function cleanRows(rows, fields, limit) {
  if (!Array.isArray(rows)) return [];
  return rows.slice(0, limit).filter((row) => row && typeof row === "object" && !Array.isArray(row)).map((row) => {
    const safe = {};
    for (const [key, type] of Object.entries(fields)) {
      const value = row[key];
      if (type === "text" && value != null) safe[key] = String(value).slice(0, 24);
      else if (value !== null && value !== "" && Number.isFinite(Number(value))) safe[key] = Number(value);
    }
    return safe;
  });
}

export function normalizeBotPositions(rows) { return cleanRows(rows, POSITION_FIELDS, 20); }
export function normalizeBotTradeHistory(rows) { return cleanRows(rows, DEAL_FIELDS, 40); }
export function normalizeDemoPositions(rows) { return cleanRows(rows, POSITION_FIELDS, 40); }
export function normalizeDemoTradeHistory(rows) { return cleanRows(rows, DEAL_FIELDS, 80); }
