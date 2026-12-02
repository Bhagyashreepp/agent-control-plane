import { expect, Page, test } from "@playwright/test";

async function login(page: Page, username: string, password: string) {
  await page.goto("http://localhost:8000/auth/login");
  await page.locator("#username").fill(username);
  await page.locator("#password").fill(password);
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page).toHaveURL("http://localhost:3000/");
  const cookies = await page.context().cookies(page.url());
  expect(cookies).toContainEqual(expect.objectContaining({
    name: "session",
    value: expect.stringMatching(/.+/),
    httpOnly: true,
  }));
  await expect(page.getByRole("heading", { name: "Agent Control Plane" })).toBeVisible();
}

test("logout ends the application and Keycloak sessions", async ({ page }) => {
  await login(page, "viewer", "local-viewer");
  await expect(page.getByText("viewer@example.invalid")).toBeVisible();
  await expect(page.getByText("viewer", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL(/signed_out=1/);
  await expect(page.getByRole("heading", { name: "Signed out" })).toBeVisible();
  const status = await page.evaluate(async () => (await fetch("/api/control-plane/dashboard")).status);
  expect(status).toBe(401);
  await page.getByRole("link", { name: "Sign in with Keycloak" }).click();
  await expect(page.locator("#username")).toBeVisible();
  await expect(page.locator("#password")).toBeVisible();
});

test("unauthenticated dashboard redirects to Keycloak", async ({ page }) => {
  await page.goto("http://localhost:3000/");
  await expect(page).toHaveURL(/localhost:8080\/realms\/agent-control-plane/);
  await expect(page.locator("#username")).toBeVisible();
});

test("governance workflow runs against the compose stack", async ({ browser }) => {
  const suffix = `${Date.now()}`;
  const agentName = `e2e-agent-${suffix}`;
  const toolName = `e2e-drop-${suffix}`;
  const admin = await browser.newContext();
  const adminPage = await admin.newPage();
  await login(adminPage, "admin", "local-admin");

  await adminPage.getByLabel("Agent name").fill(agentName);
  await adminPage.getByRole("button", { name: "Register agent", exact: true }).click();
  await expect(adminPage.getByRole("status")).toContainText("Agent registered");
  await adminPage.getByLabel("Tool name").fill(toolName);
  await adminPage.getByLabel("Risk tier").selectOption("destructive");
  await adminPage.getByRole("button", { name: "Register tool", exact: true }).click();
  await expect(adminPage.getByRole("status")).toContainText("Tool registered");
  await adminPage.getByLabel("Grant agent").selectOption({ label: agentName });
  await adminPage.getByLabel("Grant tool").selectOption({ label: toolName });
  await adminPage.getByRole("button", { name: "Create grant" }).click();
  await expect(adminPage.getByRole("status")).toContainText("Grant created");
  await adminPage.getByRole("button", { name: "Call sql.drop_table" }).click();
  await expect(adminPage.getByRole("status")).toContainText("Approval requested");
  const selfApproval = adminPage.locator("article", { hasText: "Approval queue" }).locator("li", { hasText: `${agentName} → ${toolName}` });
  await selfApproval.getByRole("button", { name: "Approve" }).click();
  await expect(adminPage.locator("p[role=alert]")).toContainText("self-approval is forbidden");

  const approver = await browser.newContext();
  const approverPage = await approver.newPage();
  await login(approverPage, "approver", "local-approver");
  const approval = approverPage.locator("article", { hasText: "Approval queue" }).locator("li", { hasText: `${agentName} → ${toolName}` });
  await approval.getByRole("button", { name: "Approve" }).click();
  await expect(approverPage.getByRole("status")).toContainText("Approval approved");

  await adminPage.getByRole("button", { name: "Refresh" }).click();
  const agent = adminPage.locator("article", { hasText: "Agents" }).locator("li", { hasText: agentName });
  await agent.getByRole("button", { name: "Kill switch" }).click();
  await expect(adminPage.getByRole("status")).toContainText("Agent revoked");
  await adminPage.getByLabel("Grant tool").selectOption({ label: toolName });
  await adminPage.getByRole("button", { name: "Call sql.drop_table" }).click();
  await expect(adminPage.locator("p[role=alert]")).toContainText("agent unavailable");
  await adminPage.getByRole("button", { name: "Verify chain" }).click();
  await expect(adminPage.getByRole("status")).toContainText("Audit chain verified");
  await admin.close();
  await approver.close();
});
