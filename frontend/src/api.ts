import type {
  DashboardAnalytics,
  EmailDeliveryLog,
  ImportResult,
  PaginatedStudents,
  StakeholderReport,
  StakeholderType,
  StudentDetail,
  StudentFilters,
  SystemSettings,
} from './types';

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: {
      ...(options?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...options?.headers,
    },
    ...options,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) {
        detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

function buildFilterQuery(filters: Partial<StudentFilters>): string {
  const params = new URLSearchParams();
  if (filters.search) params.set('search', filters.search);
  if (filters.program_class && filters.program_class !== 'ALL') {
    params.set('program_class', filters.program_class);
  }
  if (filters.risk_category && filters.risk_category !== 'ALL') {
    params.set('risk_category', filters.risk_category);
  }
  if (filters.attendance_filter && filters.attendance_filter !== 'all') {
    params.set('attendance_filter', filters.attendance_filter);
  }
  if (filters.marks_filter && filters.marks_filter !== 'all') {
    params.set('marks_filter', filters.marks_filter);
  }
  if (filters.sort_by) params.set('sort_by', filters.sort_by);
  if (filters.sort_dir) params.set('sort_dir', filters.sort_dir);
  if (filters.page) params.set('page', String(filters.page));
  if (filters.page_size) params.set('page_size', String(filters.page_size));
  return params.toString();
}

export const api = {
  getDashboard: () => request<DashboardAnalytics>('/api/dashboard'),

  getStudents: (filters: StudentFilters) =>
    request<PaginatedStudents>(`/api/students?${buildFilterQuery(filters)}`),

  getStudentDetail: (id: number) => request<StudentDetail>(`/api/students/${id}`),

  createStudent: (payload: Record<string, unknown>) =>
    request<StudentDetail>('/api/students', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateStudent: (id: number, payload: Record<string, unknown>) =>
    request<StudentDetail>(`/api/students/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  deleteStudent: (id: number) =>
    request<{ message: string }>(`/api/students/${id}`, { method: 'DELETE' }),

  clearAllStudents: () =>
    request<{ message: string }>('/api/students', { method: 'DELETE' }),

  loadSampleDataset: () =>
    request<{ message: string; total: number; created: number; updated: number }>(
      '/api/students/load-sample',
      { method: 'POST' }
    ),

  importStudents: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<ImportResult>('/api/students/import', {
      method: 'POST',
      body: form,
    });
  },

  exportFilteredUrl: (format: 'csv' | 'xlsx', filters: StudentFilters) =>
    `/api/students/export/${format}?${buildFilterQuery(filters)}`,

  generateStudentReports: (
    studentPk: number,
    stakeholderTypes: StakeholderType[] = ['instructor', 'hod', 'parent'],
    regenerate = false
  ) =>
    request<StakeholderReport[]>(`/api/students/${studentPk}/generate-reports`, {
      method: 'POST',
      body: JSON.stringify({ stakeholder_types: stakeholderTypes, regenerate }),
    }),

  generateFlaggedReports: (regenerate = false) =>
    request<{ flagged_students: number; reports_ready: number }>(
      `/api/reports/generate-flagged?regenerate=${regenerate}`,
      { method: 'POST' }
    ),

  listReports: (params?: {
    status?: string;
    stakeholder_type?: string;
    risk_category?: string;
    search?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.status && params.status !== 'ALL') qs.set('status', params.status);
    if (params?.stakeholder_type && params.stakeholder_type !== 'ALL') {
      qs.set('stakeholder_type', params.stakeholder_type);
    }
    if (params?.risk_category && params.risk_category !== 'ALL') {
      qs.set('risk_category', params.risk_category);
    }
    if (params?.search) qs.set('search', params.search);
    return request<StakeholderReport[]>(`/api/reports?${qs.toString()}`);
  },

  updateReport: (
    reportId: number,
    payload: { subject?: string; body?: string; recipient_email?: string; recipient_name?: string }
  ) =>
    request<StakeholderReport>(`/api/reports/${reportId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  approveReport: (reportId: number, approvedBy = 'Academic Coordinator') =>
    request<StakeholderReport>(`/api/reports/${reportId}/approve`, {
      method: 'POST',
      body: JSON.stringify({ approved_by: approvedBy }),
    }),

  rejectReport: (reportId: number, approvedBy = 'Academic Coordinator') =>
    request<StakeholderReport>(`/api/reports/${reportId}/reject`, {
      method: 'POST',
      body: JSON.stringify({ approved_by: approvedBy }),
    }),

  sendReport: (reportId: number, autoApprove = false) =>
    request<{ report: StakeholderReport; delivery_log: EmailDeliveryLog }>(
      `/api/reports/${reportId}/send?auto_approve=${autoApprove}`,
      { method: 'POST' }
    ),

  bulkApproveReports: (reportIds: number[]) =>
    request<{ approved_count: number }>('/api/reports/bulk-approve', {
      method: 'POST',
      body: JSON.stringify({ report_ids: reportIds }),
    }),

  bulkSendReports: (reportIds: number[], autoApprove = true) =>
    request<{ sent_count: number; failed_count: number }>(
      `/api/reports/bulk-send?auto_approve=${autoApprove}`,
      {
        method: 'POST',
        body: JSON.stringify({ report_ids: reportIds }),
      }
    ),

  getEmailLogs: () => request<EmailDeliveryLog[]>('/api/email-logs'),

  getSettings: () => request<SystemSettings>('/api/settings'),

  updateSettings: (payload: Record<string, unknown>) =>
    request<SystemSettings>('/api/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  testLlmConnection: () =>
    request<{
      ok: boolean;
      configured_provider: string;
      active_provider: string;
      model_used?: string;
      fallback_reason?: string | null;
      sample_subject?: string;
      error?: string;
    }>('/api/settings/test-llm', { method: 'POST' }),
};
