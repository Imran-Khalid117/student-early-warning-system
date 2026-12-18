import { test, expect } from '@playwright/test';
import { login, logout, navigateTo, users } from './helpers';

test.describe.serial('assignment lifecycle', () => {
  test('teacher creates assignment with attachment', async ({ page }) => {
    await page.goto('/'); await login(page, ...users.teacher); await navigateTo(page, 'Learning');
    await expect(page.getByText(/create and publish assignment/i)).toBeVisible();
    await page.getByPlaceholder('Title').fill('E2E Assignment');
    await page.getByPlaceholder('Instructions').fill('E2E instructions');
    await page.getByPlaceholder('Maximum marks').fill('10');
    await page.locator('input[type="datetime-local"]').first().fill('2027-06-01T12:00');
    await page.locator('input[type="file"]').first().setInputFiles('e2e/fixtures/teacher-attachment.txt');
    await page.getByRole('button', { name: 'Save & publish', exact: true }).click();
    await expect(page.getByText('E2E Assignment')).toBeVisible(); await logout(page);
  });

  test('student sees assignment and can submit text', async ({ page }) => {
    await page.goto('/'); await login(page, ...users.studentA); await navigateTo(page, 'Learning');
    await expect(page.getByText('E2E Assignment')).toBeVisible();
    await page.getByPlaceholder('Write your submission').fill('E2E submission');
    await page.getByRole('button', { name: /submit/i }).click();
    await expect(page.getByText(/submitted/i)).toBeVisible();
  });
});
