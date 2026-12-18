import { test, expect } from '@playwright/test';

const username = process.env.E2E_ADMIN_USER ?? 'e2e_admin';
const password = process.env.E2E_ADMIN_PASSWORD ?? 'E2E-Admin-Password-123!';

test('administrator can log in and reach the application', async ({ page }) => {
  await page.goto('/');
  const usernameInput = page.getByLabel('Username');
  const passwordInput = page.getByLabel('Password');
  await expect(usernameInput).toBeVisible();
  await expect(passwordInput).toBeVisible();
  await usernameInput.fill(username);
  await passwordInput.fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('button', { name: 'Analytics Dashboard' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Logout' })).toBeVisible();
  await page.getByRole('button', { name: 'Logout' }).click();
  await expect(page.getByLabel('Username')).toBeVisible();
});
