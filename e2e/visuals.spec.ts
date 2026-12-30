import { test, expect } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import {
  ADMIN_EMAIL, ADMIN_PASSWORD, apiLogin, uiLogin, trackProblems,
} from './helpers';

const SHOTS = path.resolve('docs/assets/screenshots');

test('capture real application screenshots with synthetic data', async ({ page }) => {
  test.setTimeout(240_000);
  fs.mkdirSync(SHOTS, { recursive: true });

  // Prepare synthetic data through the real API.
  const admin = await apiLogin(ADMIN_EMAIL, ADMIN_PASSWORD);
  const gen = await admin.ctx.post('/api/demo/generate', { headers: admin.headers, data: { size: 'small', seed: 42 } });
  expect(gen.ok()).toBeTruthy();
  const demo = await gen.json();
  const caseId = demo.case_id as string;
  const detect = await admin.ctx.post(`/api/cases/${caseId}/anomalies/detect`, { headers: admin.headers });
  expect(detect.ok()).toBeTruthy();
  const anomalies = await (await admin.ctx.get(`/api/cases/${caseId}/anomalies`, { headers: admin.headers })).json();
  // Confirm one anomaly so the review state is visible.
  if (anomalies.length > 0) {
    await admin.ctx.put(`/api/cases/${caseId}/anomalies/${anomalies[0].id}/review?status=confirmed`, { headers: admin.headers });
  }
  const rep = await admin.ctx.post(`/api/cases/${caseId}/reports`, {
    headers: admin.headers,
    data: { case_id: caseId, report_type: 'investigation', format: 'pdf' },
  });
  expect(rep.ok()).toBeTruthy();

  const problems = trackProblems(page);
  await page.setViewportSize({ width: 1440, height: 900 });
  await uiLogin(page, ADMIN_EMAIL, ADMIN_PASSWORD);
  await page.goto('/dashboard');
  await expect(page.locator('main').getByText('Synthetic Demonstration Case').first()).toBeVisible({ timeout: 20_000 });
  await page.screenshot({ path: path.join(SHOTS, '01-dashboard.png'), fullPage: false });

  await page.goto('/cases');
  await expect(page.locator('main').getByText(caseId).first()).toBeVisible();
  await page.locator('main').getByRole('link', { name: 'Open', exact: true }).first().click();
  await expect(page.locator('main h2').first()).toContainText(caseId);
  await page.screenshot({ path: path.join(SHOTS, '02-case-workspace.png'), fullPage: false });

  await page.goto('/explorer');
  await expect(page.getByText(/records • page/)).toBeVisible();
  await page.screenshot({ path: path.join(SHOTS, '03-evidence-explorer.png'), fullPage: false });

  await page.goto('/vault');
  await expect(page.getByText('synthetic_evidence.json')).toBeVisible();
  await page.getByRole('button', { name: /Verify SHA-256/ }).first().click();
  await expect(page.getByText('Hash intact', { exact: true })).toBeVisible();
  await page.screenshot({ path: path.join(SHOTS, '04-evidence-vault.png'), fullPage: false });

  // Assistant drawer with a real answer and citations.
  await page.goto('/analysis?q=financial%20transfer&case=' + encodeURIComponent(caseId));
  await expect(page.getByText(/Assistant \(deterministic\)/)).toBeVisible({ timeout: 20_000 });
  await page.getByRole('button', { name: 'Open assistant' }).click();
  await page.selectOption('#assistant-case', caseId);
  await page.getByLabel('Assistant question').fill('Show messages about financial transfer');
  await page.getByRole('button', { name: 'Send question' }).click();
  await expect(page.getByText(/Mode: deterministic/).last()).toBeVisible({ timeout: 20_000 });
  await page.locator('.ai-drawer-messages').evaluate(el => { el.scrollTop = el.scrollHeight; });
  await page.screenshot({ path: path.join(SHOTS, '05-ai-assistant-citations.png'), fullPage: false });
  await page.getByRole('button', { name: 'Close assistant' }).click();

  await page.goto('/timeline');
  await expect(page.getByText(/events/)).toBeVisible();
  await page.screenshot({ path: path.join(SHOTS, '06-timeline.png'), fullPage: false });

  await page.goto('/graph');
  await expect(page.getByText(/nodes • .* edges/)).toBeVisible();
  await page.waitForTimeout(2500);
  await page.screenshot({ path: path.join(SHOTS, '07-relationship-graph.png'), fullPage: false });

  await page.goto('/anomalies');
  await expect(page.getByText('newly_observed_contact').first()).toBeVisible();
  await page.screenshot({ path: path.join(SHOTS, '08-anomaly-analysis.png'), fullPage: false });

  await page.goto('/locations');
  await page.selectOption('#loc-case', caseId);
  await expect(page.getByText(/impossible-travel flags/)).toBeVisible();
  await page.locator('svg[aria-label="Offline map of location events"] circle').first().click({ force: true });
  await expect(page.getByText('Selected Event')).toBeVisible();
  await page.screenshot({ path: path.join(SHOTS, '09-location-intelligence.png'), fullPage: false });

  await page.goto('/reports');
  await page.selectOption('#rep-case', caseId);
  await expect(page.locator('.report-list-item').first()).toBeVisible();
  await page.screenshot({ path: path.join(SHOTS, '10-report-generation.png'), fullPage: false });

  await page.goto('/audit');
  await expect(page.getByText(/Chain valid/)).toBeVisible();
  await page.screenshot({ path: path.join(SHOTS, '11-audit-chain.png'), fullPage: false });

  // The audit page selects the first case, which is the demo case (highest id).
  await admin.ctx.dispose();
  expect(problems, problems.join('\n')).toEqual([]);
});
