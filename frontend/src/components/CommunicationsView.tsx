import { useEffect, useState } from 'react';
import {
  CheckSquare,
  History,
  MailCheck,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { api } from '../api';
import type { EmailDeliveryLog, StakeholderReport } from '../types';
import { RiskBadge, StatusBadge } from './RiskBadge';

interface CommunicationsViewProps {
  onOpenStudent: (studentPk: number) => void;
  onDataChanged: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

export function CommunicationsView({
  onOpenStudent,
  onDataChanged,
  onNotify,
}: CommunicationsViewProps) {
  const [subTab, setSubTab] = useState<'queue' | 'logs'>('queue');
  const [reports, setReports] = useState<StakeholderReport[]>([]);
  const [logs, setLogs] = useState<EmailDeliveryLog[]>([]);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);

  const [statusFilter, setStatusFilter] = useState('ALL');
  const [stakeholderFilter, setStakeholderFilter] = useState('ALL');
  const [riskFilter, setRiskFilter] = useState('ALL');
  const [search, setSearch] = useState('');
  const [selectedIds, setSelectedIds] = useState<number[]>([]);

  const loadData = async () => {
    setLoading(true);
    try {
      const [repData, logData] = await Promise.all([
        api.listReports({
          status: statusFilter,
          stakeholder_type: stakeholderFilter,
          risk_category: riskFilter,
          search,
        }),
        api.getEmailLogs(),
      ]);
      setReports(repData);
      setLogs(logData);
      setSelectedIds([]);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load communications', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [statusFilter, stakeholderFilter, riskFilter, search]);

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const toggleSelectAll = () => {
    const actionable = reports.filter((r) => r.status !== 'SENT' && r.status !== 'REJECTED');
    if (selectedIds.length === actionable.length && actionable.length > 0) {
      setSelectedIds([]);
    } else {
      setSelectedIds(actionable.map((r) => r.id));
    }
  };

  const handleBulkGenerate = async () => {
    setBusy(true);
    try {
      const res = await api.generateFlaggedReports(false);
      await loadData();
      onDataChanged();
      onNotify(
        `Prepared ${res.reports_ready} stakeholder reports across ${res.flagged_students} flagged students.`
      );
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Bulk generation failed', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleBulkApprove = async () => {
    if (!selectedIds.length) return;
    setBusy(true);
    try {
      const res = await api.bulkApproveReports(selectedIds);
      await loadData();
      onDataChanged();
      onNotify(`Approved ${res.approved_count} reports.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Bulk approve failed', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleBulkSend = async () => {
    if (!selectedIds.length) return;
    setBusy(true);
    try {
      const res = await api.bulkSendReports(selectedIds, true);
      await loadData();
      onDataChanged();
      onNotify(`Dispatched ${res.sent_count} emails (${res.failed_count} failed).`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Bulk send failed', 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      {/* Header & Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setSubTab('queue')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold transition ${
              subTab === 'queue'
                ? 'bg-slate-900 text-white'
                : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            <MailCheck className="h-3.5 w-3.5" />
            Approval & Dispatch Queue ({reports.length})
          </button>
          <button
            type="button"
            onClick={() => setSubTab('logs')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold transition ${
              subTab === 'logs'
                ? 'bg-slate-900 text-white'
                : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            <History className="h-3.5 w-3.5" />
            Email Delivery Audit Log ({logs.length})
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={handleBulkGenerate}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Generate for All Flagged Students
          </button>
          {selectedIds.length > 0 && (
            <>
              <button
                type="button"
                disabled={busy}
                onClick={handleBulkApprove}
                className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                Approve Selected ({selectedIds.length})
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={handleBulkSend}
                className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
              >
                <Send className="h-3.5 w-3.5" />
                Send Selected ({selectedIds.length})
              </button>
            </>
          )}
        </div>
      </div>

      {subTab === 'queue' ? (
        <div className="space-y-4">
          {/* Filters */}
          <div className="grid grid-cols-1 gap-2.5 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-4">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search student or recipient..."
                className="w-full rounded-xl border border-slate-300 bg-slate-50 py-2 pl-8 pr-3 text-xs focus:border-indigo-500 focus:bg-white focus:outline-none"
              />
            </div>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="ALL">All Statuses</option>
              <option value="DRAFT">DRAFT (Pending Review)</option>
              <option value="APPROVED">APPROVED (Ready to Send)</option>
              <option value="SENT">SENT</option>
              <option value="FAILED">FAILED</option>
              <option value="REJECTED">REJECTED</option>
            </select>
            <select
              value={stakeholderFilter}
              onChange={(e) => setStakeholderFilter(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="ALL">All Stakeholders</option>
              <option value="instructor">Course Instructor</option>
              <option value="hod">Head of Department (HOD)</option>
              <option value="parent">Parent / Guardian</option>
            </select>
            <select
              value={riskFilter}
              onChange={(e) => setRiskFilter(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="ALL">All Risk Categories</option>
              <option value="Critical Risk">Critical Risk</option>
              <option value="High Risk">High Risk</option>
              <option value="Low Risk">Low Risk</option>
            </select>
          </div>

          {/* Queue Table */}
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="px-4 py-3">
                      <button
                        type="button"
                        onClick={toggleSelectAll}
                        title="Select all actionable drafts"
                        className="text-slate-500 hover:text-slate-900"
                      >
                        <CheckSquare className="h-4 w-4" />
                      </button>
                    </th>
                    <th className="px-4 py-3 font-semibold text-slate-600">Student</th>
                    <th className="px-4 py-3 font-semibold text-slate-600">Stakeholder</th>
                    <th className="px-4 py-3 font-semibold text-slate-600">Recipient</th>
                    <th className="px-4 py-3 font-semibold text-slate-600">Subject</th>
                    <th className="px-4 py-3 font-semibold text-slate-600">Generator</th>
                    <th className="px-4 py-3 font-semibold text-slate-600">Status</th>
                    <th className="px-4 py-3 text-right font-semibold text-slate-600">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {loading ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-10 text-center text-slate-500">
                        Loading drafts...
                      </td>
                    </tr>
                  ) : reports.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-12 text-center text-slate-500">
                        No stakeholder drafts found. Click{' '}
                        <strong>Generate for All Flagged Students</strong> above.
                      </td>
                    </tr>
                  ) : (
                    reports.map((rep) => {
                      const selectable = rep.status !== 'SENT' && rep.status !== 'REJECTED';
                      return (
                        <tr key={rep.id} className="hover:bg-slate-50">
                          <td className="px-4 py-3">
                            <input
                              type="checkbox"
                              disabled={!selectable}
                              checked={selectedIds.includes(rep.id)}
                              onChange={() => toggleSelect(rep.id)}
                              className="h-4 w-4 rounded border-slate-300 text-indigo-600"
                            />
                          </td>
                          <td className="px-4 py-3">
                            <button
                              type="button"
                              onClick={() => onOpenStudent(rep.student_pk)}
                              className="text-left hover:underline"
                            >
                              <div className="font-semibold text-slate-900">
                                {rep.student_name ?? `Student #${rep.student_pk}`}
                              </div>
                              <div className="mt-0.5 flex items-center gap-1.5">
                                <span className="font-mono text-[10px] text-slate-500">
                                  {rep.student_id}
                                </span>
                                {rep.risk_category && <RiskBadge category={rep.risk_category} />}
                              </div>
                            </button>
                          </td>
                          <td className="whitespace-nowrap px-4 py-3 font-semibold uppercase text-slate-600">
                            {rep.stakeholder_type}
                          </td>
                          <td className="px-4 py-3">
                            <div className="font-medium text-slate-800">{rep.recipient_name}</div>
                            <div className="text-[11px] text-slate-500">{rep.recipient_email}</div>
                          </td>
                          <td className="max-w-xs px-4 py-3">
                            <p className="truncate font-medium text-slate-800">{rep.subject}</p>
                          </td>
                          <td className="whitespace-nowrap px-4 py-3 text-[11px] text-slate-500">
                            <code>{rep.provider_used}</code>
                          </td>
                          <td className="whitespace-nowrap px-4 py-3">
                            <StatusBadge status={rep.status} />
                          </td>
                          <td className="whitespace-nowrap px-4 py-3 text-right">
                            <button
                              type="button"
                              onClick={() => onOpenStudent(rep.student_pk)}
                              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-50"
                            >
                              Review / Edit
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-4 py-3 font-semibold text-slate-600">Sent At</th>
                  <th className="px-4 py-3 font-semibold text-slate-600">Student ID</th>
                  <th className="px-4 py-3 font-semibold text-slate-600">Stakeholder</th>
                  <th className="px-4 py-3 font-semibold text-slate-600">Recipient</th>
                  <th className="px-4 py-3 font-semibold text-slate-600">Subject</th>
                  <th className="px-4 py-3 font-semibold text-slate-600">Delivery Mode</th>
                  <th className="px-4 py-3 font-semibold text-slate-600">Status & Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="px-4 py-12 text-center text-slate-500">
                      No emails have been dispatched yet.
                    </td>
                  </tr>
                ) : (
                  logs.map((log) => (
                    <tr key={log.id} className="hover:bg-slate-50">
                      <td className="whitespace-nowrap px-4 py-3 text-slate-600 tabular-nums">
                        {new Date(log.sent_at).toLocaleString()}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-mono font-semibold text-slate-700">
                        {log.student_id}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-semibold uppercase text-slate-600">
                        {log.stakeholder_type}
                      </td>
                      <td className="px-4 py-3 text-slate-700">{log.recipient_email}</td>
                      <td className="max-w-xs truncate px-4 py-3 font-medium text-slate-800">
                        {log.subject}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3">
                        <code className="rounded bg-slate-100 px-2 py-0.5 text-[11px]">
                          {log.delivery_mode}
                        </code>
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={log.delivery_status} />
                        <p className="mt-1 text-[11px] text-slate-500">{log.detail}</p>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
