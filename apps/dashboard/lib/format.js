export function formatPnl(val, entryPrice = null, size = null) {
  if (val == null || (typeof val === "number" && Number.isNaN(val))) return "\u2014";
  const sign = val >= 0 ? "+" : "";
  let pctStr = null;
  if (entryPrice != null && size != null && entryPrice > 0 && size > 0) {
    const pct = (val / (entryPrice * size)) * 100;
    pctStr = (pct >= 0 ? "+" : "") + pct.toFixed(2) + "%";
  }
  return pctStr != null ? `${sign}$${val.toFixed(2)} (${pctStr})` : `${sign}$${val.toFixed(2)}`;
}

export function formatPrice(val) {
  if (val == null) return "\u2014";
  if (val >= 1) return `$${val.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  return `$${val.toFixed(10).replace(/0+$/, "").replace(/\.$/, "")}`;
}

export function formatUsd(val) {
  if (val == null) return "\u2014";
  if (val >= 1_000_000_000) return `$${(val / 1_000_000_000).toFixed(2)}B`;
  if (val >= 1_000_000) return `$${(val / 1_000_000).toFixed(2)}M`;
  if (val >= 1_000) return `$${(val / 1_000).toFixed(1)}K`;
  return `$${val.toFixed(2)}`;
}

function pad(n) {
  return String(n).padStart(2, "0");
}

export function formatTime(val) {
  if (!val) return "\u2014";
  const d = new Date(val);

  // UTC
  const utcStr = `${d.toLocaleString("en-US", { month: "short", day: "numeric", timeZone: "UTC" })} ${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`;

  // PKT (UTC+5)
  const pkt = new Date(d.getTime() + 5 * 60 * 60 * 1000);
  const pktStr = `${pad(pkt.getUTCHours())}:${pad(pkt.getUTCMinutes())}`;

  return `${utcStr} UTC / ${pktStr} PKT`;
}
