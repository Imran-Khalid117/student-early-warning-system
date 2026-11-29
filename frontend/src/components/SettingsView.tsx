import { useEffect, useState } from 'react';
import { CheckCircle2, Cpu, Mail, Save, TestTube2 } from 'lucide-react';
import { api } from '../api';
import type { SystemSettings } from '../types';

interface SettingsViewProps {
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

export function SettingsView({ onNotify }: SettingsViewProps) {
  const [settings, setSettings] = useState<SystemSettings | null>(null);
  const [geminiKey, setGeminiKey] = useState('');
  const [openaiKey, setOpenaiKey] = useState('');
  const [smtpPassword, setSmtpPassword] = useState('');
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<string | null>(null);

  const load = async () => {
    try {
      const data = await api.getSettings();
      setSettings(data);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load settings', 'error');
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (!settings) {
    return <div className="p-8 text-sm text-slate-500">Loading system settings...</div>;
  }

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload: Record<string, unknown> = {
        llm_provider: settings.llm_provider,
        gemini_model: settings.gemini_model,
        openai_base_url: settings.openai_base_url,
        openai_model: settings.openai_model,
        ollama_base_url: settings.ollama_base_url,
        ollama_model: settings.ollama_model,
        smtp_enabled: settings.smtp_enabled,
        smtp_host: settings.smtp_host,
        smtp_port: Number(settings.smtp_port),
        smtp_username: settings.smtp_username,
        smtp_use_tls: settings.smtp_use_tls,
        smtp_from_email: settings.smtp_from_email,
        smtp_from_name: settings.smtp_from_name,
      };
      if (geminiKey.trim()) payload.gemini_api_key = geminiKey.trim();
      if (openaiKey.trim()) payload.openai_api_key = openaiKey.trim();
      if (smtpPassword.trim()) payload.smtp_password = smtpPassword.trim();

      const updated = await api.updateSettings(payload);
      setSettings(updated);
      setGeminiKey('');
      setOpenaiKey('');
      setSmtpPassword('');
      onNotify('Configuration saved successfully.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to save settings', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleTestLlm = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const res = await api.testLlmConnection();
      setTestResult(
        `Configured: ${res.configured_provider} | Active: ${res.active_provider} (${res.model_used ?? ''})${
          res.fallback_reason ? ` — Note: ${res.fallback_reason}` : ''
        }`
      );
    } catch (err) {
      setTestResult(err instanceof Error ? err.message : 'Connection test failed');
    } finally {
      setTesting(false);
    }
  };

  const inputCls =
    'mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs focus:border-indigo-500 focus:outline-none';

  return (
    <form onSubmit={handleSave} className="mx-auto max-w-4xl space-y-6">
      {/* GenAI Provider Card */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
          <div className="flex items-center gap-2.5">
            <Cpu className="h-5 w-5 text-indigo-600" />
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Provider-Independent Generative AI Settings
              </h2>
              <p className="text-xs text-slate-500">
                Choose Gemini API, OpenAI-compatible API, local Ollama, or zero-key deterministic
                template fallback.
              </p>
            </div>
          </div>
          <button
            type="button"
            disabled={testing}
            onClick={handleTestLlm}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <TestTube2 className="h-3.5 w-3.5 text-indigo-600" />
            {testing ? 'Testing...' : 'Test LLM Provider'}
          </button>
        </div>

        {testResult && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs text-indigo-900">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-indigo-600" />
            <span>{testResult}</span>
          </div>
        )}

        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <label className="text-xs font-semibold text-slate-700">Active LLM Provider</label>
            <select
              value={settings.llm_provider}
              onChange={(e) =>
                setSettings({
                  ...settings,
                  llm_provider: e.target.value as SystemSettings['llm_provider'],
                })
              }
              className={inputCls}
            >
              <option value="template">Deterministic Template Fallback (Offline / No API Key)</option>
              <option value="gemini">Google Gemini API</option>
              <option value="openai">OpenAI / OpenAI-Compatible API</option>
              <option value="ollama">Local Ollama Server</option>
            </select>
          </div>

          {/* Gemini */}
          <div>
            <label className="text-xs font-semibold text-slate-700">
              Gemini API Key {settings.gemini_api_key_set && '(Configured ✓)'}
            </label>
            <input
              type="password"
              value={geminiKey}
              onChange={(e) => setGeminiKey(e.target.value)}
              placeholder={
                settings.gemini_api_key_set
                  ? 'Leave blank to keep existing key'
                  : 'Enter Google AI Studio key'
              }
              className={inputCls}
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Gemini Model</label>
            <input
              value={settings.gemini_model}
              onChange={(e) => setSettings({ ...settings, gemini_model: e.target.value })}
              className={inputCls}
            />
          </div>

          {/* OpenAI */}
          <div>
            <label className="text-xs font-semibold text-slate-700">
              OpenAI-Compatible API Key {settings.openai_api_key_set && '(Configured ✓)'}
            </label>
            <input
              type="password"
              value={openaiKey}
              onChange={(e) => setOpenaiKey(e.target.value)}
              placeholder={
                settings.openai_api_key_set ? 'Leave blank to keep existing key' : 'sk-...'
              }
              className={inputCls}
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">
              OpenAI Base URL & Model
            </label>
            <div className="mt-1 grid grid-cols-2 gap-2">
              <input
                value={settings.openai_base_url}
                onChange={(e) => setSettings({ ...settings, openai_base_url: e.target.value })}
                placeholder="https://api.openai.com/v1"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
              />
              <input
                value={settings.openai_model}
                onChange={(e) => setSettings({ ...settings, openai_model: e.target.value })}
                placeholder="gpt-4o-mini"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
              />
            </div>
          </div>

          {/* Ollama */}
          <div>
            <label className="text-xs font-semibold text-slate-700">Ollama Base URL</label>
            <input
              value={settings.ollama_base_url}
              onChange={(e) => setSettings({ ...settings, ollama_base_url: e.target.value })}
              className={inputCls}
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Ollama Model</label>
            <input
              value={settings.ollama_model}
              onChange={(e) => setSettings({ ...settings, ollama_model: e.target.value })}
              className={inputCls}
            />
          </div>
        </div>
      </div>

      {/* SMTP Email Settings */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2.5 border-b border-slate-100 pb-4">
          <Mail className="h-5 w-5 text-indigo-600" />
          <div>
            <h2 className="text-base font-bold text-slate-900">SMTP Email Delivery Workflow</h2>
            <p className="text-xs text-slate-500">
              When SMTP is disabled, approved emails dispatch cleanly to the Simulated Institutional
              Outbox Audit Log.
            </p>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="flex items-center gap-3 sm:col-span-2">
            <input
              id="smtp-enabled"
              type="checkbox"
              checked={settings.smtp_enabled}
              onChange={(e) => setSettings({ ...settings, smtp_enabled: e.target.checked })}
              className="h-4 w-4 rounded border-slate-300 text-indigo-600"
            />
            <label htmlFor="smtp-enabled" className="text-xs font-semibold text-slate-800">
              Enable Live SMTP Delivery (uncheck to use Simulated Outbox)
            </label>
          </div>

          <div>
            <label className="text-xs font-semibold text-slate-700">SMTP Host</label>
            <input
              value={settings.smtp_host}
              onChange={(e) => setSettings({ ...settings, smtp_host: e.target.value })}
              placeholder="smtp.gmail.com"
              className={inputCls}
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">SMTP Port</label>
            <input
              type="number"
              value={settings.smtp_port}
              onChange={(e) => setSettings({ ...settings, smtp_port: Number(e.target.value) })}
              className={inputCls}
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">SMTP Username</label>
            <input
              value={settings.smtp_username}
              onChange={(e) => setSettings({ ...settings, smtp_username: e.target.value })}
              className={inputCls}
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">
              SMTP Password {settings.smtp_password_set && '(Configured ✓)'}
            </label>
            <input
              type="password"
              value={smtpPassword}
              onChange={(e) => setSmtpPassword(e.target.value)}
              placeholder={
                settings.smtp_password_set ? 'Leave blank to keep existing password' : 'App password'
              }
              className={inputCls}
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Sender Name</label>
            <input
              value={settings.smtp_from_name}
              onChange={(e) => setSettings({ ...settings, smtp_from_name: e.target.value })}
              className={inputCls}
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Sender Email</label>
            <input
              value={settings.smtp_from_email}
              onChange={(e) => setSettings({ ...settings, smtp_from_email: e.target.value })}
              className={inputCls}
            />
          </div>
        </div>
      </div>

      <div className="flex justify-end">
        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
        >
          <Save className="h-4 w-4" />
          {saving ? 'Saving...' : 'Save System Configuration'}
        </button>
      </div>
    </form>
  );
}
