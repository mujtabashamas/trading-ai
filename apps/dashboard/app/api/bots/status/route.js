import { NextResponse } from "next/server";
import { checkAuth } from "@/lib/auth";
import { getBotStore, hasFreshDemoHeartbeat, updateBot } from "@/lib/demo-bots";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;
  const store = await getBotStore();
  for (const instrument of ["GOLD", "ZEC"]) {
    if (store[instrument].enabled && !hasFreshDemoHeartbeat(store[instrument])) {
      await updateBot(instrument, { enabled: false });
    }
  }
  return NextResponse.json(await getBotStore());
}
