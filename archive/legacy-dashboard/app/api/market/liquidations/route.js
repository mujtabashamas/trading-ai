import { NextResponse } from "next/server";
import { checkAuth } from "@/lib/auth";
import { ensureStream, getStreamState } from "@/lib/liqStream";

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;

  // Start the server-side stream if not already running
  ensureStream();

  const state = getStreamState();
  return NextResponse.json(state);
}
