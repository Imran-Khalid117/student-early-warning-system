import { FormEvent, useCallback, useEffect, useState } from 'react';
import { KeyRound, RefreshCw, ShieldCheck, XCircle } from 'lucide-react';
import { api, type AdminSession, type PaginatedAuditLogs } from '../api';

interface Props {
  onNotify: (message: string, type?: 'success' | 'error') => void;
}

export function AdminSecurityView({ onNotify }: Props) {
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [sessions, setSessions] = useState<AdminSession[]>([]);
  const [audit, setAudit] = useState<PaginatedAuditLogs | null>(null);
  const [auditPage, setAuditPage] = useState(1);
  const [auditSearch, setAuditSearch] = useState('');
  const [auditSuccess, setAuditSuccess] = useState('');
  const [busy, setBusy] = useState(false);

  const refreshSessions = useCallback(async () => {
    setSessions(await api.listSessions());
  }, []);

  const refreshAudit = useCallback(async () => {
    setAudit(await api.listAuditLogs({ page: auditPage, search: auditSearch, success: auditSuccess }));
  }, [auditPage, auditSearch, auditSuccess]);

  useEffect(() => { refreshSessions().catch((err) => onNotify(String(err), 'error')); }, [refreshSessions, onNotify]);
  useEffect(() => { refreshAudit().catch((err) => onNotify(String(err), 'error')); }, [refreshAudit, onNotify]);

  const submitPassword = async (event: FormEvent) => {
    event.preventDefault();
    if (newPassword !== confirmPassword) {
      onNotify('New password and confirmation do not match.', 'error');
      return;
    }
    setBusy(true);
    try {
      const result = await api.changePassword(currentPassword, newPassword, confirmPassword);
      setCurrentPassword(''); setNewPassword(''); setConfirmPassword('');
      onNotify(`${result.message}; ${result.revoked_sessions} other session(s) revoked.`);
      await Promise.all([refreshSessions(), refreshAudit()]);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Password change failed', 'error');
    } finally { setBusy(false); }
  };

  const revoke = async (id: number) => {
    setBusy(true);
    try { await api.revokeSession(id); await refreshSessions(); await refreshAudit(); onNotify('Session revoked.'); }
    catch (err) { onNotify(err instanceof Error ? err.message : 'Session revocation failed', 'error'); }
    finally { setBusy(false); }
  };

  const revokeOthers = async () => {
    setBusy(true);
    try {
      const result = await api.revokeOtherSessions();
      await refreshSessions(); await refreshAudit();
      onNotify(`Revoked ${result.revoked_count} other session(s).`);
    } catch (err) { onNotify(err instanceof Error ? err.message : 'Session revocation failed', 'error'); }
    finally { setBusy(false); }
  };

  const input = 'w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100';
  return (
    <div className="space-y-6">
      <div>
        <h2 className="flex items-center gap-2 text-lg font-bold"><ShieldCheck className="h-5 w-5 text-indigo-600" />Administrator Security</h2>
        <p className="mt-1 text-xs text-slate-500">Manage your password, active browser sessions, and administrative audit trail.</p>
      </div>
      <div className="grid gap-6 xl:grid-cols-2">
        <form onSubmit={submitPassword} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="flex items-center gap-2 text-sm font-bold"><KeyRound className="h-4 w-4" />Change Password</h3>
          <div className="mt-4 space-y-3">
            <input className={input} type="password" autoComplete="current-password" placeholder="Current password" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} required />
            <input className={input} type="password" autoComplete="new-password" minLength={12} placeholder="New password (12+ characters)" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required />
            <input className={input} type="password" autoComplete="new-password" minLength={12} placeholder="Confirm new password" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} required />
          </div>
          <button disabled={busy} className="mt-4 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50">Change Password</button>
        </form>
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold">Active Sessions</h3>
            <button disabled={busy} onClick={revokeOthers} className="rounded-lg border px-3 py-1.5 text-xs font-semibold">Revoke all others</button>
          </div>
          <div className="mt-4 space-y-2">
            {sessions.map((session) => (
              <div key={session.id} className="flex items-center justify-between rounded-xl border border-slate-200 p-3 text-xs">
                <div><div className="font-semibold">Session #{session.id} {session.current && <span className="text-emerald-600">· Current</span>}</div><div className="mt-1 text-slate-500">Created {new Date(session.created_at).toLocaleString()} · Last active {new Date(session.last_seen_at).toLocaleString()} · Expires {new Date(session.expires_at).toLocaleString()}</div></div>
                {!session.current && <button disabled={busy} onClick={() => revoke(session.id)} className="ml-3 text-rose-600"><XCircle className="h-4 w-4" /></button>}
              </div>
            ))}
          </div>
        </section>
      </div>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-sm font-bold">Administrative Audit Log</h3>
          <div className="flex gap-2">
            <input className="rounded-lg border px-3 py-1.5 text-xs" placeholder="Search action or target" value={auditSearch} onChange={(e) => { setAuditSearch(e.target.value); setAuditPage(1); }} />
            <select className="rounded-lg border px-2 py-1.5 text-xs" value={auditSuccess} onChange={(e) => { setAuditSuccess(e.target.value); setAuditPage(1); }}><option value="">All results</option><option value="true">Successful</option><option value="false">Failed</option></select>
            <button onClick={refreshAudit} className="rounded-lg border p-2"><RefreshCw className="h-3.5 w-3.5" /></button>
          </div>
        </div>
        <div className="mt-4 overflow-x-auto"><table className="w-full text-left text-xs"><thead className="border-b text-slate-500"><tr><th className="p-2">Time</th><th className="p-2">Actor</th><th className="p-2">Action</th><th className="p-2">Target</th><th className="p-2">Result</th></tr></thead><tbody>{audit?.items.map((event) => <tr key={event.id} className="border-b border-slate-100"><td className="p-2 whitespace-nowrap">{new Date(event.timestamp).toLocaleString()}</td><td className="p-2">{event.actor_username ?? 'Anonymous/local'}</td><td className="p-2 font-medium">{event.action}</td><td className="p-2">{event.target_type ?? '—'} {event.target_id ?? ''}</td><td className={`p-2 font-semibold ${event.success ? 'text-emerald-600' : 'text-rose-600'}`}>{event.success ? 'Success' : 'Failed'}</td></tr>)}</tbody></table></div>
        {audit && <div className="mt-3 flex items-center justify-between text-xs text-slate-500"><span>{audit.total} events</span><div className="flex gap-2"><button disabled={audit.page <= 1} onClick={() => setAuditPage((p) => p - 1)} className="rounded border px-2 py-1 disabled:opacity-40">Previous</button><span>Page {audit.page} / {audit.total_pages}</span><button disabled={audit.page >= audit.total_pages} onClick={() => setAuditPage((p) => p + 1)} className="rounded border px-2 py-1 disabled:opacity-40">Next</button></div></div>}
      </section>
    </div>
  );
}
