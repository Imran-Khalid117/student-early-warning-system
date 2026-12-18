import { test, expect } from '@playwright/test';
import { login, logout, users } from './helpers';

test('administrator creates academic structure and sees real section labels', async ({ page }) => {
  await page.goto('/'); await login(page, ...users.admin);
  await page.getByRole('button', { name: 'LMS', exact: true }).click();
  await expect(page.getByText(/academic management/i)).toBeVisible();
  await page.getByPlaceholder('Name', { exact: true }).fill('E2E Admin Session');
  await page.getByPlaceholder('Academic year').fill('2027');
  await page.getByPlaceholder('Term').fill('Spring');
  await page.getByRole('button', { name: 'Create session' }).click();
  await expect(page.getByText('E2E Admin Session')).toBeVisible();
  await page.getByPlaceholder('Course code').fill('E2E-ADMIN-COURSE');
  await page.getByPlaceholder('Course title').fill('E2E Admin Course');
  await page.getByPlaceholder('Department').fill('QA');
  await page.getByRole('button', { name: 'Create course' }).click();
  await expect(page.getByText('E2E Admin Course')).toBeVisible();
  await page.getByPlaceholder('Section name').fill('E2E Admin Section');
  await page.getByRole('button', { name: 'Create section' }).click();
  await expect(page.getByText(/E2E-ADMIN-COURSE.*E2E Admin Course.*E2E Admin Section/i)).toBeVisible();
  await logout(page);
});
