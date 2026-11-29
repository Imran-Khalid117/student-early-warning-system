import { useState } from 'react';
import { CheckCircle2, Download, FileSpreadsheet, Upload, X } from 'lucide-react';
import { api } from '../api';
import type { ImportResult } from '../types';

interface ImportModalProps {
  open: boolean;
  onClose: () => void;
  onImported: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

export function ImportModal({ open, onClose, onImported, onNotify }: ImportModalProps) {
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState<ImportResult | null>(null);

  if (!open) return null;

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setResult(null);
    try {
      const res = await api.importStudents(file);
      setResult(res);
      onImported();
      onNotify(
        `Imported ${res.created_count} created, ${res.updated_count} updated (${res.failed_count} errors).`
      );
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Upload failed', 'error');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
      <div className="w-full max-w-xl rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <h2 className="text-base font-bold text-slate-900">Import Student Records</h2>
            <p className="text-xs text-slate-500">
              Supports CSV (.csv) and Excel (.xlsx). Percentages are always recalculated from raw
              counts.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-4 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
            <span className="font-medium text-slate-700">Need a template? Download sample roster:</span>
            <div className="flex items-center gap-2">
              <a
                href="/api/students/sample-csv"
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-semibold text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" />
                Sample CSV
              </a>
              <a
                href="/api/students/sample-xlsx"
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-semibold text-slate-700 hover:bg-slate-50"
              >
                <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-600" />
                Sample Excel
              </a>
            </div>
          </div>

          <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50/70 p-8 text-center transition hover:border-indigo-400 hover:bg-indigo-50/30">
            <Upload className="h-8 w-8 text-indigo-500" />
            <p className="mt-2 text-sm font-semibold text-slate-800">
              {file ? file.name : 'Click to choose a .csv or .xlsx file'}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Required raw fields: total_classes_held, classes_attended, total_marks, obtained_marks
            </p>
            <input
              type="file"
              accept=".csv,.xlsx,.xls"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null);
                setResult(null);
              }}
              className="hidden"
            />
          </label>

          {result && (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs">
              <div className="flex items-center gap-2 font-bold text-slate-900">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                Import Summary ({result.total_rows} rows processed)
              </div>
              <div className="mt-2 grid grid-cols-3 gap-2 text-center">
                <div className="rounded-lg bg-emerald-50 p-2 text-emerald-800">
                  <div className="text-lg font-bold">{result.created_count}</div>
                  <div>Created</div>
                </div>
                <div className="rounded-lg bg-indigo-50 p-2 text-indigo-800">
                  <div className="text-lg font-bold">{result.updated_count}</div>
                  <div>Updated</div>
                </div>
                <div className="rounded-lg bg-rose-50 p-2 text-rose-800">
                  <div className="text-lg font-bold">{result.failed_count}</div>
                  <div>Errors</div>
                </div>
              </div>
              {result.errors.length > 0 && (
                <div className="mt-3 max-h-36 overflow-y-auto rounded-lg border border-rose-200 bg-white p-2.5 text-[11px] text-rose-700">
                  {result.errors.map((err, i) => (
                    <div key={i} className="border-b border-rose-100 py-1 last:border-none">
                      Row {err.row_number} ({err.student_id ?? 'unknown'}): {err.error}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700"
            >
              Close
            </button>
            <button
              type="button"
              disabled={!file || uploading}
              onClick={handleUpload}
              className="rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
            >
              {uploading ? 'Importing...' : 'Upload & Process'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
