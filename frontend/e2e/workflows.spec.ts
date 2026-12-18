import { test, expect } from '@playwright/test';
import { navigateTo, waitForAuthenticatedApp } from './helpers';

const accounts = { teacher: ['e2e_teacher','E2E-Teacher-Password-123!'], a: ['e2e_student_a','E2E-e2e_student_a-Password-123!'], b: ['e2e_student_b','E2E-e2e_student_b-Password-123!'] } as const;
async function login(page:any, username:string, password:string) { await page.getByLabel('Username').fill(username); await page.getByLabel('Password').fill(password); await page.getByRole('button',{name:'Sign in'}).click(); await waitForAuthenticatedApp(page); }

test.describe.serial('role workflows', () => {
  test('teacher sees assigned section and attendance controls', async ({page}) => { await page.goto('/'); await login(page,...accounts.teacher); await navigateTo(page, 'Attendance'); await expect(page.getByText(/assigned section|select assigned section/i)).toBeVisible(); await page.getByRole('button',{name:'Logout', exact:true}).click(); });
  test('student sees own attendance view', async ({page}) => { await page.goto('/'); await login(page,...accounts.a); await navigateTo(page, 'Attendance'); await expect(page.getByText(/my attendance/i)).toBeVisible(); await page.getByRole('button',{name:'Logout', exact:true}).click(); });
  test('student B has an isolated account view', async ({page}) => { await page.goto('/'); await login(page,...accounts.b); await navigateTo(page, 'Attendance'); await expect(page.getByText(/my attendance/i)).toBeVisible(); await expect(page.getByText('E2E Student A')).toHaveCount(0); });
});
