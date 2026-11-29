import { useEffect, useState } from 'react';
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Cpu,
  Edit3,
  Mail,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  User,
  X,
  XCircle,
} from 'lucide-react';
import { api } from '../api';
import type { StakeholderReport, StakeholderType, StudentDetail } from '../types';
import { RiskBadge, StatusBadge } from './RiskBadge';

interface StudentDetailModalProps {
  studentId: number | null;
  onClose: () => void;
  onDataChanged: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

const STAKEHOLDER_TABS: { key: StakeholderType; label: string; desc: string }[] = [
  { key: 'instructor', label: 'Course Instructor', desc: 'Actionable & academic tone' },
  { key: 'hod', label: 'Head of Department (HOD)', desc: 'Formal & analytical record' },
  { key: 'parent', label: 'Father / Parent / Guardian', desc: 'Empathetic & non-technical' },
];

export function StudentDetailModal({
  studentId,
  onClose,
  onDataChanged,
  onNotify,
}: StudentDetailModalProps) {
  const [detail, setDetail] = useState<StudentDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [activeTab, setActiveTab] = useState<StakeholderType>('instructor');
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editSubject, setEditSubject] = useState('');
  const [editBody, setEditBody] = useState('');

  const loadDetail = async (id: number) => {
    setLoading(true);
    try {
      const res = await api.getStudentDetail(id);
      setDetail(res);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load student details', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (studentId !== null) {
      loadDetail(studentId);
      setEditingId(null);
    } else {
      setDetail(null);
    }
  }, [studentId]);

  if (studentId === null) return null;

  const latestReportForTab = (tab: StakeholderType): StakeholderReport | undefined =>
    detail?.reports.find((r) => r.stakeholder_type === tab);

  const handleGenerateAll = async (regenerate = false) => {
    if (!detail) return;
    setBusy(true);
    try {
      await api.generateStudentReports(detail.id, ['instructor', 'hod', 'parent'], regenerate);
      await loadDetail(detail.id);
      onDataChanged();
      onNotify(
        regenerate
          ? 'Regenerated all 3 stakeholder drafts.'
          : 'Generated stakeholder drafts for Instructor, HOD, and Parent.'
      );
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Generation failed', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleSaveEdit = async (reportId: number) => {
    if (!detail) return;
    setBusy(true);
    try {
      await api.updateReport(reportId, { subject: editSubject, body: editBody });
      setEditingId(null);
      await loadDetail(detail.id);
      onDataChanged();
      onNotify('Draft updated successfully.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to save edit', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleApprove = async (reportId: number) => {
    if (!detail) return;
    setBusy(true);
    try {
      await api.approveReport(reportId);
      await loadDetail(detail.id);
      onDataChanged();
      onNotify('Report approved for dispatch.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Approve failed', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleReject = async (reportId: number) => {
    if (!detail) return;
    setBusy(true);
    try {
      await api.rejectReport(reportId);
      await loadDetail(detail.id);
      onDataChanged();
      onNotify('Report marked as rejected.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Reject failed', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleSend = async (report: StakeholderReport) => {
    if (!detail) return;
    setBusy(true);
    try {
      const res = await api.sendReport(report.id, report.status === 'DRAFT');
      await loadDetail(detail.id);
      onDataChanged();
      onNotify(
        res.delivery_log.delivery_status === 'SENT'
          ? `Email sent (${res.delivery_log.delivery_mode}) to ${report.recipient_email}`
          : `Email dispatch failed: ${res.delivery_log.detail}`,
        res.delivery_log.delivery_status === 'SENT' ? 'success' : 'error'
      );
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Send failed', 'error');
    } finally {
      setBusy(false);
    }
  };

  const currentReport = latestReportForTab(activeTab);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-end bg-slate-900/50 backdrop-blur-sm">
      <div className="flex h-full w-full max-w-5xl flex-col bg-slate-50 shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-4">
          {detail ? (
            <div className="flex flex-wrap items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                <User className="h-5 w-5" />
              </div>
              <div>
                <div className="flex items-center gap-2.5">
                  <h2 className="text-lg font-bold text-slate-900">{detail.full_name}</h2>
                  <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-600">
                    {detail.student_id}
                  </span>
                  <RiskBadge category={detail.risk_category} />
                </div>
                <p className="text-xs text-slate-500">
                  {detail.department} · {detail.program_class} ({detail.semester}) · {detail.course}
                </p>
              </div>
            </div>
          ) : (
            <div className="text-sm font-semibold text-slate-700">Loading Student Profile...</div>
          )}
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6">
          {loading || !detail ? (
            <div className="flex h-64 items-center justify-center text-sm text-slate-500">
              Loading explainability profile...
            </div>
          ) : (
            <div className="space-y-6">
              {/* Stakeholder Contacts & Metadata */}
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                <div className="rounded-xl border border-slate-200 bg-white p-3.5 text-xs">
                  <p className="font-semibold text-slate-400 uppercase">Course Instructor</p>
                  <p className="mt-1 font-semibold text-slate-900">{detail.instructor_name}</p>
                  <p className="text-slate-500">{detail.instructor_email}</p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-3.5 text-xs">
                  <p className="font-semibold text-slate-400 uppercase">Head of Department</p>
                  <p className="mt-1 font-semibold text-slate-900">{detail.hod_name}</p>
                  <p className="text-slate-500">{detail.hod_email}</p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-3.5 text-xs">
                  <p className="font-semibold text-slate-400 uppercase">Parent / Guardian</p>
                  <p className="mt-1 font-semibold text-slate-900">{detail.parent_name}</p>
                  <p className="text-slate-500">{detail.parent_email}</p>
                  {detail.phone_number && <p className="text-slate-400">{detail.phone_number}</p>}
                </div>
              </div>

              {/* Explainable AI (XAI) Panel */}
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <Cpu className="h-4 w-4 text-indigo-600" />
                      <h3 className="text-sm font-bold text-slate-900">
                        Explainable AI (XAI) — Transparent Rule-Based Analysis
                      </h3>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">{detail.xai.method}</p>
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-right">
                    <div className="text-[10px] font-semibold uppercase text-slate-400">
                      Supplementary Risk Score
                    </div>
                    <div className="text-xl font-bold text-slate-900 tabular-nums">
                      {detail.xai.supplementary_risk_score}
                      <span className="text-xs font-normal text-slate-400"> / 100</span>
                    </div>
                  </div>
                </div>

                {/* Threshold Comparison Bars */}
                <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
                  {/* Attendance Bar */}
                  <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-slate-700">Attendance Rate</span>
                      <span className="tabular-nums">
                        <strong
                          className={
                            detail.xai.actual_attendance < 75 ? 'text-red-600' : 'text-emerald-700'
                          }
                        >
                          {detail.xai.actual_attendance.toFixed(1)}%
                        </strong>{' '}
                        <span className="text-slate-400">
                          / {detail.xai.required_attendance}% req ({detail.classes_attended}/
                          {detail.total_classes_held} classes)
                        </span>
                      </span>
                    </div>
                    <div className="relative mt-2.5 h-3 w-full overflow-hidden rounded-full bg-slate-200">
                      <div
                        className={`h-full rounded-full transition-all ${
                          detail.xai.actual_attendance < 75 ? 'bg-red-500' : 'bg-emerald-500'
                        }`}
                        style={{ width: `${Math.min(100, detail.xai.actual_attendance)}%` }}
                      />
                      <div
                        title="Required 75% threshold"
                        className="absolute bottom-0 top-0 w-0.5 bg-slate-900"
                        style={{ left: '75%' }}
                      />
                    </div>
                    <p className="mt-2 text-[11px] text-slate-600">
                      {detail.xai.attendance_deficit > 0 ? (
                        <span className="font-semibold text-red-600">
                          Deficit: -{detail.xai.attendance_deficit.toFixed(1)} percentage points
                          below 75%
                        </span>
                      ) : (
                        <span className="font-semibold text-emerald-700">
                          Margin: +{detail.xai.attendance_margin.toFixed(1)} percentage points
                          above 75%
                        </span>
                      )}
                    </p>
                  </div>

                  {/* Marks Bar */}
                  <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-slate-700">Academic Marks</span>
                      <span className="tabular-nums">
                        <strong
                          className={
                            detail.xai.actual_marks < 50 ? 'text-red-600' : 'text-emerald-700'
                          }
                        >
                          {detail.xai.actual_marks.toFixed(1)}%
                        </strong>{' '}
                        <span className="text-slate-400">
                          / {detail.xai.required_marks}% req ({detail.obtained_marks}/
                          {detail.total_marks} marks)
                        </span>
                      </span>
                    </div>
                    <div className="relative mt-2.5 h-3 w-full overflow-hidden rounded-full bg-slate-200">
                      <div
                        className={`h-full rounded-full transition-all ${
                          detail.xai.actual_marks < 50 ? 'bg-red-500' : 'bg-indigo-600'
                        }`}
                        style={{ width: `${Math.min(100, detail.xai.actual_marks)}%` }}
                      />
                      <div
                        title="Required 50% threshold"
                        className="absolute bottom-0 top-0 w-0.5 bg-slate-900"
                        style={{ left: '50%' }}
                      />
                    </div>
                    <p className="mt-2 text-[11px] text-slate-600">
                      {detail.xai.marks_deficit > 0 ? (
                        <span className="font-semibold text-red-600">
                          Deficit: -{detail.xai.marks_deficit.toFixed(1)} percentage points below
                          50%
                        </span>
                      ) : (
                        <span className="font-semibold text-emerald-700">
                          Margin: +{detail.xai.marks_margin.toFixed(1)} percentage points above 50%
                        </span>
                      )}
                    </p>
                  </div>
                </div>

                {/* Rule Trace & Feature Contributions */}
                <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <div className="rounded-xl border border-slate-200 p-4">
                    <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                      Deterministic Rule Trace
                    </h4>
                    <div className="mt-2.5 space-y-2">
                      {detail.xai.rule_trace.map((rule) => (
                        <div
                          key={rule.rule_id}
                          className={`rounded-lg border p-2.5 text-xs ${
                            rule.triggered
                              ? 'border-rose-200 bg-rose-50/70'
                              : 'border-emerald-200 bg-emerald-50/60'
                          }`}
                        >
                          <div className="flex items-center justify-between font-semibold">
                            <span className="font-mono text-[11px]">{rule.rule_id}</span>
                            <span>{rule.triggered ? 'TRIGGERED' : 'PASSED'}</span>
                          </div>
                          <p className="mt-1 text-[11px] text-slate-700">{rule.detail}</p>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="rounded-xl border border-slate-200 p-4">
                    <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                      Structured Feature Deficit Contributions
                    </h4>
                    <div className="mt-2.5 space-y-3">
                      {detail.xai.feature_contributions.map((fc) => (
                        <div key={fc.feature} className="text-xs">
                          <div className="flex items-center justify-between font-semibold text-slate-800">
                            <span>{fc.feature}</span>
                            <span className="tabular-nums">
                              {fc.total_points.toFixed(1)} pts ({fc.share_percentage.toFixed(1)}%)
                            </span>
                          </div>
                          <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                            <div
                              className={`h-full rounded-full ${
                                fc.violated ? 'bg-amber-500' : 'bg-emerald-400'
                              }`}
                              style={{ width: `${fc.share_percentage}%` }}
                            />
                          </div>
                          <p className="mt-1 text-[11px] text-slate-500">{fc.description}</p>
                        </div>
                      ))}
                      <p className="rounded-lg bg-slate-50 p-2 text-[11px] text-slate-500">
                        <strong>Formula:</strong> {detail.xai.formula_description}
                      </p>
                    </div>
                  </div>
                </div>

                {/* Human Reasons & Suggested Interventions */}
                <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-4">
                    <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                      Human-Readable Explanation
                    </h4>
                    <ul className="mt-2 space-y-1.5 text-xs text-slate-700">
                      {detail.xai.human_reasons.map((r, idx) => (
                        <li key={idx} className="flex items-start gap-2">
                          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-indigo-500" />
                          <span>{r}</span>
                        </li>
                      ))}
                    </ul>
                    {detail.xai.proximity_note && (
                      <p className="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] font-medium text-amber-800">
                        {detail.xai.proximity_note}
                      </p>
                    )}
                  </div>

                  <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-4">
                    <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                      Suggested Supportive Interventions ({detail.xai.urgency_level})
                    </h4>
                    <ul className="mt-2 space-y-1.5 text-xs text-slate-700">
                      {detail.xai.suggested_interventions.map((act, idx) => (
                        <li key={idx} className="flex items-start gap-2">
                          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                          <span>{act}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>

              {/* Generative AI Multi-Stakeholder Communications */}
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <Mail className="h-4 w-4 text-indigo-600" />
                      <h3 className="text-sm font-bold text-slate-900">
                        Generative AI Stakeholder Communications (Fact-Grounded)
                      </h3>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      Three independently tailored drafts (Instructor, HOD, Parent/Guardian). Review,
                      edit, approve, and dispatch.
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleGenerateAll(false)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      Generate All 3 Drafts
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleGenerateAll(true)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                      Regenerate
                    </button>
                  </div>
                </div>

                {/* Stakeholder Tabs */}
                <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-3">
                  {STAKEHOLDER_TABS.map((tab) => {
                    const rep = latestReportForTab(tab.key);
                    const isActive = activeTab === tab.key;
                    return (
                      <button
                        key={tab.key}
                        type="button"
                        onClick={() => {
                          setActiveTab(tab.key);
                          setEditingId(null);
                        }}
                        className={`flex flex-col rounded-xl border p-3 text-left transition ${
                          isActive
                            ? 'border-indigo-600 bg-indigo-50/70 ring-1 ring-indigo-600'
                            : 'border-slate-200 bg-white hover:bg-slate-50'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-slate-900">{tab.label}</span>
                          {rep ? (
                            <StatusBadge status={rep.status} />
                          ) : (
                            <span className="text-[10px] font-medium text-slate-400">No draft</span>
                          )}
                        </div>
                        <span className="mt-1 text-[11px] text-slate-500">{tab.desc}</span>
                      </button>
                    );
                  })}
                </div>

                {/* Active Report View */}
                <div className="mt-4">
                  {!currentReport ? (
                    <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-8 text-center">
                      <p className="text-xs text-slate-600">
                        No communication draft generated yet for{' '}
                        <strong>
                          {STAKEHOLDER_TABS.find((t) => t.key === activeTab)?.label}
                        </strong>
                        .
                      </p>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleGenerateAll(false)}
                        className="mt-3 inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                        Generate Stakeholder Reports Now
                      </button>
                    </div>
                  ) : (
                    <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 text-xs">
                        <div>
                          <span className="font-semibold text-slate-700">To:</span>{' '}
                          {currentReport.recipient_name} &lt;{currentReport.recipient_email}&gt;
                          <div className="mt-0.5 text-[11px] text-slate-500">
                            Generator: <code>{currentReport.provider_used}</code> (
                            <code>{currentReport.model_used}</code>)
                            {currentReport.approved_by && (
                              <> · Approved by {currentReport.approved_by}</>
                            )}
                          </div>
                        </div>
                        <StatusBadge status={currentReport.status} />
                      </div>

                      {currentReport.error_message && (
                        <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] text-amber-800">
                          {currentReport.error_message}
                        </div>
                      )}

                      {editingId === currentReport.id ? (
                        <div className="mt-3 space-y-3">
                          <div>
                            <label className="block text-[11px] font-semibold text-slate-600">
                              Email Subject
                            </label>
                            <input
                              type="text"
                              value={editSubject}
                              onChange={(e) => setEditSubject(e.target.value)}
                              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-indigo-500 focus:outline-none"
                            />
                          </div>
                          <div>
                            <label className="block text-[11px] font-semibold text-slate-600">
                              Email Body
                            </label>
                            <textarea
                              rows={12}
                              value={editBody}
                              onChange={(e) => setEditBody(e.target.value)}
                              className="mt-1 w-full rounded-lg border border-slate-300 bg-white p-3 font-sans text-xs leading-relaxed focus:border-indigo-500 focus:outline-none"
                            />
                          </div>
                          <div className="flex justify-end gap-2">
                            <button
                              type="button"
                              onClick={() => setEditingId(null)}
                              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700"
                            >
                              Cancel
                            </button>
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => handleSaveEdit(currentReport.id)}
                              className="rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                            >
                              Save Changes
                            </button>
                          </div>
                        </div>
                      ) : (
                        <div className="mt-3 space-y-2.5">
                          <div className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs">
                            <span className="font-semibold text-slate-500">Subject: </span>
                            <span className="font-semibold text-slate-900">
                              {currentReport.subject}
                            </span>
                          </div>
                          <pre className="whitespace-pre-wrap rounded-lg border border-slate-200 bg-white p-4 font-sans text-xs leading-relaxed text-slate-800">
                            {currentReport.body}
                          </pre>

                          {/* Action Buttons */}
                          <div className="flex flex-wrap items-center justify-end gap-2 pt-2">
                            {currentReport.status !== 'SENT' && (
                              <button
                                type="button"
                                disabled={busy}
                                onClick={() => {
                                  setEditingId(currentReport.id);
                                  setEditSubject(currentReport.subject);
                                  setEditBody(currentReport.body);
                                }}
                                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                              >
                                <Edit3 className="h-3.5 w-3.5" />
                                Edit Draft
                              </button>
                            )}
                            {currentReport.status === 'DRAFT' && (
                              <button
                                type="button"
                                disabled={busy}
                                onClick={() => handleApprove(currentReport.id)}
                                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                              >
                                <ShieldCheck className="h-3.5 w-3.5" />
                                Approve
                              </button>
                            )}
                            {currentReport.status !== 'SENT' &&
                              currentReport.status !== 'REJECTED' && (
                                <button
                                  type="button"
                                  disabled={busy}
                                  onClick={() => handleReject(currentReport.id)}
                                  className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                                >
                                  <XCircle className="h-3.5 w-3.5" />
                                  Reject
                                </button>
                              )}
                            {currentReport.status !== 'SENT' &&
                              currentReport.status !== 'REJECTED' && (
                                <button
                                  type="button"
                                  disabled={busy}
                                  onClick={() => handleSend(currentReport)}
                                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-emerald-700"
                                >
                                  <Send className="h-3.5 w-3.5" />
                                  {currentReport.status === 'DRAFT'
                                    ? 'Approve & Send Email'
                                    : 'Send Email'}
                                </button>
                              )}
                            {currentReport.status === 'SENT' && (
                              <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                                <Check className="h-4 w-4" />
                                Sent{' '}
                                {currentReport.sent_at
                                  ? new Date(currentReport.sent_at).toLocaleString()
                                  : ''}
                              </span>
                            )}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
