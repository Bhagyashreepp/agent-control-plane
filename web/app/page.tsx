"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

type Named = { id: string; name: string };
type Dashboard = {
  identity: { name: string; roles: string[] };
  agents: (Named & { revoked: boolean })[];
  tools: (Named & { version: number | null })[];
  grants: { id: string; agent: string; tool: string; environment: string }[];
  policies: (Named & { version: number; active: boolean })[];
  approvals: { id: string; agent: string; tool: string; status: string; expires_at: string }[];
  audit: { id: string; agent: string | null; tool: string | null; decision: string; policy_version: string; created_at: string }[];
  unused_grants: { id: string; agent: string; tool: string }[];
  audit_valid: boolean;
};

async function request(path: string, init?: RequestInit) {
  const response = await fetch(`/api/control-plane${path}`, { ...init, headers: { "Content-Type": "application/json", ...init?.headers } });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail ?? `Request failed (${response.status})`);
  return body;
}

function Empty({ children }: { children: string }) { return <p className="empty">{children}</p>; }

export default function Home() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [agentName, setAgentName] = useState("");
  const [toolName, setToolName] = useState("");
  const [risk, setRisk] = useState("destructive");
  const [credentials, setCredentials] = useState<{ agent_id: string; client_id: string; client_secret: string } | null>(null);
  const [signedOut, setSignedOut] = useState(false);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try { setData(await request("/dashboard")); }
    catch (cause) {
      const message = cause instanceof Error ? cause.message : "Unable to load dashboard";
      if (message === "authentication required") window.location.assign("http://localhost:8000/auth/login");
      else setError(message);
    }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    // URL state is only available after hydration.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (new URLSearchParams(window.location.search).get("signed_out") === "1") setSignedOut(true);
    else void load();
  }, [load]);

  async function logout() {
    setError("");
    try {
      const result = await request("/auth/logout", { method: "POST" });
      setData(null); setSignedOut(true);
      window.location.assign(result.logout_url);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Logout failed"); }
  }

  async function act(label: string, operation: () => Promise<unknown>) {
    setError(""); setNotice("");
    try { await operation(); setNotice(label); await load(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Action failed"); }
  }

  async function registerAgent(event: FormEvent) {
    event.preventDefault();
    await act("Agent registered", async () => {
      const agent = await request("/registry/agents", { method: "POST", body: JSON.stringify({ name: agentName }) });
      await request(`/registry/agents/${agent.id}/versions`, { method: "POST", body: JSON.stringify({ environment: "dev" }) });
      const client_id = `web-${crypto.randomUUID()}`;
      const created = await request(`/registry/agents/${agent.id}/credentials`, { method: "POST", body: JSON.stringify({ client_id }) });
      await request(`/registry/agents/${agent.id}/budget`, { method: "POST", body: JSON.stringify({}) });
      setCredentials({ agent_id: agent.id, client_id: created.client_id, client_secret: created.client_secret });
      setAgentName("");
    });
  }

  async function registerTool(event: FormEvent) {
    event.preventDefault();
    await act("Tool registered", async () => {
      const tool = await request("/registry/tools", { method: "POST", body: JSON.stringify({ name: toolName }) });
      const endpoint = risk === "destructive" ? "mock://sql.drop_table" : `mock://${toolName}`;
      await request(`/registry/tools/${tool.id}/versions`, { method: "POST", body: JSON.stringify({ risk_tier: risk, endpoint }) });
      setToolName("");
    });
  }

  async function callDestructive() {
    if (!credentials) throw new Error("Register an agent in this browser before calling a tool");
    const { client_id, client_secret } = credentials;
    const token = await request("/token", { method: "POST", body: JSON.stringify({ client_id, client_secret }) });
    const tool = (document.querySelector("#grant-tool") as HTMLSelectElement).selectedOptions[0]?.text;
    if (!tool) throw new Error("Select a tool before calling");
    const response = await fetch("/api/gateway/call", { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token.access_token}` }, body: JSON.stringify({ tool, args: { table: "e2e_records" } }) });
    const body = await response.json();
    if (!response.ok && response.status !== 202) throw new Error(body.detail ?? "Tool call failed");
    setNotice(body.approval_id ? `Approval requested: ${body.approval_id}` : "Tool call completed");
    await load();
  }

  if (signedOut) return <main><div className="state signed-out"><p className="eyebrow">Session ended</p><h1>Signed out</h1><p>Your application and Keycloak SSO sessions have ended.</p><a className="button primary" href="http://localhost:8000/auth/login">Sign in with Keycloak</a></div></main>;
  if (loading && !data) return <main><p className="state">Loading governance data…</p></main>;
  if (!data) return <main><div className="state error"><p>{error}</p><button onClick={load}>Retry</button></div></main>;

  return <main>
    <header><div><p className="eyebrow">Governance workspace</p><h1>Agent Control Plane</h1><p className="lede">Every tool call authenticated, authorized, budgeted, and audited.</p></div><div className="account"><span><strong>{data.identity.name}</strong><small>{data.identity.roles.join(", ")}</small></span><button onClick={load}>Refresh</button><button onClick={() => void logout()}>Log out</button></div></header>
    <section className="status" aria-label="System status"><span><i /> API connected</span><span>Audit chain {data.audit_valid ? "verified" : "invalid"}</span></section>
    {error && <p role="alert" className="banner error">{error}</p>}{notice && <p role="status" className="banner success">{notice}</p>}
    <section className="forms">
      <form onSubmit={registerAgent}><h2>Register agent</h2><label>Name<input aria-label="Agent name" value={agentName} onChange={(e) => setAgentName(e.target.value)} required /></label><button className="primary">Register agent</button></form>
      <form onSubmit={registerTool}><h2>Register tool</h2><label>Name<input aria-label="Tool name" value={toolName} onChange={(e) => setToolName(e.target.value)} required /></label><label>Risk<select aria-label="Risk tier" value={risk} onChange={(e) => setRisk(e.target.value)}><option>read</option><option>write</option><option>destructive</option><option>external</option></select></label><button className="primary">Register tool</button></form>
    </section>
    <section className="cards" aria-label="Governance views">
      <article><p className="eyebrow">Agents</p><strong>{data.agents.length}</strong>{data.agents.length === 0 ? <Empty>No agents registered.</Empty> : <ul>{data.agents.map((agent) => <li key={agent.id}>{agent.name} {agent.revoked ? "(revoked)" : <button className="danger" onClick={() => void act("Agent revoked", () => request(`/agents/${agent.id}/revoke`, { method: "POST" }))}>Kill switch</button>}</li>)}</ul>}</article>
      <article><p className="eyebrow">Tools</p><strong>{data.tools.length}</strong>{data.tools.length === 0 ? <Empty>No tools registered.</Empty> : <ul>{data.tools.map((tool) => <li key={tool.id}>{tool.name} · v{tool.version ?? "—"}</li>)}</ul>}</article>
      <article><p className="eyebrow">Grants</p><strong>{data.grants.length}</strong>{data.grants.length === 0 ? <Empty>No grants configured.</Empty> : <ul>{data.grants.map((grant) => <li key={grant.id}>{grant.agent} → {grant.tool} ({grant.environment})</li>)}</ul>}</article>
      <article><p className="eyebrow">Policies</p><strong>{data.policies.length}</strong>{data.policies.length === 0 ? <Empty>No database policies configured.</Empty> : <ul>{data.policies.map((policy) => <li key={policy.id}>{policy.name} · v{policy.version} · {policy.active ? "active" : "inactive"}</li>)}</ul>}</article>
      <article><p className="eyebrow">Approval queue</p><strong>{data.approvals.length}</strong>{data.approvals.length === 0 ? <Empty>No pending approvals.</Empty> : <ul>{data.approvals.map((approval) => <li key={approval.id}>{approval.agent} → {approval.tool}<span className="actions"><button onClick={() => void act("Approval approved", () => request(`/approvals/${approval.id}/decision`, { method: "POST", body: JSON.stringify({ decision: "approved" }) }))}>Approve</button><button onClick={() => void act("Approval rejected", () => request(`/approvals/${approval.id}/decision`, { method: "POST", body: JSON.stringify({ decision: "rejected" }) }))}>Reject</button></span></li>)}</ul>}</article>
      <article><p className="eyebrow">Access review</p><strong>{data.unused_grants.length}</strong>{data.unused_grants.length === 0 ? <Empty>No unused grants.</Empty> : <ul>{data.unused_grants.map((grant) => <li key={grant.id}>{grant.agent} → {grant.tool}</li>)}</ul>}</article>
    </section>
    <section className="workflow"><h2>Governed call</h2><div className="row"><label>Agent<select aria-label="Grant agent" id="grant-agent">{data.agents.filter((row) => !row.revoked).map((row) => <option value={row.id} key={row.id}>{row.name}</option>)}</select></label><label>Tool<select aria-label="Grant tool" id="grant-tool">{data.tools.map((row) => <option value={row.id} key={row.id}>{row.name}</option>)}</select></label><button onClick={() => { const agent_id = (document.querySelector("#grant-agent") as HTMLSelectElement).value; const tool_id = (document.querySelector("#grant-tool") as HTMLSelectElement).value; void act("Grant created", () => request("/grants", { method: "POST", body: JSON.stringify({ agent_id, tool_id, environment: "dev" }) })); }}>Create grant</button><button onClick={() => void act("Approval requested", callDestructive)}>Call sql.drop_table</button></div></section>
    <section className="audit"><div className="section-title"><div><p className="eyebrow">Live audit log</p><h2>Recent decisions</h2></div><button onClick={() => void act("Audit chain verified", () => request("/audit/verify", { method: "POST" }))}>Verify chain</button></div>{data.audit.length === 0 ? <Empty>No audit decisions recorded.</Empty> : <table><thead><tr><th>Agent</th><th>Tool</th><th>Decision</th><th>Policy</th><th>Time</th></tr></thead><tbody>{data.audit.map((row) => <tr key={row.id}><td>{row.agent ?? "Unknown"}</td><td>{row.tool ?? "Unknown"}</td><td>{row.decision}</td><td>{row.policy_version}</td><td>{new Date(row.created_at).toLocaleString()}</td></tr>)}</tbody></table>}</section>
  </main>;
}
