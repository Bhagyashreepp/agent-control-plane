const views = [
  ["Agents", "12 active", "Owners, versions, environments, and kill switches"],
  ["Tools", "8 registered", "Risk tiers, endpoints, secrets, and versions"],
  ["Grants", "24 scoped", "Agent-to-tool access by environment"],
  ["Policies", "7 passing", "OPA decisions and policy bundle status"],
  ["Approval queue", "3 pending", "Destructive calls awaiting independent review"],
  ["Access review", "4 unused", "Grants unused for more than 30 days"],
];

const audit = [
  ["build-agent", "github.read_issue", "allow", "hash verified"],
  ["release-agent", "sql.drop_table", "approval", "hash verified"],
  ["support-agent", "email.send", "deny", "hash verified"],
];

export default function Home() {
  return <main>
    <header><div><p className="eyebrow">Governance workspace</p><h1>Agent Control Plane</h1><p className="lede">Every tool call authenticated, authorized, budgeted, and audited.</p></div><button className="primary">Register agent</button></header>
    <section className="status" aria-label="System status"><span><i /> Gateway healthy</span><span>OPA policy v18</span><span>Audit chain verified</span></section>
    <section className="cards" aria-label="Governance views">{views.map(([title, value, description]) => <article key={title}><p className="eyebrow">{title}</p><strong>{value}</strong><p>{description}</p>{title === "Agents" && <button className="danger">Kill switch</button>}</article>)}</section>
    <section className="audit"><div className="section-title"><div><p className="eyebrow">Live audit log</p><h2>Recent decisions</h2></div><button>Verify chain</button></div><table><thead><tr><th>Agent</th><th>Tool</th><th>Decision</th><th>Integrity</th></tr></thead><tbody>{audit.map((row) => <tr key={row.join("")}>{row.map((cell) => <td key={cell}>{cell}</td>)}</tr>)}</tbody></table></section>
  </main>;
}
