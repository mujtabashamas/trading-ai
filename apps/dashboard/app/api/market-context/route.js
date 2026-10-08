import { spawn } from "node:child_process";
import { NextResponse } from "next/server";
import { checkAuth } from "@/lib/auth";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const cache = new Map();
const CACHE_MS = 60_000;
const REQUEST_TIMEOUT_MS = 70_000;

function queryMcp(instrument) {
  return new Promise((resolve, reject) => {
    const proc = spawn(
      process.env.TRADINGVIEW_MCP_UV || "uv",
      ["run", "--with", "tradingview-mcp-server", "python", "scripts/tradingview_mcp_context.py", instrument],
      { cwd: process.cwd(), stdio: ["ignore", "pipe", "pipe"], env: process.env },
    );
    let stdout = "";
    let stderr = "";
    const timeout = setTimeout(() => process.kill("SIGTERM"), REQUEST_TIMEOUT_MS);
    proc.stdout.on("data", (chunk) => { stdout += chunk; });
    proc.stderr.on("data", (chunk) => { stderr += chunk.toString(); });
    proc.on("error", (error) => {
      clearTimeout(timeout);
      reject(error);
    });
    proc.on("close", (code) => {
      clearTimeout(timeout);
      if (code !== 0) {
        reject(new Error(code === null ? "TradingView MCP request timed out" : `TradingView MCP exited (${code})${stderr ? `: ${stderr.slice(-500)}` : ""}`));
        return;
      }
      try {
        resolve(JSON.parse(stdout));
      } catch {
        reject(new Error("TradingView MCP returned an invalid response"));
      }
    });
  });
}

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;

  const instrument = new URL(request.url).searchParams.get("instrument")?.toUpperCase();
  if (!["ZEC", "GOLD"].includes(instrument)) {
    return NextResponse.json({ error: "Instrument must be ZEC or GOLD" }, { status: 400 });
  }

  const cached = cache.get(instrument);
  if (cached && Date.now() - cached.timestamp < CACHE_MS) {
    return NextResponse.json({ ...cached.data, cached: true });
  }

  try {
    const result = await queryMcp(instrument);
    if (result.isError) {
      return NextResponse.json({ error: "The external analysis provider returned an error", detail: result.content }, { status: 502 });
    }
    const data = {
      ...result,
      source: instrument === "ZEC" ? "TradingView MCP · Binance technical analysis" : "TradingView MCP · COMEX metals futures snapshot",
      retrievedAt: new Date().toISOString(),
    };
    cache.set(instrument, { data, timestamp: Date.now() });
    return NextResponse.json(data);
  } catch (error) {
    console.error("External market context unavailable:", error.message);
    return NextResponse.json({ error: "External market context is unavailable. Check that uv can install the TradingView MCP package." }, { status: 502 });
  }
}
