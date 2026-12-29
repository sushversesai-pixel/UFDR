import { test, expect } from '@playwright/test';
import {
  ADMIN_EMAIL, ADMIN_PASSWORD, VISITOR_EMAIL, VISITOR_PASSWORD, INVESTIGATOR_EMAIL,
  INVESTIGATOR_PASSWORD, LOCATION_CSV, apiLogin, uiLogin, uiLogout, trackProblems,
  noHorizontalOverflow,
} from './helpers';

test.describe.configure({ mode: 'serial' });

test('complete investigation workflow with synthetic evidence', async ({ page }) => {
  test.setTimeout(240_000);
  const problems = trackProblems(page);

  // 2. Administrator login (admin is initialized by the server env for this isolated run).
  await uiLogin(page, ADMIN_EMAIL, ADMIN_PASSWORD);
  await expect(page.getByRole('banner').getByRole('heading', { name: 'Dashboard' })).toBeVisible();
  await expect(page.getByText('Active Cases')).toBeVisible();

  // 3. Create an investigator account through the UI.
  await page.getByRole('link', { name: 'User Management', exact: true }).click();
  await expect(page.locator('main').getByRole('heading', { name: 'User Management' })).toBeVisible();
  await page.fill('#nu-email', INVESTIGATOR_EMAIL);
  await page.fill('#nu-name', 'E2E Investigator');
  await page.locator('#nu-pw').fill(INVESTIGATOR_PASSWORD);
  await page.selectOption('#nu-role', 'investigator');
  await page.getByRole('button', { name: 'Create', exact: true }).click();
  await expect(page.getByText(`Created user ${INVESTIGATOR_EMAIL}.`)).toBeVisible();
  await expect(page.getByText(INVESTIGATOR_EMAIL).first()).toBeVisible();

  // 22. Logout and session handling.
  await uiLogout(page);

  // 4. Investigator login.
  await uiLogin(page, INVESTIGATOR_EMAIL, INVESTIGATOR_PASSWORD);
  await expect(page.getByRole('banner').getByRole('heading', { name: 'Dashboard' })).toBeVisible();

  // 5. Create a new case through the UI.
  await page.getByRole('link', { name: 'Cases', exact: true }).click();
  await expect(page.locator('main').getByRole('heading', { name: 'Case Management' })).toBeVisible();
  await page.getByRole('button', { name: 'New Case' }).click();
  const title = `E2E Synthetic Case ${Date.now()}`;
  await page.getByPlaceholder('Case title').fill(title);
  await page.getByPlaceholder('Description').fill('Synthetic end-to-end workflow case.');
  await page.getByRole('button', { name: 'Create Case' }).click();
  await expect(page.getByText(title)).toBeVisible();
  // Open case detail workspace.
  await page.getByRole('link', { name: 'Open', exact: true }).first().click();
  await expect(page.getByRole('banner').getByRole('heading', { name: 'Case Detail' })).toBeVisible();
  await expect(page.getByText(title)).toBeVisible();
  const caseId = (await page.locator('main h2').first().innerText()).split(' — ')[0].trim();
  expect(caseId).toMatch(/^CASE-/);

  // Add a case note (annotation).
  await page.getByPlaceholder('Add a note...').fill('Analyst review note for E2E.');
  await page.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(page.getByText('Analyst review note for E2E.')).toBeVisible();

  // 6-7. Synthetic evidence ingestion and processing.
  await page.getByRole('link', { name: 'Upload Evidence', exact: true }).click();
  await expect(page.locator('.upload-page')).toBeVisible();
  // The newly created case is first in the case list (descending id).
  await page.locator('input[type=file]').setInputFiles({
    name: 'e2e_synthetic.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from(LOCATION_CSV, 'utf-8'),
  });
  await expect(page.locator('.upload-item-card').first()).toContainText('completed', { timeout: 30_000 });
  const uploadCardText = await page.locator('.upload-item-card').first().innerText();
  expect(uploadCardText).toContain('records');
  expect(uploadCardText).toMatch(/[0-9a-f]{12}\.\.\./);

  // 8. SHA-256 verification in the Evidence Vault.
  await page.getByRole('link', { name: 'Evidence Vault', exact: true }).click();
  await expect(page.getByText('e2e_synthetic.csv')).toBeVisible();
  await expect(page.getByText('not verified this session')).toBeVisible();
  await page.getByRole('button', { name: /Verify SHA-256/ }).click();
  await expect(page.getByText('Hash intact', { exact: true })).toBeVisible();
  await expect(page.getByText('verified intact')).toBeVisible();
  const verifyText = await page.locator('[role=status]').innerText();
  expect(verifyText).toContain('stored:');
  expect(verifyText).toContain('current:');

  // 9. Evidence Explorer shows records and pagination controls.
  await page.getByRole('link', { name: 'Evidence Explorer', exact: true }).click();
  await expect(page.getByText(/6 records/)).toBeVisible();
  await expect(page.getByText(/page 1 of 1/)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Next' })).toBeDisabled();
  await expect(page.getByText('Urgent wire transfer of $9,500')).toBeVisible();

  // 10-12. Query Analyzer: keyword search + assistant citations.
  await page.getByRole('link', { name: 'Query Analyzer', exact: true }).click();
  await page.getByPlaceholder('Type your query here...').fill('show messages about wire transfer');
  await page.getByRole('button', { name: 'Analyze' }).click();
  await expect(page.locator('main').getByRole('heading', { name: 'Analysis Results' })).toBeVisible();
  await expect(page.getByText(/Retrieval: keyword-only/)).toBeVisible();
  await expect(page.getByText(/Assistant \(deterministic\)/)).toBeVisible();
  await expect(page.getByText('Citations (').first()).toBeVisible();
  await expect(page.getByText(/Record #\d+ • Evidence #\d+ • SMS/)).toBeVisible();
  await expect(page.getByText('Matching Evidence (')).toBeVisible();

  // 8 (assistant drawer). Open the header assistant, ask a question, inspect citations.
  await page.getByRole('button', { name: 'Open assistant' }).click();
  await expect(page.getByRole('dialog', { name: 'UFDR Assistant' })).toBeVisible();
  await page.selectOption('#assistant-case', caseId);
  await page.getByLabel('Assistant question').fill('Show calls about delivery');
  await page.getByRole('button', { name: 'Send question' }).click();
  await expect(page.getByText(/Mode: deterministic/).last()).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText('Citations (').first()).toBeVisible();
  await page.getByRole('button', { name: 'Close assistant' }).click();

  // 13. Entity extraction.
  await page.getByRole('link', { name: 'Entity Intelligence', exact: true }).click();
  await expect(page.getByText('ghost@newcontact.example').first()).toBeVisible();
  await expect(page.getByText(/Frequency:/).first()).toBeVisible();

  // 14. Timeline reconstruction with timestamp status labels.
  await page.getByRole('link', { name: 'Timeline', exact: true }).click();
  await expect(page.getByText(/events/)).toBeVisible();
  await expect(page.getByText('verified_timezone').first()).toBeVisible();
  await expect(page.getByText('Location recorded: New York Office')).toBeVisible();

  // 15. Relationship graph.
  await page.getByRole('link', { name: 'Relationship Graph', exact: true }).click();
  await expect(page.getByText(/nodes • .* edges/)).toBeVisible();
  await expect(page.locator('canvas').first()).toBeVisible();
  await expect.poll(async () => {
    const t = await page.getByText(/nodes • .* edges/).innerText();
    return Number(t.split(' ')[0]);
  }).toBeGreaterThan(2);

  // 16. Anomaly detection and review.
  await page.getByRole('link', { name: 'Anomaly Analysis', exact: true }).click();
  await page.getByRole('button', { name: 'Run Detection' }).click();
  await expect(page.getByText('newly_observed_contact').first()).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText(/not proof/i).first()).toBeVisible();
  await page.getByRole('button', { name: 'Confirm' }).first().click();
  await expect(page.getByText('confirmed').first()).toBeVisible();

  // 17. Location analysis: offline map and impossible travel.
  await page.getByRole('link', { name: 'Location Intel', exact: true }).click();
  await page.selectOption('#loc-case', caseId);
  await expect(page.getByText('Offline Map Workspace')).toBeVisible();
  await expect(page.getByText(/2 mapped events/)).toBeVisible();
  await expect(page.getByText(/1 impossible-travel flags/)).toBeVisible();
  await expect(page.getByRole('img', { name: 'Offline map of location events' })).toBeVisible();
  await expect(page.getByText(/Records #\d+ → #\d+/)).toBeVisible();
  await expect(page.getByText(/Haversine/)).toBeVisible();
  await expect(page.getByText(/No coordinates are sent to any external map service/)).toBeVisible();
  // Click a map point and inspect details.
  await page.locator('svg[aria-label="Offline map of location events"] circle').first().click();
  await expect(page.getByText('Selected Event')).toBeVisible();
  await expect(page.getByText(/Coordinates/).first()).toBeVisible();

  // 18-20. Reports in all four formats (real file downloads).
  await page.getByRole('link', { name: 'Reports', exact: true }).click();
  await page.selectOption('#rep-case', caseId);
  for (const fmt of ['pdf', 'docx', 'json', 'csv']) {
    await page.getByRole('button', { name: fmt.toUpperCase(), exact: true }).click();
    const downloadPromise = page.waitForEvent('download', { timeout: 30_000 });
    await page.getByRole('button', { name: 'Generate Report' }).click();
    const download = await downloadPromise;
    const filename = download.suggestedFilename();
    expect(filename.endsWith(`.${fmt}`)).toBeTruthy();
    await expect(page.getByText(/Generated .*\.(pdf|docx|json|csv)\. SHA-256:/)).toBeVisible({ timeout: 20_000 });
  }
  const reportCards = page.locator('.report-list-item');
  await expect(reportCards).toHaveCount(4);

  // 21. Audit trail and chain verification.
  await page.getByRole('link', { name: 'Audit Trail', exact: true }).click();
  await expect(page.getByText(/Chain valid • \d+ events/)).toBeVisible();
  await expect(page.getByText('evidence_ingested').first()).toBeVisible();
  await expect(page.getByText('report_generated').first()).toBeVisible();

  // Settings: account data from server and admin-only system status message.
  await page.getByRole('link', { name: 'Settings', exact: true }).click();
  await expect(page.getByText(INVESTIGATOR_EMAIL).first()).toBeVisible();
  await page.getByRole('button', { name: 'System Status' }).click();
  await expect(page.getByText('Only administrators can view system status.')).toBeVisible();

  // No console errors, page errors, or failed API requests in the normal flow.
  expect(problems, problems.join('\n')).toEqual([]);

  // 22. Logout and try opening an authenticated page again: login screen returns.
  await uiLogout(page);

  // 23-24. Visitor login and read-only restrictions in the UI.
  await uiLogin(page, VISITOR_EMAIL, VISITOR_PASSWORD);
  await expect(page.getByRole('banner').getByRole('heading', { name: 'Dashboard' })).toBeVisible();
  await expect(page.locator('main').getByText('PUBLIC-DEMO').first()).toBeVisible();
  await expect(page.getByText(/PUBLIC DEMO • synthetic data • keyword-only/)).toBeVisible();
  await expect(page.getByRole('link', { name: 'Upload Evidence', exact: true })).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'User Management', exact: true })).toHaveCount(0);

  // 25. Cross-case isolation and write blocking at the API.
  const visitor = await apiLogin(VISITOR_EMAIL, VISITOR_PASSWORD);
  const deniedCase = await visitor.ctx.get(`/api/cases/${caseId}`, { headers: visitor.headers });
  expect(deniedCase.status()).toBe(403);
  const createCase = await visitor.ctx.post('/api/cases', { headers: visitor.headers, data: { title: 'nope' } });
  expect(createCase.status()).toBe(403);
  const users = await visitor.ctx.get('/api/users', { headers: visitor.headers });
  expect(users.status()).toBe(403);
  const uploadRes = await visitor.ctx.post(`/api/cases/PUBLIC-DEMO/evidence/upload`, {
    headers: visitor.headers,
    multipart: { file: { name: 'x.csv', mimeType: 'text/csv', buffer: Buffer.from('a,b\n1,2\n') } },
  });
  expect(uploadRes.status()).toBe(403);
  await visitor.ctx.dispose();
});

test('responsive layouts have no horizontal overflow', async ({ page }) => {
  await uiLogin(page, VISITOR_EMAIL, VISITOR_PASSWORD);
  for (const size of [{ width: 1920, height: 1080 }, { width: 1440, height: 900 }, { width: 1024, height: 768 }]) {
    await page.setViewportSize(size);
    await page.goto('/dashboard');
    await expect(page.getByRole('banner').getByRole('heading', { name: 'Dashboard' })).toBeVisible();
    await noHorizontalOverflow(page);
    await page.goto('/locations');
    await expect(page.getByText('Offline Map Workspace')).toBeVisible();
    await noHorizontalOverflow(page);
    await page.goto('/cases');
    await expect(page.locator('main').getByRole('heading', { name: 'Case Management' })).toBeVisible();
    await noHorizontalOverflow(page);
  }
  await uiLogout(page);
});
