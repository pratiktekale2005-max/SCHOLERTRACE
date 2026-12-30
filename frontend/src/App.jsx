import React, { useCallback, useEffect, useState } from 'react';
import {
  checkHealth,
  extractApiError,
  fetchAudit,
  fetchCorrections,
  fetchDisputes,
  fetchScholarships,
  fetchTree,
  getExportUrl,
  importFiles,
  runAnalyze,
  submitOfficeUpdate,
} from './api.js';
import StatusBadge from './components/StatusBadge.jsx';
import TreeScreen from './components/TreeScreen.jsx';

const NAV = [
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'import', label: 'Data Import' },
  { id: 'tree', label: 'Forwarding Tree' },
  { id: 'disputes', label: 'Dispute Analysis' },
  { id: 'corrections', label: 'Correction Notes' },
  { id: 'audit', label: 'Office & Audit' },
];

function KpiCard({ label, value, tone = 'default' }) {
  const cls =
    tone === 'red'
      ? 'border-red-200 bg-red-50 text-red-900'
      : tone === 'amber'
      ? 'border-amber-200 bg-amber-50 text-amber-900'
      : tone === 'violet'
      ? 'border-violet-200 bg-violet-50 text-violet-900'
      : tone === 'blue'
      ? 'border-blue-200 bg-blue-50 text-blue-900'
      : 'border-slate-200 bg-slate-50 text-slate-900';
  return (
    <div className={`rounded-lg border p-4 ${cls}`}>
      <div className="text-xs font-medium uppercase tracking-wide opacity-80">{label}</div>
      <div className="mt-1 text-2xl font-bold">{value ?? 0}</div>
    </div>
  );
}

export default function App() {
  const [screen, setScreen] = useState('dashboard');
  const [healthOk, setHealthOk] = useState(null);
  const [summary, setSummary] = useState({ totals: {}, scholarships: [] });
  const [selectedSchId, setSelectedSchId] = useState('');
  const [globalError, setGlobalError] = useState('');
  const [busy, setBusy] = useState(false);

  // Import screen state
  const [datasetFile, setDatasetFile] = useState(null);
  const [officeFile, setOfficeFile] = useState(null);
  const [messagesFile, setMessagesFile] = useState(null);
  const [autoAnalyze, setAutoAnalyze] = useState(true);
  const [importResult, setImportResult] = useState(null);
  const [analyzeResult, setAnalyzeResult] = useState(null);

  // Per-scholarship screen data
  const [treeData, setTreeData] = useState(null);
  const [disputesData, setDisputesData] = useState(null);
  const [disputeTab, setDisputeTab] = useState('incorrect');
  const [correctionsData, setCorrectionsData] = useState(null);
  const [noteTab, setNoteTab] = useState('ACTIVE_INCORRECT');
  const [auditData, setAuditData] = useState(null);

  // Office update form state
  const [newFee, setNewFee] = useState('');
  const [newDeadline, setNewDeadline] = useState('');
  const [updateReason, setUpdateReason] = useState('');
  const [updateActor, setUpdateActor] = useState('Scholarship Officer');
  const [updateResult, setUpdateResult] = useState(null);

  const loadScholarships = useCallback(async () => {
    try {
      const data = await fetchScholarships();
      setSummary(data);
      if (data.scholarships?.length > 0) {
        setSelectedSchId((prev) =>
          prev && data.scholarships.some((s) => s.scholarship_id === prev) ? prev : data.scholarships[0].scholarship_id
        );
      } else {
        setSelectedSchId('');
      }
      setGlobalError('');
    } catch (err) {
      setGlobalError(extractApiError(err));
    }
  }, []);

  const loadScholarshipDetails = useCallback(async (schId, targetScreen) => {
    if (!schId) return;
    setBusy(true);
    setGlobalError('');
    try {
      if (targetScreen === 'tree') {
        setTreeData(await fetchTree(schId));
      } else if (targetScreen === 'disputes') {
        setDisputesData(await fetchDisputes(schId));
      } else if (targetScreen === 'corrections') {
        setCorrectionsData(await fetchCorrections(schId));
      } else if (targetScreen === 'audit') {
        const a = await fetchAudit(schId);
        setAuditData(a);
        const active = a.office_versions?.find((v) => v.is_active);
        if (active) {
          setNewFee(active.official_fee);
          setNewDeadline(active.official_deadline);
        }
      }
    } catch (err) {
      setGlobalError(extractApiError(err));
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    checkHealth()
      .then(() => setHealthOk(true))
      .catch(() => setHealthOk(false));
    loadScholarships();
  }, [loadScholarships]);

  useEffect(() => {
    if (selectedSchId && ['tree', 'disputes', 'corrections', 'audit'].includes(screen)) {
      loadScholarshipDetails(selectedSchId, screen);
    }
  }, [selectedSchId, screen, loadScholarshipDetails]);

  const handleImport = async (e) => {
    e.preventDefault();
    if (!datasetFile && !officeFile && !messagesFile) {
      setGlobalError('Select a local JSON/CSV file before importing.');
      return;
    }
    setBusy(true);
    setGlobalError('');
    try {
      const res = await importFiles({ datasetFile, officeFile, messagesFile, autoAnalyze });
      setImportResult(res);
      if (res.analysis) setAnalyzeResult(res.analysis);
      await loadScholarships();
    } catch (err) {
      setGlobalError(extractApiError(err));
    } finally {
      setBusy(false);
    }
  };

  const handleAnalyze = async () => {
    setBusy(true);
    setGlobalError('');
    try {
      const res = await runAnalyze(null);
      setAnalyzeResult(res);
      await loadScholarships();
      if (selectedSchId && ['tree', 'disputes', 'corrections', 'audit'].includes(screen)) {
        await loadScholarshipDetails(selectedSchId, screen);
      }
    } catch (err) {
      setGlobalError(extractApiError(err));
    } finally {
      setBusy(false);
    }
  };

  const handleOfficeUpdate = async (e) => {
    e.preventDefault();
    if (!selectedSchId) return;
    setBusy(true);
    setGlobalError('');
    try {
      const res = await submitOfficeUpdate({
        scholarship_id: selectedSchId,
        official_fee: newFee,
        official_deadline: newDeadline,
        reason: updateReason,
        actor: updateActor,
      });
      setUpdateResult(res);
      setUpdateReason('');
      await loadScholarships();
      await loadScholarshipDetails(selectedSchId, 'audit');
    } catch (err) {
      setGlobalError(extractApiError(err));
    } finally {
      setBusy(false);
    }
  };

  const activeSch = summary.scholarships.find((s) => s.scholarship_id === selectedSchId) || null;
  const totals = summary.totals || {};

  const filteredNotes = (correctionsData?.notes || []).filter((n) => {
    if (noteTab === 'ACTIVE_INCORRECT') return n.status === 'ACTIVE' && n.note_category === 'INCORRECT_CORRECTION';
    if (noteTab === 'ACTIVE_UNKNOWN') return n.status === 'ACTIVE' && n.note_category === 'UNKNOWN_CLARIFICATION';
    return n.status === 'WITHDRAWN';
  });

  return (
    <div className="min-h-screen flex bg-white text-slate-900">
      {/* Sidebar */}
      <aside className="w-60 shrink-0 border-r border-slate-200 bg-slate-50 flex flex-col">
        <div className="px-5 py-5 border-b border-slate-200">
          <div className="text-lg font-extrabold tracking-tight text-blue-700">SCHOLARTRACE</div>
          <p className="mt-1 text-[11px] leading-snug text-slate-600">
            Trace the Change. Verify the Truth. Correct Only What Matters.
          </p>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {NAV.map((item) => (
            <button
              key={item.id}
              onClick={() => setScreen(item.id)}
              className={`w-full text-left rounded-md px-3 py-2 text-sm font-medium transition ${
                screen === item.id
                  ? 'bg-blue-700 text-white shadow-sm'
                  : 'text-slate-700 hover:bg-slate-200/70'
              }`}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-200 text-xs space-y-1">
          <div className="flex items-center gap-2 font-medium text-slate-700">
            <span className={`inline-block h-2 w-2 rounded-full ${healthOk ? 'bg-green-600' : 'bg-red-500'}`} />
            {healthOk === null ? 'Checking local API...' : healthOk ? 'Offline Local DB Ready' : 'Local API Unreachable'}
          </div>
          <div className="text-[11px] text-slate-500">127.0.0.1 • SQLite Persistence</div>
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-6 py-4">
          <h1 className="text-lg font-bold text-slate-900">
            {NAV.find((n) => n.id === screen)?.label}
          </h1>
          <div className="flex items-center gap-3">
            {summary.scholarships.length > 0 && (
              <label className="flex items-center gap-2 text-xs font-medium text-slate-600">
                <span>Scholarship:</span>
                <select
                  value={selectedSchId}
                  onChange={(e) => setSelectedSchId(e.target.value)}
                  className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm font-medium text-slate-900"
                >
                  {summary.scholarships.map((s) => (
                    <option key={s.scholarship_id} value={s.scholarship_id}>
                      {s.scholarship_id} — {s.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <button
              onClick={handleAnalyze}
              disabled={busy || summary.scholarships.length === 0}
              className="rounded-md border border-blue-700 px-3 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-50 disabled:opacity-40"
            >
              Re-analyze All
            </button>
          </div>
        </header>

        <main className="flex-1 p-6 overflow-y-auto space-y-6">
          {globalError && (
            <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800 flex items-center justify-between">
              <span>{globalError}</span>
              <button onClick={() => setGlobalError('')} className="text-xs font-semibold underline ml-4">Dismiss</button>
            </div>
          )}

          {/* SCREEN 1 — DASHBOARD */}
          {screen === 'dashboard' && (
            <div className="space-y-6">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <KpiCard label="Scholarships Processed" value={totals.scholarships} />
                <KpiCard label="Messages Processed" value={totals.messages} />
                <KpiCard label="Incorrect Fields" value={totals.incorrect_fields} tone="red" />
                <KpiCard label="Unknown Fields (Separate)" value={totals.unknown_fields} tone="amber" />
                <KpiCard label="Invalid / Review Chains" value={totals.invalid_chains} tone="violet" />
                <KpiCard label="Active Correction Notes" value={totals.active_correction_notes} tone="blue" />
                <KpiCard label="Unknown Clarifications" value={totals.active_unknown_clarifications} tone="amber" />
                <KpiCard label="Withdrawn Notes" value={totals.withdrawn_notes} />
              </div>

              <div className="rounded-lg border border-slate-200 bg-white overflow-hidden">
                <div className="px-4 py-3 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
                  <h2 className="text-sm font-bold text-slate-900">Scholarship Overview</h2>
                  {summary.scholarships.length === 0 && (
                    <button onClick={() => setScreen('import')} className="text-xs font-semibold text-blue-700 hover:underline">
                      Import event dataset →
                    </button>
                  )}
                </div>
                {summary.scholarships.length === 0 ? (
                  <div className="p-8 text-center text-sm text-slate-500">
                    No dataset imported yet. Go to <strong>Data Import</strong> to upload official event JSON or CSV files.
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead className="bg-slate-50 text-xs uppercase text-slate-600 border-b border-slate-200">
                        <tr>
                          <th className="px-4 py-2.5 text-left">ID</th>
                          <th className="px-4 py-2.5 text-left">Office v#</th>
                          <th className="px-4 py-2.5 text-left">Fee</th>
                          <th className="px-4 py-2.5 text-left">Deadline</th>
                          <th className="px-4 py-2.5 text-right">Msgs</th>
                          <th className="px-4 py-2.5 text-right">Incorrect</th>
                          <th className="px-4 py-2.5 text-right">Unknown</th>
                          <th className="px-4 py-2.5 text-right">Review</th>
                          <th className="px-4 py-2.5 text-right">Active Notes</th>
                          <th className="px-4 py-2.5 text-right">Withdrawn</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {summary.scholarships.map((s) => (
                          <tr
                            key={s.scholarship_id}
                            onClick={() => {
                              setSelectedSchId(s.scholarship_id);
                              setScreen('tree');
                            }}
                            className="cursor-pointer hover:bg-blue-50/50"
                          >
                            <td className="px-4 py-2.5 font-semibold text-blue-700">{s.scholarship_id}</td>
                            <td className="px-4 py-2.5">v{s.active_office_version}</td>
                            <td className="px-4 py-2.5">{s.official_fee}</td>
                            <td className="px-4 py-2.5">{s.official_deadline}</td>
                            <td className="px-4 py-2.5 text-right">{s.message_count}</td>
                            <td className="px-4 py-2.5 text-right font-semibold text-red-700">{s.incorrect_fields}</td>
                            <td className="px-4 py-2.5 text-right font-semibold text-amber-700">{s.unknown_fields}</td>
                            <td className="px-4 py-2.5 text-right font-semibold text-violet-700">{s.review_count}</td>
                            <td className="px-4 py-2.5 text-right font-semibold text-blue-700">{s.active_correction_notes}</td>
                            <td className="px-4 py-2.5 text-right text-slate-600">{s.withdrawn_notes}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* SCREEN 2 — DATA IMPORT */}
          {screen === 'import' && (
            <div className="space-y-6 max-w-4xl">
              <form onSubmit={handleImport} className="rounded-lg border border-slate-200 bg-slate-50 p-5 space-y-4">
                <h2 className="text-sm font-bold text-slate-900">Upload Official Local Files (JSON or CSV)</h2>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                  <label className="rounded border border-dashed border-slate-300 bg-white p-3 space-y-1.5">
                    <span className="font-semibold text-slate-800 block">Combined Dataset (JSON)</span>
                    <input type="file" accept=".json" onChange={(e) => setDatasetFile(e.target.files?.[0] || null)} className="w-full" />
                  </label>
                  <label className="rounded border border-dashed border-slate-300 bg-white p-3 space-y-1.5">
                    <span className="font-semibold text-slate-800 block">Office Records (JSON / CSV)</span>
                    <input type="file" accept=".json,.csv" onChange={(e) => setOfficeFile(e.target.files?.[0] || null)} className="w-full" />
                  </label>
                  <label className="rounded border border-dashed border-slate-300 bg-white p-3 space-y-1.5">
                    <span className="font-semibold text-slate-800 block">Messages (JSON / CSV)</span>
                    <input type="file" accept=".json,.csv" onChange={(e) => setMessagesFile(e.target.files?.[0] || null)} className="w-full" />
                  </label>
                </div>
                <label className="flex items-center gap-2 text-sm text-slate-700">
                  <input type="checkbox" checked={autoAnalyze} onChange={(e) => setAutoAnalyze(e.target.checked)} />
                  <span>Automatically run analysis after import</span>
                </label>
                <div className="flex gap-3">
                  <button
                    type="submit"
                    disabled={busy}
                    className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-50"
                  >
                    {busy ? 'Processing...' : 'Import Dataset'}
                  </button>
                  <button
                    type="button"
                    onClick={handleAnalyze}
                    disabled={busy || summary.scholarships.length === 0}
                    className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-100 disabled:opacity-50"
                  >
                    Run Analysis
                  </button>
                </div>
              </form>

              {importResult && (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                    <KpiCard label="Accepted Messages" value={importResult.import_summary.messages_accepted} tone="blue" />
                    <KpiCard label="Rejected Messages" value={importResult.import_summary.messages_rejected} tone="red" />
                    <KpiCard label="Duplicate Warnings" value={importResult.import_summary.duplicate_identical_warnings} tone="amber" />
                    <KpiCard label="Quarantined Conflicts" value={importResult.import_summary.conflicting_duplicate_review_cases} tone="violet" />
                  </div>
                  {importResult.validation_errors?.length > 0 && (
                    <div className="rounded-lg border border-slate-200 overflow-hidden">
                      <div className="px-4 py-2 bg-slate-50 border-b border-slate-200 text-xs font-bold text-slate-700">
                        Validation Errors & Warnings ({importResult.validation_errors.length})
                      </div>
                      <table className="w-full text-xs">
                        <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
                          <tr>
                            <th className="px-3 py-2 text-left">Ref</th>
                            <th className="px-3 py-2 text-left">Severity</th>
                            <th className="px-3 py-2 text-left">Code</th>
                            <th className="px-3 py-2 text-left">Message</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {importResult.validation_errors.map((ve, i) => (
                            <tr key={i}>
                              <td className="px-3 py-2 font-mono">{ve.record_ref}</td>
                              <td className="px-3 py-2">{ve.severity || 'ERROR'}</td>
                              <td className="px-3 py-2 font-semibold">{ve.code}</td>
                              <td className="px-3 py-2 text-slate-700">{ve.message}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}

              {analyzeResult && (
                <div className="rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-900">
                  Analysis Run <strong>#{analyzeResult.run_id}</strong> completed: {analyzeResult.valid_messages} valid message(s),{' '}
                  {analyzeResult.invalid_chain_messages} isolated invalid chain message(s),{' '}
                  {analyzeResult.counts.active_correction_notes} active correction note(s),{' '}
                  {analyzeResult.counts.active_unknown_clarifications} unknown clarification note(s).
                </div>
              )}
            </div>
          )}

          {/* SCREEN 3 — FORWARDING TREE */}
          {screen === 'tree' && (
            <TreeScreen treeData={treeData} loading={busy && !treeData} error="" />
          )}

          {/* SCREEN 4 — DISPUTE ANALYSIS */}
          {screen === 'disputes' && (
            <div className="space-y-4">
              {!disputesData ? (
                <div className="text-sm text-slate-500">Import and analyze a scholarship first.</div>
              ) : (
                <>
                  <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
                    <button
                      onClick={() => setDisputeTab('incorrect')}
                      className={`rounded-md px-3 py-1.5 text-sm font-semibold ${disputeTab === 'incorrect' ? 'bg-red-700 text-white' : 'bg-slate-100 text-slate-700'}`}
                    >
                      Incorrect Disputes ({disputesData.incorrect_disputes.length})
                    </button>
                    <button
                      onClick={() => setDisputeTab('unknown')}
                      className={`rounded-md px-3 py-1.5 text-sm font-semibold ${disputeTab === 'unknown' ? 'bg-amber-600 text-white' : 'bg-slate-100 text-slate-700'}`}
                    >
                      Unknown / Missing ({disputesData.unknown_items.length})
                    </button>
                    <button
                      onClick={() => setDisputeTab('review')}
                      className={`rounded-md px-3 py-1.5 text-sm font-semibold ${disputeTab === 'review' ? 'bg-violet-700 text-white' : 'bg-slate-100 text-slate-700'}`}
                    >
                      Requires Review ({disputesData.requires_review.length})
                    </button>
                  </div>

                  {disputeTab === 'incorrect' && (
                    <DisputeTable rows={disputesData.incorrect_disputes} status="INCORRECT" />
                  )}
                  {disputeTab === 'unknown' && (
                    <DisputeTable rows={disputesData.unknown_items} status="UNKNOWN" />
                  )}
                  {disputeTab === 'review' && (
                    <div className="space-y-2">
                      {disputesData.requires_review.length === 0 ? (
                        <div className="rounded border border-slate-200 p-6 text-sm text-slate-500 text-center">No broken or circular chains.</div>
                      ) : (
                        disputesData.requires_review.map((rc) => (
                          <div key={rc.case_id} className="rounded-lg border border-violet-200 bg-violet-50 p-4 text-sm space-y-1">
                            <div className="flex items-center justify-between">
                              <span className="font-bold text-violet-900">{rc.case_type} — Root: {rc.root_message_id}</span>
                              <StatusBadge status="REQUIRES_REVIEW" />
                            </div>
                            <p className="text-violet-800">{rc.details}</p>
                            <div className="text-xs text-violet-700">Affected IDs: {rc.affected_message_ids.join(', ')}</div>
                          </div>
                        ))
                      )}
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          {/* SCREEN 5 — CORRECTION NOTES */}
          {screen === 'corrections' && (
            <div className="space-y-4">
              {!correctionsData ? (
                <div className="text-sm text-slate-500">Import and analyze a scholarship first.</div>
              ) : (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-2">
                    <div className="flex flex-wrap gap-2">
                      <button
                        onClick={() => setNoteTab('ACTIVE_INCORRECT')}
                        className={`rounded-md px-3 py-1.5 text-sm font-semibold ${noteTab === 'ACTIVE_INCORRECT' ? 'bg-blue-700 text-white' : 'bg-slate-100 text-slate-700'}`}
                      >
                        Active Corrections ({correctionsData.summary.active_incorrect_notes})
                      </button>
                      <button
                        onClick={() => setNoteTab('ACTIVE_UNKNOWN')}
                        className={`rounded-md px-3 py-1.5 text-sm font-semibold ${noteTab === 'ACTIVE_UNKNOWN' ? 'bg-amber-600 text-white' : 'bg-slate-100 text-slate-700'}`}
                      >
                        Unknown Clarifications ({correctionsData.summary.active_unknown_clarifications})
                      </button>
                      <button
                        onClick={() => setNoteTab('WITHDRAWN')}
                        className={`rounded-md px-3 py-1.5 text-sm font-semibold ${noteTab === 'WITHDRAWN' ? 'bg-slate-700 text-white' : 'bg-slate-100 text-slate-700'}`}
                      >
                        Withdrawn Notes ({correctionsData.summary.withdrawn_notes})
                      </button>
                    </div>
                    <div className="flex gap-2">
                      <a
                        href={getExportUrl(selectedSchId, 'json')}
                        className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        Export JSON
                      </a>
                      <a
                        href={getExportUrl(selectedSchId, 'csv')}
                        className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        Export CSV
                      </a>
                    </div>
                  </div>

                  {filteredNotes.length === 0 ? (
                    <div className="rounded border border-slate-200 p-6 text-sm text-slate-500 text-center">No notes in this category.</div>
                  ) : (
                    <div className="space-y-3">
                      {filteredNotes.map((n) => (
                        <div
                          key={n.note_id}
                          className={`rounded-lg border p-4 space-y-2 ${n.status === 'WITHDRAWN' ? 'border-slate-300 bg-slate-50' : 'border-slate-200 bg-white'}`}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-2">
                              <StatusBadge status={n.status} />
                              <StatusBadge status={n.note_category} />
                              <code className="text-xs rounded bg-slate-100 px-1.5 py-0.5 border border-slate-200">{n.group_key}</code>
                            </div>
                            <span className="text-xs text-slate-500">
                              Created v{n.created_office_version}
                              {n.withdrawn_office_version ? ` → Withdrawn v${n.withdrawn_office_version}` : ''}
                            </span>
                          </div>
                          <p className={`text-sm ${n.status === 'WITHDRAWN' ? 'text-slate-600 line-through' : 'text-slate-900 font-medium'}`}>
                            {n.note_text}
                          </p>
                          <div className="flex flex-wrap gap-1.5 items-center text-xs text-slate-600">
                            <span className="font-semibold">Affected ({n.affected_message_ids.length}):</span>
                            {n.affected_message_ids.map((mid) => (
                              <span key={mid} className="rounded bg-slate-100 border border-slate-200 px-1.5 py-0.5 font-mono text-slate-800">
                                {mid}
                              </span>
                            ))}
                          </div>
                          {n.withdrawal_reason && (
                            <div className="rounded border border-slate-300 bg-white px-3 py-2 text-xs text-slate-700">
                              <strong>Withdrawal Reason:</strong> {n.withdrawal_reason}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          {/* SCREEN 6 — OFFICE UPDATES & AUDIT */}
          {screen === 'audit' && (
            <div className="space-y-6">
              {!activeSch ? (
                <div className="text-sm text-slate-500">Import a scholarship first to manage office updates.</div>
              ) : (
                <>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 space-y-2 text-sm">
                      <h2 className="font-bold text-slate-900">Current Official Record (v{activeSch.active_office_version} — ACTIVE)</h2>
                      <div>Fee: <strong className="text-slate-900">{activeSch.official_fee}</strong></div>
                      <div>Deadline: <strong className="text-slate-900">{activeSch.official_deadline}</strong></div>
                      <p className="text-xs text-slate-500 pt-1">
                        Updating creates a new immutable version, re-evaluates all messages, withdraws obsolete notes with reasons, and preserves history.
                      </p>
                    </div>

                    <form onSubmit={handleOfficeUpdate} className="rounded-lg border border-slate-200 bg-white p-4 space-y-3 text-sm">
                      <h2 className="font-bold text-slate-900">Submit New Official Record Version</h2>
                      <div className="grid grid-cols-2 gap-3">
                        <label className="text-xs font-medium text-slate-700">
                          New Fee
                          <input
                            value={newFee}
                            onChange={(e) => setNewFee(e.target.value)}
                            className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
                            required
                          />
                        </label>
                        <label className="text-xs font-medium text-slate-700">
                          New Deadline (YYYY-MM-DD)
                          <input
                            value={newDeadline}
                            onChange={(e) => setNewDeadline(e.target.value)}
                            className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
                            required
                          />
                        </label>
                      </div>
                      <div className="grid grid-cols-2 gap-3">
                        <label className="text-xs font-medium text-slate-700">
                          Change Reason
                          <input
                            value={updateReason}
                            onChange={(e) => setUpdateReason(e.target.value)}
                            placeholder="e.g., Official circular update"
                            className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
                          />
                        </label>
                        <label className="text-xs font-medium text-slate-700">
                          Operator
                          <input
                            value={updateActor}
                            onChange={(e) => setUpdateActor(e.target.value)}
                            className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
                          />
                        </label>
                      </div>
                      <button
                        type="submit"
                        disabled={busy}
                        className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-50"
                      >
                        {busy ? 'Applying...' : 'Apply Update & Re-evaluate'}
                      </button>
                    </form>
                  </div>

                  {updateResult && (
                    <div className="rounded-lg border border-blue-200 bg-blue-50 p-4 space-y-3 text-sm">
                      <div className="font-bold text-blue-900">
                        Recalculation Summary: v{updateResult.previous_version.version} → v{updateResult.new_version.version}
                      </div>
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                        <KpiCard label="Notes Withdrawn" value={updateResult.recalculation_summary.notes_withdrawn} />
                        <KpiCard label="Notes Kept Active" value={updateResult.recalculation_summary.notes_kept_active} tone="blue" />
                        <KpiCard label="New Notes Created" value={updateResult.recalculation_summary.notes_created} tone="red" />
                        <KpiCard label="Changed Decisions" value={updateResult.recalculation_summary.messages_changed_decision} tone="amber" />
                      </div>
                      {updateResult.changed_decisions?.length > 0 && (
                        <div className="max-h-44 overflow-y-auto rounded border border-blue-200 bg-white">
                          <table className="w-full text-xs">
                            <thead className="bg-slate-50 border-b border-slate-200">
                              <tr>
                                <th className="px-3 py-1.5 text-left">Message</th>
                                <th className="px-3 py-1.5 text-left">Field</th>
                                <th className="px-3 py-1.5 text-left">Previous</th>
                                <th className="px-3 py-1.5 text-left">New</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100">
                              {updateResult.changed_decisions.map((c, idx) => (
                                <tr key={idx}>
                                  <td className="px-3 py-1.5 font-mono">{c.message_id}</td>
                                  <td className="px-3 py-1.5">{c.field_name}</td>
                                  <td className="px-3 py-1.5"><StatusBadge status={c.previous_status} /></td>
                                  <td className="px-3 py-1.5"><StatusBadge status={c.new_status} /></td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>
                  )}

                  <div className="rounded-lg border border-slate-200 bg-white overflow-hidden">
                    <div className="px-4 py-2.5 bg-slate-50 border-b border-slate-200 text-sm font-bold text-slate-900">
                      Audit History
                    </div>
                    {!auditData || auditData.audit_logs.length === 0 ? (
                      <div className="p-6 text-sm text-slate-500 text-center">No audit events recorded yet.</div>
                    ) : (
                      <ul className="divide-y divide-slate-100 text-xs max-h-96 overflow-y-auto">
                        {auditData.audit_logs.map((a) => (
                          <li key={a.audit_id} className="px-4 py-2.5 flex items-start justify-between gap-4">
                            <div>
                              <span className="font-bold text-slate-900">{a.event_type}</span>
                              {a.entity_id && <span className="ml-2 font-mono text-slate-500">({a.entity_id})</span>}
                              <div className="text-slate-700 mt-0.5">{a.reason}</div>
                            </div>
                            <div className="text-right shrink-0 text-slate-500">
                              <div>{a.created_at}</div>
                              <div>{a.actor}</div>
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </>
              )}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}

function DisputeTable({ rows, status }) {
  if (!rows || rows.length === 0) {
    return <div className="rounded border border-slate-200 p-6 text-sm text-slate-500 text-center">No items in this tab.</div>;
  }
  return (
    <div className="rounded-lg border border-slate-200 overflow-x-auto bg-white">
      <table className="w-full text-sm">
        <thead className="bg-slate-50 text-xs uppercase text-slate-600 border-b border-slate-200">
          <tr>
            <th className="px-4 py-2.5 text-left">Field</th>
            <th className="px-4 py-2.5 text-left">Originating Edit</th>
            <th className="px-4 py-2.5 text-left">Official</th>
            <th className="px-4 py-2.5 text-left">Effective</th>
            <th className="px-4 py-2.5 text-left">Affected Message IDs</th>
            <th className="px-4 py-2.5 text-left">Status</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((r) => (
            <React.Fragment key={r.group_key}>
              <tr>
                <td className="px-4 py-2.5 font-semibold uppercase text-xs">{r.field_name}</td>
                <td className="px-4 py-2.5 font-mono text-xs">{r.originating_edit_id} ({r.originating_message_id})</td>
                <td className="px-4 py-2.5">{r.official_value}</td>
                <td className="px-4 py-2.5 font-semibold">{r.effective_value ?? 'UNKNOWN'}</td>
                <td className="px-4 py-2.5 font-mono text-xs">{r.affected_message_ids.join(', ')}</td>
                <td className="px-4 py-2.5"><StatusBadge status={status} /></td>
              </tr>
              <tr className="bg-slate-50/70">
                <td colSpan={6} className="px-4 py-2 text-xs text-slate-600">{r.explanation}</td>
              </tr>
            </React.Fragment>
          ))}
        </tbody>
      </table>
    </div>
  );
}
