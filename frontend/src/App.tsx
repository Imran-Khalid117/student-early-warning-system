import { useCallback, useEffect, useState } from 'react';
import {
  BarChart3,
  CheckCircle2,
  GraduationCap,
  LogOut,
  Mail,
  Plus,
  ShieldAlert,
  Upload,
  Users,
  X,
} from 'lucide-react';
import { api } from './api';
import { CommunicationsView } from './components/CommunicationsView';
import { AdminSecurityView } from './components/AdminSecurityView';
import { AttendanceView } from './components/AttendanceView';
import { LmsView } from './components/LmsView';
import { AdminLmsView } from './components/AdminLmsView';
import { DashboardView } from './components/DashboardView';
import { ImportModal } from './components/ImportModal';
import { LoginView } from './components/LoginView';
import { StudentDetailModal } from './components/StudentDetailModal';
import { StudentFormModal } from './components/StudentFormModal';
import { StudentsTableView } from './components/StudentsTableView';
import type {
  DashboardAnalytics,
  PaginatedStudents,
  Student,
  StudentFilters,
} from './types';
import type { AuthUser } from './api';

type NavTab = 'dashboard' | 'students' | 'communications' | 'attendance' | 'lms' | 'security';

const DEFAULT_FILTERS: StudentFilters = {
  search: '',
  program_class: 'ALL',
  risk_category: 'ALL',
  attendance_filter: 'all',
  marks_filter: 'all',
  sort_by: 'risk_score',
  sort_dir: 'desc',
  page: 1,
  page_size: 12,
};

export function App() {
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<NavTab>('dashboard');
  const [analytics, setAnalytics] = useState<DashboardAnalytics | null>(null);
  const [studentsData, setStudentsData] = useState<PaginatedStudents | null>(null);
  const [filters, setFilters] = useState<StudentFilters>(DEFAULT_FILTERS);
  const [loadingDash, setLoadingDash] = useState(false);
  const [loadingTable, setLoadingTable] = useState(false);

  const [selectedStudentId, setSelectedStudentId] = useState<number | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [editingStudent, setEditingStudent] = useState<Student | null>(null);

  const [toast, setToast] = useState<{ msg: string; type: 'success' | 'error' } | null>(null);

  const notify = useCallback((msg: string, type: 'success' | 'error' = 'success') => {
    setToast({ msg, type });
    setTimeout(() => {
      setToast((curr) => (curr?.msg === msg ? null : curr));
    }, 4500);
  }, []);

  const refreshDashboard = useCallback(async () => {
    if (!authUser) return;
    setLoadingDash(true);
    try {
      const data = await api.getDashboard();
      setAnalytics(data);
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed to load dashboard', 'error');
    } finally {
      setLoadingDash(false);
    }
  }, [authUser, notify]);

  const refreshStudents = useCallback(async () => {
    if (!authUser) return;
    setLoadingTable(true);
    try {
      const data = await api.getStudents(filters);
      setStudentsData(data);
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed to load students', 'error');
    } finally {
      setLoadingTable(false);
    }
  }, [authUser, filters, notify]);

  useEffect(() => {
    api.getCurrentUser()
      .then(setAuthUser)
      .catch(() => setAuthUser(null))
      .finally(() => setAuthLoading(false));
    const expired = () => setAuthUser(null);
    window.addEventListener('ews-auth-expired', expired);
    return () => window.removeEventListener('ews-auth-expired', expired);
  }, []);

  const refreshAll = useCallback(() => {
    refreshDashboard();
    refreshStudents();
  }, [refreshDashboard, refreshStudents]);

  useEffect(() => {
    refreshDashboard();
  }, [refreshDashboard]);

  useEffect(() => {
    refreshStudents();
  }, [refreshStudents]);

  const handleLoadSample = async () => {
    try {
      const res = await api.loadSampleDataset();
      refreshAll();
      notify(`Loaded ${res.total} fictional students (${res.created} new, ${res.updated} updated).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed to load sample dataset', 'error');
    }
  };

  const handleGenerateFlagged = async () => {
    try {
      const res = await api.generateFlaggedReports(false);
      refreshAll();
      notify(
        `Generated ${res.reports_ready} stakeholder reports for ${res.flagged_students} flagged students.`
      );
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed to generate reports', 'error');
    }
  };

  const handleDeleteStudent = async (student: Student) => {
    if (!window.confirm(`Delete ${student.full_name} (${student.student_id})?`)) return;
    try {
      await api.deleteStudent(student.id);
      refreshAll();
      notify(`Deleted student ${student.student_id}.`);
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Delete failed', 'error');
    }
  };

  const handleLogin = async (username: string, password: string) => {
    const user = await api.login(username, password);
    setAuthUser(user);
  };

  const handleLogout = async () => {
    try {
      await api.logout();
    } finally {
      setAuthUser(null);
      setAnalytics(null);
      setStudentsData(null);
    }
  };

  const navItems: { key: NavTab; label: string; icon: typeof BarChart3; badge?: number }[] = [
    { key: 'dashboard', label: 'Analytics Dashboard', icon: BarChart3 },
    {
      key: 'students',
      label: 'Students & Risk Table',
      icon: Users,
      badge: analytics?.kpis.total_students,
    },
    {
      key: 'communications',
      label: 'Stakeholder Emails',
      icon: Mail,
      badge: analytics?.kpis.emails_pending,
    },
    { key: 'attendance', label: 'Attendance', icon: CheckCircle2 },
    ...((authUser?.role ?? 'admin') !== 'admin' ? [{ key: 'lms' as NavTab, label: 'Learning', icon: GraduationCap }] : [{ key: 'lms' as NavTab, label: 'LMS', icon: GraduationCap }]),
    { key: 'security', label: 'Administrator Security', icon: ShieldAlert },
  ];

  if (authLoading) {
    return <div className="flex min-h-screen items-center justify-center bg-slate-100 text-sm text-slate-500">Checking session…</div>;
  }

  if (!authUser) {
    return <LoginView onLogin={handleLogin} />;
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 lg:flex">
      {/* Sidebar */}
      <aside className="flex w-full flex-col border-b border-slate-200 bg-slate-900 text-white lg:min-h-screen lg:w-64 lg:shrink-0 lg:border-b-0 lg:border-r">
        <div className="flex items-center gap-3 border-b border-slate-800 px-5 py-5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white shadow">
            <GraduationCap className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight">AcademyXAI</div>
            <div className="text-[11px] text-slate-400">Early Warning Framework</div>
          </div>
        </div>

        <nav className="flex gap-1 overflow-x-auto p-3 lg:flex-1 lg:flex-col">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => setActiveTab(item.key)}
                className={`flex items-center justify-between whitespace-nowrap rounded-xl px-3.5 py-2.5 text-xs font-semibold transition ${
                  active
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                {typeof item.badge === 'number' && item.badge > 0 && (
                  <span
                    className={`ml-2 rounded-full px-2 py-0.5 text-[10px] ${
                      active ? 'bg-indigo-500 text-white' : 'bg-slate-800 text-slate-300'
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="hidden border-t border-slate-800 p-4 text-[11px] text-slate-400 lg:block">
          <div className="flex items-center gap-1.5 font-semibold text-slate-200">
            <ShieldAlert className="h-3.5 w-3.5 text-amber-400" />
            Deterministic Thresholds
          </div>
          <p className="mt-1 leading-relaxed">
            Attendance &lt; 75% or Marks &lt; 50% triggers High Risk; both trigger Critical Risk.
            GenAI never alters risk status.
          </p>
          <div className="mt-3 border-t border-slate-800 pt-3 text-[11px] font-semibold text-indigo-300">
            Developed by Tahir Mehmood
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white/95 px-6 py-4 backdrop-blur">
          <div>
            <h1 className="text-base font-bold text-slate-900">
              Explainable GenAI Student Early Warning System
            </h1>
            <p className="text-xs text-slate-500">
              Automated Academy Risk Detection & Multi-Stakeholder Communication ·{' '}
              <span className="font-semibold text-indigo-600">Developed by Tahir Mehmood</span>
            </p>
          </div>
          <div className="flex items-center gap-2">
            <div className="hidden text-right sm:block">
              <div className="text-xs font-semibold text-slate-700">{authUser.username}</div>
              <div className="text-[10px] uppercase tracking-wide text-slate-400">Administrator</div>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <LogOut className="h-3.5 w-3.5" />
              Logout
            </button>
            <button
              type="button"
              onClick={() => setImportOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Upload className="h-3.5 w-3.5" />
              Import CSV / Excel
            </button>
            <button
              type="button"
              onClick={() => {
                setEditingStudent(null);
                setFormOpen(true);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Student
            </button>
          </div>
        </header>

        <main className="flex-1 p-6">
          {activeTab === 'dashboard' && (
            <DashboardView
              analytics={analytics}
              loading={loadingDash}
              onLoadSample={handleLoadSample}
              onGenerateFlagged={handleGenerateFlagged}
              onOpenStudent={(id) => setSelectedStudentId(id)}
              onFilterNavigate={(preset) => {
                setFilters({
                  ...DEFAULT_FILTERS,
                  risk_category: preset.risk_category ?? 'ALL',
                  attendance_filter: preset.attendance_filter ?? 'all',
                  marks_filter: preset.marks_filter ?? 'all',
                });
                setActiveTab('students');
              }}
            />
          )}

          {activeTab === 'students' && (
            <StudentsTableView
              data={studentsData}
              classes={analytics?.classes ?? []}
              filters={filters}
              loading={loadingTable}
              onFiltersChange={(next) => setFilters((prev) => ({ ...prev, ...next }))}
              onOpenStudent={(id) => setSelectedStudentId(id)}
              onEditStudent={(st) => {
                setEditingStudent(st);
                setFormOpen(true);
              }}
              onDeleteStudent={handleDeleteStudent}
              onAddStudent={() => {
                setEditingStudent(null);
                setFormOpen(true);
              }}
            />
          )}

          {activeTab === 'communications' && (
            <CommunicationsView
              onOpenStudent={(id) => setSelectedStudentId(id)}
              onDataChanged={refreshAll}
              onNotify={notify}
            />
          )}

          {activeTab === 'attendance' && <AttendanceView role={authUser.role} onNotify={notify} />}
          {activeTab === 'lms' && authUser.role !== 'admin' && <LmsView role={authUser.role} onNotify={notify} />}
          {activeTab === 'lms' && authUser.role === 'admin' && <AdminLmsView onNotify={notify} />}

          {activeTab === 'security' && <AdminSecurityView onNotify={notify} />}
        </main>

        <footer className="border-t border-slate-200 bg-white px-6 py-3 text-center text-xs text-slate-500">
          Explainable Generative AI Student Early Warning System ·{' '}
          <span className="font-semibold text-slate-700">Developed by Tahir Mehmood</span>
        </footer>
      </div>

      {/* Modals */}
      <StudentDetailModal
        studentId={selectedStudentId}
        onClose={() => setSelectedStudentId(null)}
        onDataChanged={refreshAll}
        onNotify={notify}
      />

      <StudentFormModal
        open={formOpen}
        initialStudent={editingStudent}
        onClose={() => {
          setFormOpen(false);
          setEditingStudent(null);
        }}
        onSaved={refreshAll}
        onNotify={notify}
      />

      <ImportModal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        onImported={refreshAll}
        onNotify={notify}
      />

      {/* Toast Notification */}
      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 flex items-center gap-2.5 rounded-xl border px-4 py-3 text-xs font-semibold shadow-lg ${
            toast.type === 'error'
              ? 'border-rose-200 bg-rose-50 text-rose-800'
              : 'border-emerald-200 bg-emerald-50 text-emerald-900'
          }`}
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{toast.msg}</span>
          <button type="button" onClick={() => setToast(null)} className="ml-1 opacity-60 hover:opacity-100">
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}
    </div>
  );
}

export default App;
