import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { readFile } from "node:fs/promises";
import test from "node:test";

test("dashboard contains every required governance component", async () => {
  const source = await readFile(new URL("../app/page.tsx", import.meta.url), "utf8");
  for (const label of ["Agents", "Tools", "Grants", "Policies", "Live audit log", "Approval queue", "Kill switch", "Access review", "Verify chain", "Log out", "Signed out"]) assert.match(source, new RegExp(label));
  assert.match(source, /data\.identity\.name/);
  assert.match(source, /data\.identity\.roles/);
  assert.match(source, /\/auth\/logout/);
});

test("dashboard contains no hardcoded sample metrics or audit rows", async () => {
  const source = await readFile(new URL("../app/page.tsx", import.meta.url), "utf8");
  for (const sample of ["12 active", "8 registered", "24 scoped", "3 pending", "OPA policy v18", "build-agent", "release-agent", "support-agent"]) {
    assert.doesNotMatch(source, new RegExp(sample.replaceAll(" ", "\\s+"), "i"));
  }
  assert.match(source, /fetch\(/);
  assert.match(source, /No agents registered/);
  assert.match(source, /No audit decisions recorded/);
});

test("production dashboard serves an end-to-end response", async () => {
  const server = spawn("node", [".next/standalone/server.js"], { cwd: new URL("..", import.meta.url), env: { ...process.env, PORT: "3210", HOSTNAME: "127.0.0.1" }, stdio: ["ignore", "pipe", "pipe"] });
  let diagnostics = "";
  server.stdout.on("data", (chunk) => { diagnostics += chunk; });
  server.stderr.on("data", (chunk) => { diagnostics += chunk; });
  try {
    let response;
    let responseBody = "";
    for (let attempt = 0; attempt < 40; attempt += 1) {
      try {
        response = await fetch("http://127.0.0.1:3210");
        responseBody = await response.text();
        if (response.status === 200) break;
      } catch {}
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    assert.equal(response?.status, 200, `standalone server response: ${responseBody}\n${diagnostics}`);
    assert.match(responseBody, /Agent Control Plane/);
  } finally { server.kill("SIGTERM"); }
});
