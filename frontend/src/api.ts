import type {
  DashboardAnalytics,
  EmailDeliveryLog,
  ImportResult,
  PaginatedStudents,
  StakeholderReport,
  StakeholderType,
  StudentDetail,
  StudentFilters,
} from './types';

export interface AuthUser {
  id: number;
  username: string;
  role: string;
  csrf_token: string;
  expires_at: string;
}

export interface AdminSession {
  id: number;
  created_at: string;
  expires_at: string;
  last_seen_at: string;
  current: boolean;
}

export interface AuditLog {
  id: number;
  timestamp: string;
  actor_username: string | null;
  action: string;
  target_type: string | null;
  target_id: string | null;
  success: boolean;
  client_ip: string | null;
  metadata: Record<string, unknown>;
}

export interface PaginatedAuditLogs {
  items: AuditLog[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AcademicSession { id:number; name:string; academic_year:string; term:string; start_date:string; end_date:string; is_active:boolean }
export interface Course { id:number; code:string; title:string; department:string; contact_hours:number|null; is_active:boolean }
export interface Section { id:number; academic_session_id:number; course_id:number; name:string; instructor_name:string|null; schedule_metadata:Record<string,unknown>; is_active:boolean; course_code:string; course_title:string; session_name:string }
export interface Enrollment { id:number; student_id:number; student_name:string; student_identifier:string; section_id:number; status:string; effective_start:string; effective_end:string|null }
export interface AttendanceRecord { id:number; enrollment_id:number; student_id:number; student_name:string; student_identifier:string; status:'PRESENT'|'ABSENT'|'LATE'|'EXCUSED'; remarks:string|null }
export interface AttendanceSession { id:number; section_id:number; meeting_date:string; sequence:number; status:string; records:AttendanceRecord[]; present_count:number; absent_count:number; late_count:number; excused_count:number }
export interface AttendanceSummary { student_id:number; student_name:string; student_identifier:string; section_id:number; finalized_present:number; finalized_late:number; finalized_absent:number; finalized_excused:number; attendance_percentage:number }
export interface AttendanceHistoryRow { record_id:number; meeting_date:string; section_id:number; section_name:string; course_code:string; sequence:number; status:'PRESENT'|'ABSENT'|'LATE'|'EXCUSED'; remarks:string|null }
export interface LmsSection { id:number; name:string; course_id:number; course_code?:string; course_title?:string }
export interface LmsMaterial { id:number; section_id:number; title:string; description:string; resource_url?:string|null; is_published:boolean; sort_order:number }
export interface LmsAssignment { id:number; section_id:number; title:string; instructions:string; max_marks:number; due_at:string; is_published:boolean }
export interface GradebookRow { student_id:number; student_name:string; student_identifier:string; items:{type:string;id:number;title:string;marks:number|null;max_marks:number;published:boolean;feedback:string|null}[] }
export interface LmsQuiz { id:number; section_id?:number; title:string; instructions:string; max_marks:number; available_from?:string|null; available_until?:string|null; max_attempts?:number; is_published:boolean; questions?:{id:number;prompt:string;options:string[];marks:number}[] }
export interface LmsQuizAttempt { id:number; student_id:number; student_name:string; student_identifier:string; score:number; max_marks:number; submitted_at:string; is_published:boolean }
export interface LmsSubmission { id:number; assignment_id:number; student_id:number; student_name:string; student_identifier:string; text_body:string; submitted_at:string; marks:number|null; feedback:string|null; is_published:boolean; original_filename?:string|null }

let csrfToken = '';

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const method = (options?.method ?? 'GET').toUpperCase();
  const unsafe = ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method);
  const res = await fetch(url, {
    credentials: 'include',
    headers: {
      ...(options?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(unsafe && csrfToken && url !== '/api/auth/login' ? { 'X-CSRF-Token': csrfToken } : {}),
      ...options?.headers,
    },
    ...options,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) {
        if (typeof data.detail === 'string') detail = data.detail;
        else if (Array.isArray(data.detail)) {
          detail = data.detail.map((item: { msg?: string; loc?: (string | number)[] }) => {
            const field = item.loc?.filter((part) => part !== 'body').join(' ');
            return field ? `${field}: ${item.msg ?? 'Invalid value'}` : (item.msg ?? 'Invalid value');
          }).join('. ');
        } else detail = JSON.stringify(data.detail);
      }
    } catch {
      // ignore json parse error
    }
    if (res.status === 401 && url !== '/api/auth/login') {
      csrfToken = '';
      window.dispatchEvent(new CustomEvent('ews-auth-expired'));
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
  login: async (username: string, password: string) => {
    const user = await request<AuthUser>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    });
    csrfToken = user.csrf_token;
    return user;
  },

  getCurrentUser: async () => {
    const user = await request<AuthUser>('/api/auth/me');
    csrfToken = user.csrf_token;
    return user;
  },

  logout: async () => {
    await request<{ message: string }>('/api/auth/logout', { method: 'POST' });
    csrfToken = '';
  },

  changePassword: (currentPassword: string, newPassword: string, confirmPassword: string) =>
    request<{ message: string; revoked_sessions: number }>('/api/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      }),
    }),

  listSessions: () => request<AdminSession[]>('/api/auth/sessions'),

  revokeSession: (sessionId: number) =>
    request<{ message: string }>(`/api/auth/sessions/${sessionId}`, { method: 'DELETE' }),

  revokeOtherSessions: () =>
    request<{ revoked_count: number }>('/api/auth/sessions/revoke-others', { method: 'POST' }),

  listAuditLogs: (params: { page?: number; action?: string; success?: string; search?: string }) => {
    const qs = new URLSearchParams();
    if (params.page) qs.set('page', String(params.page));
    if (params.action) qs.set('action', params.action);
    if (params.success) qs.set('success', params.success);
    if (params.search) qs.set('search', params.search);
    return request<PaginatedAuditLogs>(`/api/audit-logs?${qs.toString()}`);
  },

  listAcademicSessions: () => request<AcademicSession[]>('/api/academic-sessions'),
  createAcademicSession: (payload: Record<string, unknown>) => request<AcademicSession>('/api/academic-sessions', { method:'POST', body:JSON.stringify(payload) }),
  listCourses: () => request<Course[]>('/api/courses'),
  createCourse: (payload: Record<string, unknown>) => request<Course>('/api/courses', { method:'POST', body:JSON.stringify(payload) }),
  listSections: () => request<Section[]>('/api/sections'),
  createSection: (payload: Record<string, unknown>) => request<Section>('/api/sections', { method:'POST', body:JSON.stringify(payload) }),
  listEnrollments: (sectionId:number) => request<Enrollment[]>(`/api/sections/${sectionId}/enrollments`),
  enroll: (payload: Record<string, unknown>) => request<Enrollment>('/api/enrollments', { method:'POST', body:JSON.stringify(payload) }),
  listAttendanceSessions: (sectionId:number) => request<AttendanceSession[]>(`/api/attendance/sessions?section_id=${sectionId}`),
  createAttendanceSession: (payload: Record<string, unknown>) => request<AttendanceSession>('/api/attendance/sessions', { method:'POST', body:JSON.stringify(payload) }),
  getAttendanceSession: (id:number) => request<AttendanceSession>(`/api/attendance/sessions/${id}`),
  saveAttendance: (id:number, records:unknown[]) => request<AttendanceSession>(`/api/attendance/sessions/${id}/records`, { method:'PUT', body:JSON.stringify({records}) }),
  finalizeAttendance: (id:number) => request<AttendanceSession>(`/api/attendance/sessions/${id}/finalize`, { method:'POST' }),
  correctAttendance: (id:number, payload:Record<string,unknown>) => request(`/api/attendance/records/${id}/correct`, { method:'POST', body:JSON.stringify(payload) }),
  attendanceSummaries: (sectionId:number) => request<AttendanceSummary[]>(`/api/attendance/summaries?section_id=${sectionId}`),
  attendanceHistory: () => request<AttendanceHistoryRow[]>('/api/attendance/my-history'),
  attendanceCorrections: (recordId:number) => request(`/api/attendance/records/${recordId}/corrections`),
  lmsSections: () => request<LmsSection[]>('/api/lms/sections'),
  adminAccounts: () => request<AuthUser[]>('/api/admin/accounts'),
  provisionAccount: (payload:Record<string,unknown>) => request('/api/admin/accounts',{method:'POST',body:JSON.stringify(payload)}),
  assignTeacher: (payload:Record<string,unknown>) => request('/api/admin/teacher-assignments',{method:'POST',body:JSON.stringify(payload)}),
  listTeacherAssignments: () => request<{id:number;teacher_user_id:number;teacher_username:string;section_id:number;section_name:string}[]>('/api/admin/teacher-assignments'),
  lmsMaterials: (sectionId:number) => request<LmsMaterial[]>(`/api/lms/materials?section_id=${sectionId}`),
  createMaterial: (payload:Record<string,unknown>) => request<LmsMaterial>('/api/lms/materials',{method:'POST',body:JSON.stringify(payload)}),
  lmsAssignments: (sectionId:number) => request<LmsAssignment[]>(`/api/lms/assignments?section_id=${sectionId}`),
  createAssignment: (payload:Record<string,unknown>) => request<LmsAssignment>('/api/lms/assignments',{method:'POST',body:JSON.stringify(payload)}),
  uploadAssignmentAttachment: (assignmentId:number,file:File) => { const f=new FormData(); f.append('file',file); return request(`/api/lms/assignments/${assignmentId}/attachment`,{method:'POST',body:f}); },
  listSubmissions: (assignmentId:number) => request<LmsSubmission[]>(`/api/lms/assignments/${assignmentId}/submissions`),
  gradeSubmission: (id:number,payload:Record<string,unknown>) => request(`/api/lms/submissions/${id}/grade`,{method:'POST',body:JSON.stringify(payload)}),
  submitAssignment: (id:number,text_body:string) => request(`/api/lms/assignments/${id}/submit`,{method:'POST',body:JSON.stringify({text_body})}),
  gradebook: (sectionId:number) => request<GradebookRow[]>(`/api/lms/gradebook?section_id=${sectionId}`),
  uploadMaterial: (sectionId:number, title:string, file:File, published:boolean) => { const f=new FormData(); f.append('file',file); return request(`/api/lms/materials/upload?section_id=${sectionId}&title=${encodeURIComponent(title)}&is_published=${published}`,{method:'POST',body:f}); },
  uploadSubmission: (assignmentId:number,file:File) => { const f=new FormData(); f.append('file',file); return request(`/api/lms/assignments/${assignmentId}/submit-file`,{method:'POST',body:f}); },
  listQuizzes: (sectionId:number) => request<LmsQuiz[]>(`/api/lms/quizzes?section_id=${sectionId}`),
  createQuiz: (payload:Record<string,unknown>) => request<LmsQuiz>('/api/lms/quizzes',{method:'POST',body:JSON.stringify(payload)}),
  addQuizQuestion: (quizId:number,payload:Record<string,unknown>) => request(`/api/lms/quizzes/${quizId}/questions`,{method:'POST',body:JSON.stringify(payload)}),
  publishQuiz: (quizId:number) => request(`/api/lms/quizzes/${quizId}/publish`,{method:'POST'}),
  listQuizAttempts: (quizId:number) => request<LmsQuizAttempt[]>(`/api/lms/quizzes/${quizId}/attempts`),
  publishQuizResult: (quizId:number,studentId:number) => request(`/api/lms/quizzes/${quizId}/publish-result/${studentId}`,{method:'POST'}),
  attemptQuiz: (quizId:number,answers:Record<string,number>) => request<{id:number;score:number;max_marks:number}>(`/api/lms/quizzes/${quizId}/attempt`,{method:'POST',body:JSON.stringify({answers})}),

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

};
