import { NextRequest, NextResponse } from "next/server";

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const base = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";
  const headers = new Headers(request.headers); headers.delete("host");
  const response = await fetch(`${base}/${path.join("/")}${request.nextUrl.search}`, { method: request.method, headers, body: request.method === "GET" || request.method === "HEAD" ? undefined : await request.arrayBuffer(), redirect: "manual" });
  return new NextResponse(response.body, { status: response.status, headers: response.headers });
}
export const GET = proxy;
export const POST = proxy;
