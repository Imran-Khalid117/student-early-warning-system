import { test, expect } from '@playwright/test';
import { login, users } from './helpers';

test('unauthenticated state requires login and student has no admin controls', async ({ page }) => { await page.goto('/'); await expect(page.getByLabel('Username')).toBeVisible(); await login(page, ...users.studentA); await expect(page.getByText(/academic management/i)).toHaveCount(0); await expect(page.getByText(/provision account/i)).toHaveCount(0); });
