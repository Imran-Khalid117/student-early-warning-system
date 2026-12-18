import { test, expect } from '@playwright/test';
import { login, logout, navigateTo, users } from './helpers';

test.describe.serial('quiz lifecycle', () => {
  test('teacher authors and publishes quiz', async ({ page }) => {
    await page.goto('/'); await login(page, ...users.teacher); await navigateTo(page, 'Learning');
    await page.getByPlaceholder('Title').fill('E2E Quiz'); await page.getByPlaceholder('Maximum marks').fill('2');
    await page.getByRole('button', { name: 'Create draft', exact: true }).click();
    await page.getByPlaceholder('Question').fill('2+2?');
    for (const [i, value] of ['3', '4', '5', '6'].entries()) await page.getByPlaceholder(`Option ${i + 1}`).fill(value);
    await page.getByRole('button', { name: /add question/i }).click();
    await page.getByPlaceholder('Question').fill('Capital of France?');
    for (const [i, value] of ['Berlin', 'Paris', 'Rome', 'Madrid'].entries()) await page.getByPlaceholder(`Option ${i + 1}`).fill(value);
    await page.getByRole('button', { name: /add question/i }).click(); await page.getByRole('button', { name: /publish quiz/i }).click();
    await expect(page.getByText('E2E Quiz')).toBeVisible(); await logout(page);
  });
  test('student submits quiz without seeing answer key', async ({ page }) => {
    await page.goto('/'); await login(page, ...users.studentA); await navigateTo(page, 'Learning');
    await expect(page.getByText('E2E Quiz')).toBeVisible(); await page.getByRole('button', { name: 'Open quiz', exact: true }).click();
    await expect(page.getByText('2+2?')).toBeVisible(); await expect(page.getByText(/correct answer/i)).toHaveCount(0);
    await page.locator('input[type="radio"]').nth(1).check(); await page.locator('input[type="radio"]').nth(5).check();
    await page.getByRole('button', { name: 'Submit quiz', exact: true }).click(); await expect(page.getByText(/submitted|score|result/i)).toBeVisible(); await logout(page);
  });
  test('teacher reviews and publishes result, then student sees it', async ({ page }) => {
    await page.goto('/'); await login(page, ...users.teacher); await navigateTo(page, 'Learning');
    await page.getByText('E2E Quiz').getByRole('button', { name: 'View attempts', exact: true }).click(); await expect(page.getByText(/E2E-A/)).toBeVisible();
    await page.getByRole('button', { name: 'Publish result', exact: true }).click(); await logout(page);
    await login(page, ...users.studentA); await navigateTo(page, 'Learning'); await expect(page.getByText(/E2E Quiz/)).toBeVisible(); await expect(page.getByText(/published|score|grade/i)).toBeVisible();
  });
});
