import { Page, request, expect } from '@playwright/test';

export const ADMIN_EMAIL = 'admin@ufdr.local';
export const ADMIN_PASSWORD = 'E2eAdmin!2026';
export const VISITOR_EMAIL = 'visitor@demo.local';
export const VISITOR_PASSWORD = 'VisitorDemo!2026';
export const INVESTIGATOR_EMAIL = 'investigator.e2e@ufdr.local';
export const INVESTIGATOR_PASSWORD = 'Investigator!2026';

export const BASE_URL = `http://127.0.0.1:${Number(process.env.UFDR_E2E_PORT || 8011)}`;

export async function apiLogin(email: string, password: string) {
  const ctx = await request.newContext({ baseURL: BASE_URL });
  const res = await ctx.post('/api/auth/login', { form: { username: email, password } });
  if (!res.ok()) throw new Error(`Login failed for ${email}: ${res.status()} ${await res.text()}`);
  const data = await res.json();
  return { ctx, token: data.access_token as string, headers: { Authorization: `Bearer ${data.access_token}` } };
}

export async function uiLogin(page: Page, email: string, password: string) {
  await page.goto('/');
  await expect(page.locator('#auth-email')).toBeVisible();
  await page.fill('#auth-email', email);
  await page.fill('#auth-password', password);
  await page.getByRole('button', { name: 'Sign In' }).click();
  await expect(page.locator('.sidebar')).toBeVisible();
}

export async function uiLogout(page: Page) {
  await page.getByRole('button', { name: 'Logout' }).click();
  await expect(page.locator('#auth-email')).toBeVisible();
}

export const LOCATION_CSV = [
  'type,sender,recipient,content,timestamp,source,latitude,longitude,location',
  'message,Alice,+15550101,"Urgent wire transfer of $9,500 to account 99887766",2024-05-01T02:15:00Z,SMS,,,',
  'message,Alice,Bob,"Please confirm the wire transfer receipt",2024-05-01T11:30:00Z,Email,,,',
  'message,ghost@newcontact.example,Alice,"One-time greeting from a new contact",2024-05-02T04:00:00Z,Email,,,',
  'call,+15550102222,Alice,"Call about the delivery",2024-05-01T09:00:00Z,CallLog,,,',
  'location,,,Location recorded: New York Office,2024-05-01T13:00:00Z,GPS,40.7128,-74.0060,New York Office',
  'location,,,Location recorded: Los Angeles Warehouse,2024-05-01T13:30:00Z,GPS,34.0522,-118.2437,Los Angeles Warehouse',
].join('\n');

export function trackProblems(page: Page) {
  const problems: string[] = [];
  page.on('console', msg => {
    if (msg.type() === 'error') problems.push(`console: ${msg.text()}`);
  });
  page.on('pageerror', err => problems.push(`pageerror: ${err.message}`));
  page.on('requestfailed', req => {
    // Requests aborted by page navigation are expected, not application errors.
    if (req.failure()?.errorText === 'net::ERR_ABORTED') return;
    problems.push(`requestfailed: ${req.method()} ${req.url()} ${req.failure()?.errorText}`);
  });
  page.on('response', res => {
    if (res.status() >= 400 && res.url().includes('/api/')) {
      problems.push(`http ${res.status()}: ${res.request().method()} ${res.url()}`);
    }
  });
  return problems;
}

export async function noHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(() => {
    const el = document.documentElement;
    return { scrollWidth: el.scrollWidth, clientWidth: el.clientWidth };
  });
  expect(overflow.scrollWidth, `horizontal overflow: ${JSON.stringify(overflow)}`).toBeLessThanOrEqual(overflow.clientWidth + 1);
}
