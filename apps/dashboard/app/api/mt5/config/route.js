import { NextResponse } from "next/server";
import { checkAuth } from "@/lib/auth";

export const dynamic = "force-dynamic";
export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;
  return NextResponse.json({
    token: process.env.MT5_BRIDGE_TOKEN || null,
    endpoint: "http://127.0.0.1:3000/api/mt5/ingest",
    configured: Boolean(process.env.MT5_BRIDGE_TOKEN),
  });
}
