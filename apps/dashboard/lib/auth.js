import { NextResponse } from "next/server";

export function checkAuth(request) {
  const password = request.headers.get("x-password");
  if (password !== process.env.SITE_PASSWORD) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }
  return null;
}
