import { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { api } from '../api';
import type { Student } from '../types';
import { RiskBadge } from './RiskBadge';

interface StudentFormModalProps {
  open: boolean;
  initialStudent: Student | null;
  onClose: () => void;
  onSaved: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

const emptyForm = {
  student_id: '',
  full_name: '',
  student_email: '',
  parent_name: '',
  parent_email: '',
  phone_number: '',
  department: 'Computer Science',
  program_class: 'BSCS-A',
  semester: 'Semester 3',
  course: 'CS-301 Data Structures & Algorithms',
  instructor_name: 'Dr. Sanaullah Malik',
  instructor_email: 's.malik@academy-demo.edu',
  hod_name: 'Prof. Farhan Qureshi',
  hod_email: 'hod.cs@academy-demo.edu',
  total_classes_held: 40,
  classes_attended: 32,
  total_marks: 100,
  obtained_marks: 65,
  last_assessment_date: new Date().toISOString().slice(0, 10),
};

export function StudentFormModal({
  open,
  initialStudent,
  onClose,
  onSaved,
  onNotify,
}: StudentFormModalProps) {
  const [form, setForm] = useState(emptyForm);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (initialStudent) {
      setForm({
        student_id: initialStudent.student_id,
        full_name: initialStudent.full_name,
        student_email: initialStudent.student_email,
        parent_name: initialStudent.parent_name,
        parent_email: initialStudent.parent_email,
        phone_number: initialStudent.phone_number ?? '',
        department: initialStudent.department,
        program_class: initialStudent.program_class,
        semester: initialStudent.semester,
        course: initialStudent.course,
        instructor_name: initialStudent.instructor_name,
        instructor_email: initialStudent.instructor_email,
        hod_name: initialStudent.hod_name,
        hod_email: initialStudent.hod_email,
        total_classes_held: initialStudent.total_classes_held,
        classes_attended: initialStudent.classes_attended,
        total_marks: initialStudent.total_marks,
        obtained_marks: initialStudent.obtained_marks,
        last_assessment_date: initialStudent.last_assessment_date,
      });
    } else {
      setForm(emptyForm);
    }
  }, [initialStudent, open]);

  if (!open) return null;

  const attPct =
    form.total_classes_held > 0
      ? Math.round((form.classes_attended / form.total_classes_held) * 1000) / 10
      : 0;
  const marksPct =
    form.total_marks > 0 ? Math.round((form.obtained_marks / form.total_marks) * 1000) / 10 : 0;

  const previewRisk =
    attPct < 75 && marksPct < 50
      ? 'Critical Risk'
      : attPct < 75 || marksPct < 50
        ? 'High Risk'
        : 'Low Risk';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload = {
        ...form,
        phone_number: form.phone_number.trim() || null,
        total_classes_held: Number(form.total_classes_held),
        classes_attended: Number(form.classes_attended),
        total_marks: Number(form.total_marks),
        obtained_marks: Number(form.obtained_marks),
      };
      if (initialStudent) {
        await api.updateStudent(initialStudent.id, payload);
        onNotify(`Updated ${form.full_name} and recalculated risk.`);
      } else {
        await api.createStudent(payload);
        onNotify(`Added ${form.full_name} (${previewRisk}).`);
      }
      onSaved();
      onClose();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to save student', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const inputCls =
    'mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs focus:border-indigo-500 focus:outline-none';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
      <div className="flex max-h-[92vh] w-full max-w-3xl flex-col rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <h2 className="text-base font-bold text-slate-900">
              {initialStudent ? `Edit Student: ${initialStudent.full_name}` : 'Add Student Record'}
            </h2>
            <p className="text-xs text-slate-500">
              Attendance & marks percentages are auto-computed from raw counts.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex-1 overflow-y-auto p-6">
          {/* Live Deterministic Calculation Preview */}
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-indigo-200 bg-indigo-50/70 px-4 py-3 text-xs">
            <div>
              <span className="font-semibold text-slate-700">Auto-Calculated Preview: </span>
              <span className="tabular-nums">
                Attendance <strong>{attPct.toFixed(1)}%</strong> · Marks{' '}
                <strong>{marksPct.toFixed(1)}%</strong>
              </span>
            </div>
            <RiskBadge category={previewRisk} />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="text-xs font-semibold text-slate-700">Student ID *</label>
              <input
                required
                disabled={!!initialStudent}
                value={form.student_id}
                onChange={(e) => setForm({ ...form, student_id: e.target.value })}
                placeholder="STU-2026-037"
                className={`${inputCls} disabled:bg-slate-100`}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Full Name *</label>
              <input
                required
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                className={inputCls}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Student Email *</label>
              <input
                required
                type="email"
                value={form.student_email}
                onChange={(e) => setForm({ ...form, student_email: e.target.value })}
                className={inputCls}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Phone Number (optional)</label>
              <input
                value={form.phone_number}
                onChange={(e) => setForm({ ...form, phone_number: e.target.value })}
                className={inputCls}
              />
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-700">
                Father / Parent / Guardian Name *
              </label>
              <input
                required
                value={form.parent_name}
                onChange={(e) => setForm({ ...form, parent_name: e.target.value })}
                className={inputCls}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">
                Parent / Guardian Email *
              </label>
              <input
                required
                type="email"
                value={form.parent_email}
                onChange={(e) => setForm({ ...form, parent_email: e.target.value })}
                className={inputCls}
              />
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-700">Department *</label>
              <input
                required
                value={form.department}
                onChange={(e) => setForm({ ...form, department: e.target.value })}
                className={inputCls}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Program / Class *</label>
              <input
                required
                value={form.program_class}
                onChange={(e) => setForm({ ...form, program_class: e.target.value })}
                className={inputCls}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Semester *</label>
              <input
                required
                value={form.semester}
                onChange={(e) => setForm({ ...form, semester: e.target.value })}
                className={inputCls}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Course *</label>
              <input
                required
                value={form.course}
                onChange={(e) => setForm({ ...form, course: e.target.value })}
                className={inputCls}
              />
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-700">Instructor Name *</label>
              <input
                required
                value={form.instructor_name}
                onChange={(e) => setForm({ ...form, instructor_name: e.target.value })}
                className={inputCls}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Instructor Email *</label>
              <input
                required
                type="email"
                value={form.instructor_email}
                onChange={(e) => setForm({ ...form, instructor_email: e.target.value })}
                className={inputCls}
              />
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-700">HOD Name *</label>
              <input
                required
                value={form.hod_name}
                onChange={(e) => setForm({ ...form, hod_name: e.target.value })}
                className={inputCls}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">HOD Email *</label>
              <input
                required
                type="email"
                value={form.hod_email}
                onChange={(e) => setForm({ ...form, hod_email: e.target.value })}
                className={inputCls}
              />
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-700">Total Classes Held *</label>
              <input
                required
                type="number"
                min={1}
                value={form.total_classes_held}
                onChange={(e) => setForm({ ...form, total_classes_held: Number(e.target.value) })}
                className={inputCls}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Classes Attended *</label>
              <input
                required
                type="number"
                min={0}
                max={form.total_classes_held}
                value={form.classes_attended}
                onChange={(e) => setForm({ ...form, classes_attended: Number(e.target.value) })}
                className={inputCls}
              />
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-700">Total Marks *</label>
              <input
                required
                type="number"
                min={1}
                step="0.5"
                value={form.total_marks}
                onChange={(e) => setForm({ ...form, total_marks: Number(e.target.value) })}
                className={inputCls}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Obtained Marks *</label>
              <input
                required
                type="number"
                min={0}
                max={form.total_marks}
                step="0.5"
                value={form.obtained_marks}
                onChange={(e) => setForm({ ...form, obtained_marks: Number(e.target.value) })}
                className={inputCls}
              />
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-700">
                Date of Last Assessment *
              </label>
              <input
                required
                type="date"
                value={form.last_assessment_date}
                onChange={(e) => setForm({ ...form, last_assessment_date: e.target.value })}
                className={inputCls}
              />
            </div>
          </div>

          <div className="mt-6 flex justify-end gap-2.5 border-t border-slate-200 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
            >
              {submitting ? 'Saving...' : initialStudent ? 'Update Student' : 'Create Student'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
