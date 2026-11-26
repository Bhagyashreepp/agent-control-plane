import http from "k6/http";
import { check } from "k6";
import { Trend } from "k6/metrics";

const directLatency = new Trend("direct_latency", true);
const gatewayLatency = new Trend("gateway_latency", true);

export const options = {
  vus: 5,
  duration: "10s",
  thresholds: {
    checks: ["rate==1"],
    http_req_failed: ["rate==0"],
  },
};

const directUrl = __ENV.DIRECT_URL || "http://host.docker.internal:8000/health";
const gatewayUrl = __ENV.GATEWAY_URL || "http://host.docker.internal:8001/health";

export default function () {
  const direct = http.get(directUrl);
  const gateway = http.get(gatewayUrl);
  directLatency.add(direct.timings.duration);
  gatewayLatency.add(gateway.timings.duration);
  check(direct, { "direct healthy": (response) => response.status === 200 });
  check(gateway, { "gateway healthy": (response) => response.status === 200 });
}

