import type { ReportStatus, RiskCategory } from '../types';

export function RiskBadge({ category }: { category: RiskCategory | string }) {
  const styles: Record<string, string> = {
    'Critical Risk': 'bg-red-50 text-red-700 border-red-200 ring-red-500/20',
    'High Risk': 'bg-amber-50 text-amber-800 border-amber-200 ring-amber-500/20',
    'Low Risk': 'bg-emerald-50 text-emerald-700 border-emerald-200 ring-emerald-500/20',
  };
  const dots: Record<string, string> = {
    'Critical Risk': 'bg-red-500',
    'High Risk': 'bg-amber-500',
    'Low Risk': 'bg-emerald-500',
  };
  const cls = styles[category] ?? 'bg-slate-100 text-slate-700 border-slate-200';
  const dot = dots[category] ?? 'bg-slate-400';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${cls}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      {category}
    </span>
  );
}

export function StatusBadge({ status }: { status: ReportStatus | string }) {
  const styles: Record<string, string> = {
    DRAFT: 'bg-slate-100 text-slate-700 border-slate-200',
    APPROVED: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    SENT: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    FAILED: 'bg-red-50 text-red-700 border-red-200',
    REJECTED: 'bg-rose-50 text-rose-700 border-rose-200',
  };
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-semibold tracking-wide ${
        styles[status] ?? styles.DRAFT
      }`}
    >
      {status}
    </span>
  );
}
