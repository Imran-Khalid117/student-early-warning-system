import {
  ArrowDownUp,
  ChevronLeft,
  ChevronRight,
  Download,
  Eye,
  FileSpreadsheet,
  Pencil,
  Plus,
  Search,
  Trash2,
} from 'lucide-react';
import { api } from '../api';
import type { PaginatedStudents, Student, StudentFilters } from '../types';
import { RiskBadge } from './RiskBadge';

interface StudentsTableViewProps {
  data: PaginatedStudents | null;
  classes: string[];
  filters: StudentFilters;
  loading: boolean;
  onFiltersChange: (next: Partial<StudentFilters>) => void;
  onOpenStudent: (id: number) => void;
  onEditStudent: (student: Student) => void;
  onDeleteStudent: (student: Student) => void;
  onAddStudent: () => void;
}

export function StudentsTableView({
  data,
  classes,
  filters,
  loading,
  onFiltersChange,
  onOpenStudent,
  onEditStudent,
  onDeleteStudent,
  onAddStudent,
}: StudentsTableViewProps) {
  const toggleSort = (col: string) => {
    if (filters.sort_by === col) {
      onFiltersChange({ sort_dir: filters.sort_dir === 'asc' ? 'desc' : 'asc', page: 1 });
    } else {
      onFiltersChange({ sort_by: col, sort_dir: 'desc', page: 1 });
    }
  };

  const SortHeader = ({ label, col }: { label: string; col: string }) => (
    <button
      type="button"
      onClick={() => toggleSort(col)}
      className="inline-flex items-center gap-1 font-semibold text-slate-600 hover:text-slate-900"
    >
      {label}
      <ArrowDownUp
        className={`h-3.5 w-3.5 ${
          filters.sort_by === col ? 'text-indigo-600' : 'text-slate-400'
        }`}
      />
    </button>
  );

  return (
    <div className="space-y-4">
      {/* Filter & Export Toolbar */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="relative min-w-[240px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={filters.search}
              onChange={(e) => onFiltersChange({ search: e.target.value, page: 1 })}
              placeholder="Search student ID, name, course, or instructor..."
              className="w-full rounded-xl border border-slate-300 bg-slate-50 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:bg-white focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <a
              href={api.exportFilteredUrl('csv', filters)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </a>
            <a
              href={api.exportFilteredUrl('xlsx', filters)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-600" />
              Export Excel
            </a>
            <button
              type="button"
              onClick={onAddStudent}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Student
            </button>
          </div>
        </div>

        {/* Filter Dropdowns */}
        <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          <select
            value={filters.program_class}
            onChange={(e) => onFiltersChange({ program_class: e.target.value, page: 1 })}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
          >
            <option value="ALL">All Classes / Programs</option>
            {classes.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>

          <select
            value={filters.risk_category}
            onChange={(e) => onFiltersChange({ risk_category: e.target.value, page: 1 })}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
          >
            <option value="ALL">All Risk Levels</option>
            <option value="Critical Risk">Critical Risk</option>
            <option value="High Risk">High Risk</option>
            <option value="Low Risk">Low Risk</option>
          </select>

          <select
            value={filters.attendance_filter}
            onChange={(e) => onFiltersChange({ attendance_filter: e.target.value, page: 1 })}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
          >
            <option value="all">Attendance: All</option>
            <option value="below_75">Attendance &lt; 75% (Violated)</option>
            <option value="ge_75">Attendance &ge; 75% (Satisfactory)</option>
          </select>

          <select
            value={filters.marks_filter}
            onChange={(e) => onFiltersChange({ marks_filter: e.target.value, page: 1 })}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
          >
            <option value="all">Academic Marks: All</option>
            <option value="below_50">Marks &lt; 50% (Violated)</option>
            <option value="ge_50">Marks &ge; 50% (Satisfactory)</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50">
              <tr>
                <th className="px-4 py-3">
                  <SortHeader label="Student ID" col="student_id" />
                </th>
                <th className="px-4 py-3">
                  <SortHeader label="Student Name" col="full_name" />
                </th>
                <th className="px-4 py-3">
                  <SortHeader label="Class / Program" col="program_class" />
                </th>
                <th className="px-4 py-3">
                  <SortHeader label="Attendance %" col="attendance_percentage" />
                </th>
                <th className="px-4 py-3">
                  <SortHeader label="Marks %" col="marks_percentage" />
                </th>
                <th className="px-4 py-3">
                  <SortHeader label="Risk Status" col="risk_category" />
                </th>
                <th className="px-4 py-3 font-semibold text-slate-600">Risk Reasons</th>
                <th className="px-4 py-3">
                  <SortHeader label="Assessment Date" col="last_assessment_date" />
                </th>
                <th className="px-4 py-3 text-right font-semibold text-slate-600">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {loading && !data ? (
                <tr>
                  <td colSpan={9} className="px-4 py-12 text-center text-slate-500">
                    Loading students...
                  </td>
                </tr>
              ) : !data || data.items.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-12 text-center text-slate-500">
                    No students match the current filters.
                  </td>
                </tr>
              ) : (
                data.items.map((student) => (
                  <tr
                    key={student.id}
                    onClick={() => onOpenStudent(student.id)}
                    className="cursor-pointer transition hover:bg-indigo-50/40"
                  >
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px] font-semibold text-slate-700">
                      {student.student_id}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{student.full_name}</div>
                      <div className="text-[11px] text-slate-500">{student.course}</div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-700">
                      <div className="font-medium">{student.program_class}</div>
                      <div className="text-[11px] text-slate-400">{student.semester}</div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 tabular-nums">
                      <span
                        className={`font-semibold ${
                          student.attendance_percentage < 75 ? 'text-red-600' : 'text-emerald-700'
                        }`}
                      >
                        {student.attendance_percentage.toFixed(1)}%
                      </span>
                      <div className="text-[10px] text-slate-400">
                        {student.classes_attended}/{student.total_classes_held}
                      </div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 tabular-nums">
                      <span
                        className={`font-semibold ${
                          student.marks_percentage < 50 ? 'text-red-600' : 'text-emerald-700'
                        }`}
                      >
                        {student.marks_percentage.toFixed(1)}%
                      </span>
                      <div className="text-[10px] text-slate-400">
                        {student.obtained_marks}/{student.total_marks}
                      </div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <RiskBadge category={student.risk_category} />
                      <div className="mt-1 text-[10px] text-slate-400">
                        Score: {student.risk_score}/100
                      </div>
                    </td>
                    <td className="max-w-xs px-4 py-3 text-slate-600">
                      <p className="line-clamp-2">{student.risk_explanation}</p>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-600 tabular-nums">
                      {student.last_assessment_date}
                    </td>
                    <td
                      className="whitespace-nowrap px-4 py-3 text-right"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          title="Inspect XAI & Reports"
                          onClick={() => onOpenStudent(student.id)}
                          className="rounded-lg p-1.5 text-indigo-600 hover:bg-indigo-50"
                        >
                          <Eye className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          title="Edit Student"
                          onClick={() => onEditStudent(student)}
                          className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100"
                        >
                          <Pencil className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          title="Delete Student"
                          onClick={() => onDeleteStudent(student)}
                          className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {data && data.total > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600">
            <div>
              Showing <span className="font-semibold">{(data.page - 1) * data.page_size + 1}</span>{' '}
              to{' '}
              <span className="font-semibold">
                {Math.min(data.page * data.page_size, data.total)}
              </span>{' '}
              of <span className="font-semibold">{data.total}</span> students
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={data.page <= 1}
                onClick={() => onFiltersChange({ page: data.page - 1 })}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-medium disabled:opacity-40"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Prev
              </button>
              <span className="px-2 font-medium">
                Page {data.page} / {data.total_pages}
              </span>
              <button
                type="button"
                disabled={data.page >= data.total_pages}
                onClick={() => onFiltersChange({ page: data.page + 1 })}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-medium disabled:opacity-40"
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
