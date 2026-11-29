import {
  AlertTriangle,
  BellRing,
  BookOpenCheck,
  CheckCircle2,
  Database,
  MailCheck,
  ShieldAlert,
  Sparkles,
  UserCheck,
  Users,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from 'recharts';
import type { DashboardAnalytics } from '../types';

interface DashboardViewProps {
  analytics: DashboardAnalytics | null;
  loading: boolean;
  onLoadSample: () => void;
  onGenerateFlagged: () => void;
  onOpenStudent: (id: number) => void;
  onFilterNavigate: (preset: {
    risk_category?: string;
    attendance_filter?: string;
    marks_filter?: string;
  }) => void;
}

const RISK_COLORS: Record<string, string> = {
  'Critical Risk': '#ef4444',
  'High Risk': '#f59e0b',
  'Low Risk': '#10b981',
};

export function DashboardView({
  analytics,
  loading,
  onLoadSample,
  onGenerateFlagged,
  onOpenStudent,
  onFilterNavigate,
}: DashboardViewProps) {
  if (loading && !analytics) {
    return (
      <div className="flex h-64 items-center justify-center text-slate-500">
        Loading analytics dashboard...
      </div>
    );
  }

  const totalStudents = analytics?.kpis.total_students ?? 0;

  if (!analytics || totalStudents === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center shadow-sm">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
          <Database className="h-7 w-7" />
        </div>
        <h2 className="text-xl font-bold text-slate-900">
          No Student Academic Records Loaded Yet
        </h2>
        <p className="mx-auto mt-2 max-w-xl text-sm text-slate-600">
          Load the built-in fictional dataset of 36 students (covering Critical Risk, High Risk,
          boundary 75%/50% cases, and Low Risk scenarios with 5-week historical trends) or upload
          your own CSV / Excel (.xlsx) roster.
        </p>
        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          <button
            onClick={onLoadSample}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
          >
            <Sparkles className="h-4 w-4" />
            Load 36-Student Sample Dataset
          </button>
          <a
            href="/api/students/sample-csv"
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            Download Sample CSV
          </a>
        </div>
      </div>
    );
  }

  const { kpis } = analytics;
  const criticalPoints = analytics.scatterplot_data.filter(
    (d) => d.risk_category === 'Critical Risk'
  );
  const highPoints = analytics.scatterplot_data.filter((d) => d.risk_category === 'High Risk');
  const lowPoints = analytics.scatterplot_data.filter((d) => d.risk_category === 'Low Risk');

  const kpiCards = [
    {
      label: 'Total Students',
      value: kpis.total_students,
      sub: `Avg Att ${kpis.avg_attendance}% · Avg Marks ${kpis.avg_marks}%`,
      icon: Users,
      tone: 'bg-slate-900 text-white',
      onClick: () => onFilterNavigate({}),
    },
    {
      label: 'Low Risk Students',
      value: kpis.low_risk_students,
      sub: 'Attendance >= 75% & Marks >= 50%',
      icon: CheckCircle2,
      tone: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      onClick: () => onFilterNavigate({ risk_category: 'Low Risk' }),
    },
    {
      label: 'High Risk Students',
      value: kpis.high_risk_students,
      sub: '1 criterion below threshold',
      icon: AlertTriangle,
      tone: 'bg-amber-50 text-amber-800 border-amber-200',
      onClick: () => onFilterNavigate({ risk_category: 'High Risk' }),
    },
    {
      label: 'Critical Risk Students',
      value: kpis.critical_risk_students,
      sub: 'Both attendance & marks below cutoff',
      icon: ShieldAlert,
      tone: 'bg-red-50 text-red-700 border-red-200',
      onClick: () => onFilterNavigate({ risk_category: 'Critical Risk' }),
    },
    {
      label: 'Attendance < 75%',
      value: kpis.attendance_below_75,
      sub: 'Violated attendance threshold',
      icon: UserCheck,
      tone: 'bg-orange-50 text-orange-700 border-orange-200',
      onClick: () => onFilterNavigate({ attendance_filter: 'below_75' }),
    },
    {
      label: 'Academic Marks < 50%',
      value: kpis.marks_below_50,
      sub: 'Violated academic target',
      icon: BookOpenCheck,
      tone: 'bg-rose-50 text-rose-700 border-rose-200',
      onClick: () => onFilterNavigate({ marks_filter: 'below_50' }),
    },
    {
      label: 'Total Alerts Generated',
      value: kpis.total_alerts_generated,
      sub: 'Instructor, HOD & Guardian drafts',
      icon: BellRing,
      tone: 'bg-indigo-50 text-indigo-700 border-indigo-200',
      onClick: undefined,
    },
    {
      label: 'Emails Pending Action',
      value: kpis.emails_pending,
      sub: `${kpis.emails_sent} emails dispatched`,
      icon: MailCheck,
      tone: 'bg-violet-50 text-violet-700 border-violet-200',
      onClick: undefined,
    },
  ];

  return (
    <div className="space-y-6">
      {/* Top Action Banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Deterministic Early Risk Detection & GenAI Communication Overview
          </h2>
          <p className="text-xs text-slate-500">
            Rule thresholds: Attendance &ge; 75% and Academic Marks &ge; 50%. Click any KPI card or
            scatterplot student marker to inspect explanations.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={onLoadSample}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Database className="h-3.5 w-3.5 text-slate-500" />
            Reload Sample (36)
          </button>
          <button
            onClick={onGenerateFlagged}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Generate Stakeholder Drafts for Flagged Students
          </button>
        </div>
      </div>

      {/* 8 KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpiCards.map((card) => {
          const Icon = card.icon;
          const isDark = card.tone.includes('bg-slate-900');
          return (
            <button
              key={card.label}
              type="button"
              onClick={card.onClick}
              disabled={!card.onClick}
              className={`group flex flex-col justify-between rounded-2xl border p-4 text-left shadow-sm transition ${
                isDark
                  ? 'border-slate-900 bg-slate-900 text-white hover:bg-slate-800'
                  : 'border-slate-200 bg-white hover:border-indigo-300 hover:shadow'
              } ${!card.onClick ? 'cursor-default' : 'cursor-pointer'}`}
            >
              <div className="flex items-start justify-between">
                <span
                  className={`text-xs font-medium ${isDark ? 'text-slate-300' : 'text-slate-500'}`}
                >
                  {card.label}
                </span>
                <span
                  className={`flex h-8 w-8 items-center justify-center rounded-xl border ${
                    isDark ? 'border-slate-700 bg-slate-800 text-indigo-300' : card.tone
                  }`}
                >
                  <Icon className="h-4 w-4" />
                </span>
              </div>
              <div className="mt-2 flex items-baseline justify-between">
                <span
                  className={`text-3xl font-bold tracking-tight tabular-nums ${
                    isDark ? 'text-white' : 'text-slate-900'
                  }`}
                >
                  {card.value}
                </span>
              </div>
              <p className={`mt-1.5 text-[11px] ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                {card.sub}
              </p>
            </button>
          );
        })}
      </div>

      {/* Charts Row 1: Risk Donut + Attendance vs Marks Scatterplot */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-4">
          <h3 className="text-sm font-semibold text-slate-900">Student Risk Distribution</h3>
          <p className="text-xs text-slate-500">Deterministic rule classification breakdown</p>
          <div className="mt-3 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={analytics.risk_distribution}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={56}
                  outerRadius={86}
                  paddingAngle={3}
                >
                  {analytics.risk_distribution.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend verticalAlign="bottom" height={32} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Attendance vs. Academic Marks Scatterplot
              </h3>
              <p className="text-xs text-slate-500">
                Dashed lines mark 75% attendance and 50% academic marks thresholds · Click a point
                for XAI profile
              </p>
            </div>
          </div>
          <div className="mt-3 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 10, right: 20, bottom: 10, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis
                  type="number"
                  dataKey="attendance"
                  name="Attendance"
                  unit="%"
                  domain={[0, 100]}
                  tick={{ fontSize: 11 }}
                />
                <YAxis
                  type="number"
                  dataKey="marks"
                  name="Marks"
                  unit="%"
                  domain={[0, 100]}
                  tick={{ fontSize: 11 }}
                />
                <ZAxis range={[65, 65]} />
                <ReferenceLine
                  x={75}
                  stroke="#ef4444"
                  strokeDasharray="5 5"
                  label={{ value: '75% Att', position: 'top', fill: '#ef4444', fontSize: 11 }}
                />
                <ReferenceLine
                  y={50}
                  stroke="#ef4444"
                  strokeDasharray="5 5"
                  label={{ value: '50% Marks', position: 'right', fill: '#ef4444', fontSize: 11 }}
                />
                <Tooltip
                  cursor={{ strokeDasharray: '3 3' }}
                  content={({ active, payload }) => {
                    if (!active || !payload?.length) return null;
                    const p = payload[0].payload;
                    return (
                      <div className="rounded-xl border border-slate-200 bg-white p-3 text-xs shadow-lg">
                        <p className="font-bold text-slate-900">
                          {p.full_name} ({p.student_id})
                        </p>
                        <p className="text-slate-500">{p.program_class}</p>
                        <p className="mt-1">
                          Attendance: <span className="font-semibold">{p.attendance}%</span>
                        </p>
                        <p>
                          Marks: <span className="font-semibold">{p.marks}%</span>
                        </p>
                        <p className="mt-1 font-semibold" style={{ color: RISK_COLORS[p.risk_category] }}>
                          {p.risk_category} (Score: {p.risk_score})
                        </p>
                      </div>
                    );
                  }}
                />
                <Legend />
                <Scatter
                  name="Critical Risk"
                  data={criticalPoints}
                  fill="#ef4444"
                  onClick={(pt) => pt?.id && onOpenStudent(pt.id)}
                  className="cursor-pointer"
                />
                <Scatter
                  name="High Risk"
                  data={highPoints}
                  fill="#f59e0b"
                  onClick={(pt) => pt?.id && onOpenStudent(pt.id)}
                  className="cursor-pointer"
                />
                <Scatter
                  name="Low Risk"
                  data={lowPoints}
                  fill="#10b981"
                  onClick={(pt) => pt?.id && onOpenStudent(pt.id)}
                  className="cursor-pointer"
                />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2: Attendance Distribution & Academic Performance Distribution */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900">Attendance Distribution</h3>
          <p className="text-xs text-slate-500">
            Red buckets fall below the mandatory 75% attendance cutoff
          </p>
          <div className="mt-3 h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.attendance_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="bucket" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Students" radius={[6, 6, 0, 0]}>
                  {analytics.attendance_distribution.map((b) => (
                    <Cell
                      key={b.bucket}
                      fill={b.below_threshold ? '#f97316' : '#10b981'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900">
            Academic Performance Distribution
          </h3>
          <p className="text-xs text-slate-500">
            Rose buckets fall below the minimum 50% academic marks target
          </p>
          <div className="mt-3 h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.marks_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="bucket" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Students" radius={[6, 6, 0, 0]}>
                  {analytics.marks_distribution.map((b) => (
                    <Cell
                      key={b.bucket}
                      fill={b.below_threshold ? '#ef4444' : '#6366f1'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 3: Risk by Class/Semester + Weekly Risk Trend */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900">Risk by Class / Semester</h3>
          <p className="text-xs text-slate-500">Stacked breakdown per cohort</p>
          <div className="mt-3 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.risk_by_class}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="program_class" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="Critical Risk" stackId="a" fill="#ef4444" />
                <Bar dataKey="High Risk" stackId="a" fill="#f59e0b" />
                <Bar dataKey="Low Risk" stackId="a" fill="#10b981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900">
            Weekly Risk Trend (Historical Snapshots)
          </h3>
          <p className="text-xs text-slate-500">
            Tracks early risk emergence across assessment checkpoints
          </p>
          <div className="mt-3 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={analytics.risk_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Area
                  type="monotone"
                  dataKey="Critical Risk"
                  stroke="#ef4444"
                  fill="#fee2e2"
                  strokeWidth={2}
                />
                <Area
                  type="monotone"
                  dataKey="High Risk"
                  stroke="#f59e0b"
                  fill="#fef3c7"
                  strokeWidth={2}
                />
                <Area
                  type="monotone"
                  dataKey="Low Risk"
                  stroke="#10b981"
                  fill="#d1fae5"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
