import { expect, type Page } from '@playwright/test';

export const users = {
  admin: [process.env.E2E_ADMIN_USER ?? 'e2e_admin', process.env.E2E_ADMIN_PASSWORD ?? 'E2E-Admin-Password-123!'],
  teacher: [process.env.E2E_TEACHER_USER ?? 'e2e_teacher', process.env.E2E_TEACHER_PASSWORD ?? 'E2E-Teacher-Password-123!'],
  studentA: [process.env.E2E_STUDENT_A_USER ?? 'e2e_student_a', process.env.E2E_STUDENT_A_PASSWORD ?? 'E2E-e2e_student_a-Password-123!'],
  studentB: [process.env.E2E_STUDENT_B_USER ?? 'e2e_student_b', process.env.E2E_STUDENT_B_PASSWORD ?? 'E2E-e2e_student_b-Password-123!'],
} as const;

export async function waitForAuthenticatedApp(page: Page) {
  await expect(page.getByRole('button', { name: 'Logout', exact: true })).toBeVisible();
}

export async function login(page: Page, username: string, password: string) {
  await page.getByLabel('Username').fill(username);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await waitForAuthenticatedApp(page);
}

export async function logout(page: Page) {
  await page.getByRole('button', { name: 'Logout', exact: true }).click();
  await expect(page.getByLabel('Username')).toBeVisible();
}

export async function navigateTo(page: Page, navigation: 'Learning' | 'Attendance' | 'LMS') {
  await waitForAuthenticatedApp(page);
  await expect(page.getByRole('button', { name: navigation, exact: true })).toBeVisible();
  await page.getByRole('button', { name: navigation, exact: true }).click();
}
