import http from "k6/http";
import { check } from "k6";
import { Trend } from "k6/metrics";

const directLatency = new Trend("direct_latency", true);
const gatewayLatency = new Trend("gateway_latency", true);
const stageNames = ["jwt", "redis", "db_resolve", "budget", "opa", "audit", "upstream"];
const stageMetrics = Object.fromEntries(
  stageNames.map((name) => [name, new Trend(`stage_${name}`, true)]),
);

export const options = {
  vus: 5,
  duration: "10s",
  thresholds: {
    checks: ["rate==1"],
    http_req_failed: ["rate==0"],
  },
};

const directUrl = __ENV.DIRECT_URL || "http://host.docker.internal:8090/github.read_issue";
const gatewayUrl = __ENV.GATEWAY_URL || "http://host.docker.internal:8001/call";
const tokenUrl = __ENV.TOKEN_URL || "http://host.docker.internal:8000/token";

export default function () {
  const direct = http.post(directUrl, JSON.stringify({ number: 7 }), {
    headers: { "Content-Type": "application/json" },
  });
  const tokenResponse = http.post(
    tokenUrl,
    JSON.stringify({ client_id: __ENV.CLIENT_ID, client_secret: __ENV.CLIENT_SECRET }),
    { headers: { "Content-Type": "application/json" } },
  );
  const token = tokenResponse.json("access_token");
  const gateway = http.post(
    gatewayUrl,
    JSON.stringify({ tool: __ENV.TOOL_NAME, args: { number: 7 } }),
    {
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
    },
  );
  directLatency.add(direct.timings.duration);
  gatewayLatency.add(gateway.timings.duration);
  const serverTiming = gateway.headers["Server-Timing"] || "";
  for (const item of serverTiming.split(",")) {
    const match = item.trim().match(/^([a-z_]+);dur=([0-9.]+)$/);
    if (match && stageMetrics[match[1]]) stageMetrics[match[1]].add(Number(match[2]));
  }
  check(direct, { "direct healthy": (response) => response.status === 200 });
  check(tokenResponse, { "token issued": (response) => response.status === 200 });
  check(gateway, { "full gateway call healthy": (response) => response.status === 200 });
}
