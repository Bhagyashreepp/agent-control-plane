import { NextRequest, NextResponse } from "next/server";

export async function POST(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const base = process.env.GATEWAY_INTERNAL_URL ?? "http://127.0.0.1:8001";
  const headers = new Headers(request.headers); headers.delete("host");
  const response = await fetch(`${base}/${path.join("/")}`, { method: "POST", headers, body: await request.arrayBuffer() });
  return new NextResponse(response.body, { status: response.status, headers: response.headers });
}
