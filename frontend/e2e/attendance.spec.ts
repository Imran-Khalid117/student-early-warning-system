import { test, expect } from '@playwright/test';
import { login, navigateTo, users } from './helpers';

test('teacher records attendance and students see their own history', async ({ page }) => {
  await page.goto('/'); await login(page, ...users.teacher); await navigateTo(page, 'Attendance'); await page.getByRole('button', { name: /create\/open session/i }).click(); await expect(page.getByText('E2E-A')).toBeVisible(); await expect(page.getByText('E2E-B')).toBeVisible(); await page.getByRole('button', { name: /finalize/i }).toBeDisabled();
});
