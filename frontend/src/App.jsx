import React, { useCallback, useEffect, useState } from 'react';
import {
  checkHealth,
  extractApiError,
  fetchAudit,
  fetchCorrections,
  fetchDisputeExplanation,
  fetchDisputes,
  fetchEvidenceReportJson,
  fetchMessages,
  fetchOverviewDetails,
  fetchScholarships,
  fetchTree,
  getExportUrl,
  importFiles,
  previewOfficeUpdate,
  runAnalyze,
  submitOfficeUpdate,
} from './api.js';
import { getT, LANG_OPTIONS } from './i18n.js';
import StatusBadge from './components/StatusBadge.jsx';
import TreeScreen from './components/TreeScreen.jsx';
import DashboardDetailView from './components/DashboardDetailView.jsx';
import ExplainDisputeModal from './components/ExplainDisputeModal.jsx';
import EvidenceReportModal from './components/EvidenceReportModal.jsx';

const NAV_IDS = ['dashboard', 'import', 'tree', 'disputes', 'corrections', 'audit'];

function KpiCard({ label, value, tone = 'default', onClick, hint }) {
  const cls =
    tone === 'red'
      ? 'border-red-200 bg-red-50 text-red-900 hover:border-red-400 hover:bg-red-100/70'
      : tone === 'amber'
      ? 'border-amber-200 bg-amber-50 text-amber-900 hover:border-amber-400 hover:bg-amber-100/70'
      : tone === 'violet'
      ? 'border-violet-200 bg-violet-50 text-violet-900 hover:border-violet-400 hover:bg-violet-100/70'
      : tone === 'blue'
      ? 'border-blue-200 bg-blue-50 text-blue-900 hover:border-blue-400 hover:bg-blue-100/70'
      : tone === 'slate'
      ? 'border-slate-300 bg-slate-100 text-slate-800 hover:border-slate-400 hover:bg-slate-200/70'
      : 'border-slate-200 bg-slate-50 text-slate-900 hover:border-blue-400 hover:bg-blue-50/40';
  return (
    <button
      type="button"
      onClick={onClick}
      className={`text-left w-full rounded-lg border p-4 transition cursor-pointer focus:outline-none focus:ring-2 focus:ring-blue-600 ${cls}`}
    >
      <div className="text-xs font-semibold uppercase tracking-wide opacity-80">{label}</div>
      <div className="mt-1 text-2xl font-bold">{value ?? 0}</div>
      {hint && <div className="mt-1.5 text-[11px] font-medium opacity-75">{hint}</div>}
    </button>
  );
}

export default function App() {
  const [lang, setLang] = useState('en');
  const t = getT(lang);

  const [screen, setScreen] = useState('dashboard');
  const [detailSection, setDetailSection] = useState(null); // one of the 8 KPI card sections
  const [detailFilters, setDetailFilters] = useState({}); // preserved per section

  const [healthOk, setHealthOk] = useState(null);
  const [summary, setSummary] = useState({ totals: {}, scholarships: [] });
  const [selectedSchId, setSelectedSchId] = useState('');
  const [globalError, setGlobalError] = useState('');
  const [busy, setBusy] = useState(false);

  // Drill-down backend data
  const [messagesData, setMessagesData] = useState([]);
  const [overviewDetails, setOverviewDetails] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState('');

  // Explain modal state ("WHY IS THIS DISPUTED?")
  const [explainOpen, setExplainOpen] = useState(false);
  const [explainData, setExplainData] = useState(null);
  const [explainLoading, setExplainLoading] = useState(false);
  const [explainError, setExplainError] = useState('');

  // Evidence report modal state
  const [reportOpen, setReportOpen] = useState(false);
  const [reportData, setReportData] = useState(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [reportError, setReportError] = useState('');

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

  // Office update & preview state
  const [newFee, setNewFee] = useState('');
  const [newDeadline, setNewDeadline] = useState('');
  const [updateReason, setUpdateReason] = useState('');
  const [updateActor, setUpdateActor] = useState('Scholarship Officer');
  const [previewResult, setPreviewResult] = useState(null);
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

  const loadDrilldownData = useCallback(async () => {
    setDetailLoading(true);
    setDetailError('');
    try {
      const [msgs, ov] = await Promise.all([fetchMessages(), fetchOverviewDetails()]);
      setMessagesData(msgs.messages || []);
      setOverviewDetails(ov);
    } catch (err) {
      setDetailError(extractApiError(err));
    } finally {
      setDetailLoading(false);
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

  // Clear preview/update banners when switching scholarship so nothing is stale
  useEffect(() => {
    setPreviewResult(null);
    setUpdateResult(null);
  }, [selectedSchId]);

  const openDashboardCard = async (section) => {
    setDetailSection(section);
    setScreen('detail');
    await Promise.all([loadScholarships(), loadDrilldownData()]);
  };

  const handleExplainDispute = async (schId, groupKey) => {
    setExplainOpen(true);
    setExplainData(null);
    setExplainError('');
    setExplainLoading(true);
    try {
      setExplainData(await fetchDisputeExplanation(schId, groupKey));
    } catch (err) {
      setExplainError(extractApiError(err));
    } finally {
      setExplainLoading(false);
    }
  };

  const handleGenerateReport = async (schId) => {
    if (!schId) return;
    setReportOpen(true);
    setReportData(null);
    setReportError('');
    setReportLoading(true);
    try {
      setReportData(await fetchEvidenceReportJson(schId));
    } catch (err) {
      setReportError(extractApiError(err));
    } finally {
      setReportLoading(false);
    }
  };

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
      if (detailSection) await loadDrilldownData();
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
      if (screen === 'detail') await loadDrilldownData();
      if (selectedSchId && ['tree', 'disputes', 'corrections', 'audit'].includes(screen)) {
        await loadScholarshipDetails(selectedSchId, screen);
      }
    } catch (err) {
      setGlobalError(extractApiError(err));
    } finally {
      setBusy(false);
    }
  };

  const handlePreviewImpact = async () => {
    if (!selectedSchId) return;
    setBusy(true);
    setGlobalError('');
    setPreviewResult(null);
    try {
      const res = await previewOfficeUpdate({
        scholarship_id: selectedSchId,
        official_fee: newFee,
        official_deadline: newDeadline,
        reason: updateReason,
        actor: updateActor,
      });
      setPreviewResult(res);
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
      setPreviewResult(null);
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

  const currentSectionFilters = (detailSection && detailFilters[detailSection]) || {};
  const setCurrentSectionFilters = (next) => {
    if (!detailSection) return;
    setDetailFilters((prev) => ({ ...prev, [detailSection]: next }));
  };

  return (
    <div className="min-h-screen flex bg-white text-slate-900">
      {/* Sidebar */}
      <aside className="w-60 shrink-0 border-r border-slate-200 bg-slate-50 flex flex-col no-print">
        <div className="px-5 py-5 border-b border-slate-200">
          <div className="text-lg font-extrabold tracking-tight text-blue-800">SCHOLARTRACE</div>
          <p className="mt-1 text-[11px] leading-snug text-slate-600">{t.tagline}</p>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {NAV_IDS.map((id) => {
            const isActive = screen === id || (screen === 'detail' && id === 'dashboard');
            return (
              <button
                key={id}
                onClick={() => setScreen(id)}
                className={`w-full text-left rounded-md px-3 py-2 text-sm font-medium transition ${
                  isActive ? 'bg-blue-700 text-white shadow-sm' : 'text-slate-700 hover:bg-slate-200/70'
                }`}
              >
                {t.nav[id]}
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-200 text-xs space-y-1">
          <div className="flex items-center gap-2 font-medium text-slate-700">
            <span className={`inline-block h-2 w-2 rounded-full ${healthOk ? 'bg-green-600' : 'bg-red-500'}`} />
            {healthOk === null ? t.offlineChecking : healthOk ? t.offlineReady : t.offlineDown}
          </div>
          <div className="text-[11px] text-slate-500">{t.localDbHint}</div>
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-6 py-3.5 no-print">
          <h1 className="text-lg font-bold text-slate-900">
            {screen === 'detail' && detailSection ? t.detailTitles[detailSection] : t.nav[screen]}
          </h1>
          <div className="flex flex-wrap items-center gap-2.5">
            {/* Language Switcher */}
            <div className="inline-flex rounded-md border border-slate-300 bg-slate-50 p-0.5 text-xs" role="group" aria-label="Language">
              {LANG_OPTIONS.map((opt) => (
                <button
                  key={opt.code}
                  type="button"
                  onClick={() => setLang(opt.code)}
                  className={`rounded px-2 py-1 font-semibold transition ${
                    lang === opt.code ? 'bg-blue-700 text-white' : 'text-slate-700 hover:bg-slate-200'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {summary.scholarships.length > 0 && (
              <label className="flex items-center gap-1.5 text-xs font-medium text-slate-600">
                <span>{t.scholarship}:</span>
                <select
                  value={selectedSchId}
                  onChange={(e) => setSelectedSchId(e.target.value)}
                  className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs font-medium text-slate-900"
                >
                  {summary.scholarships.map((s) => (
                    <option key={s.scholarship_id} value={s.scholarship_id}>
                      {s.scholarship_id} — {s.name}
                    </option>
                  ))}
                </select>
              </label>
            )}

            {selectedSchId && (
              <button
                onClick={() => handleGenerateReport(selectedSchId)}
                className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-100"
              >
                {t.buttons.generateEvidence}
              </button>
            )}

            <button
              onClick={handleAnalyze}
              disabled={busy || summary.scholarships.length === 0}
              className="rounded-md border border-blue-700 px-2.5 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-50 disabled:opacity-40"
            >
              {t.reanalyzeAll}
            </button>
          </div>
        </header>

        <main className="flex-1 p-6 overflow-y-auto space-y-6 no-print">
          {globalError && (
            <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800 flex items-center justify-between">
              <span>{globalError}</span>
              <button onClick={() => setGlobalError('')} className="text-xs font-semibold underline ml-4">
                {t.dismiss}
              </button>
            </div>
          )}

          {/* SCREEN 1 — INTERACTIVE DASHBOARD */}
          {screen === 'dashboard' && (
            <div className="space-y-6">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <KpiCard label={t.kpi.scholarships} value={totals.scholarships} onClick={() => openDashboardCard('scholarships')} hint={t.clickToInspect} />
                <KpiCard label={t.kpi.messages} value={totals.messages} tone="blue" onClick={() => openDashboardCard('messages')} hint={t.clickToInspect} />
                <KpiCard label={t.kpi.incorrect} value={totals.incorrect_fields} tone="red" onClick={() => openDashboardCard('incorrect')} hint={t.clickToInspect} />
                <KpiCard label={t.kpi.unknown} value={totals.unknown_fields} tone="amber" onClick={() => openDashboardCard('unknown')} hint={t.clickToInspect} />
                <KpiCard label={t.kpi.review_cases} value={totals.review_cases} tone="violet" onClick={() => openDashboardCard('review_cases')} hint={t.clickToInspect} />
                <KpiCard label={t.kpi.invalid_chains} value={totals.invalid_chains} tone="violet" onClick={() => openDashboardCard('invalid_chains')} hint={t.clickToInspect} />
                <KpiCard label={t.kpi.active_notes} value={totals.active_correction_notes} tone="blue" onClick={() => openDashboardCard('active_notes')} hint={t.clickToInspect} />
                <KpiCard label={t.kpi.withdrawn_notes} value={totals.withdrawn_notes} tone="slate" onClick={() => openDashboardCard('withdrawn_notes')} hint={t.clickToInspect} />
              </div>

              <div className="rounded-lg border border-slate-200 bg-white overflow-hidden">
                <div className="px-4 py-3 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
                  <h2 className="text-sm font-bold text-slate-900">{t.overviewTitle}</h2>
                  <div className="flex items-center gap-3">
                    <span className="text-[11px] text-slate-500" title={t.tooltips.unknownVsIncorrect}>
                      {t.kpi.unknown_clarifications}: <strong className="text-amber-700">{totals.active_unknown_clarifications ?? 0}</strong> ⓘ
                    </span>
                    <button onClick={loadScholarships} className="text-xs font-semibold text-blue-700 hover:underline">
                      {t.refresh}
                    </button>
                  </div>
                </div>
                {summary.scholarships.length === 0 ? (
                  <div className="p-8 text-center text-sm text-slate-500">{t.emptyImportPrompt}</div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead className="bg-slate-50 text-xs uppercase text-slate-600 border-b border-slate-200">
                        <tr>
                          <th className="px-4 py-2.5 text-left">scholarship_id</th>
                          <th className="px-4 py-2.5 text-left">version</th>
                          <th className="px-4 py-2.5 text-left">official_fee</th>
                          <th className="px-4 py-2.5 text-left">official_deadline</th>
                          <th className="px-4 py-2.5 text-right">Msgs</th>
                          <th className="px-4 py-2.5 text-right">Incorrect</th>
                          <th className="px-4 py-2.5 text-right">Unknown</th>
                          <th className="px-4 py-2.5 text-right">Review</th>
                          <th className="px-4 py-2.5 text-right">Active</th>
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
                            <td className="px-4 py-2.5 font-mono font-semibold text-blue-700">{s.scholarship_id}</td>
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

          {/* DRILL-DOWN DETAIL VIEW FOR ALL 8 DASHBOARD CARDS */}
          {screen === 'detail' && detailSection && (
            <DashboardDetailView
              section={detailSection}
              scholarships={summary.scholarships}
              messages={messagesData}
              overviewDetails={overviewDetails}
              filters={currentSectionFilters}
              onFiltersChange={setCurrentSectionFilters}
              onBack={() => setScreen('dashboard')}
              onRefresh={async () => {
                await Promise.all([loadScholarships(), loadDrilldownData()]);
              }}
              onOpenScholarshipTree={(schId) => {
                setSelectedSchId(schId);
                setScreen('tree');
              }}
              onExplainDispute={handleExplainDispute}
              onGenerateReport={handleGenerateReport}
              loading={detailLoading}
              error={detailError}
              t={t}
              StatusBadge={StatusBadge}
            />
          )}

          {/* SCREEN 2 — DATA IMPORT */}
          {screen === 'import' && (
            <div className="space-y-6 max-w-4xl">
              <form onSubmit={handleImport} className="rounded-lg border border-slate-200 bg-slate-50 p-5 space-y-4">
                <h2 className="text-sm font-bold text-slate-900">Upload Official / Local Files (JSON or CSV)</h2>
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
                    {busy ? t.loading : t.buttons.importDataset}
                  </button>
                  <button
                    type="button"
                    onClick={handleAnalyze}
                    disabled={busy || summary.scholarships.length === 0}
                    className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-100 disabled:opacity-50"
                  >
                    {t.buttons.runAnalysis}
                  </button>
                </div>
              </form>

              {importResult && (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                    <KpiCard label={t.kpi.messages} value={importResult.import_summary.messages_accepted} tone="blue" onClick={() => openDashboardCard('messages')} />
                    <KpiCard label="Rejected Messages" value={importResult.import_summary.messages_rejected} tone="red" onClick={() => {}} />
                    <KpiCard label="Duplicate Warnings" value={importResult.import_summary.duplicate_identical_warnings} tone="amber" onClick={() => {}} />
                    <KpiCard label="Quarantined Conflicts" value={importResult.import_summary.conflicting_duplicate_review_cases} tone="violet" onClick={() => openDashboardCard('review_cases')} />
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
                <div className="text-sm text-slate-500">{t.noData}</div>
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
                    <DisputeTable
                      rows={disputesData.incorrect_disputes}
                      status="INCORRECT"
                      schId={selectedSchId}
                      onExplain={handleExplainDispute}
                      t={t}
                    />
                  )}
                  {disputeTab === 'unknown' && (
                    <DisputeTable
                      rows={disputesData.unknown_items}
                      status="UNKNOWN"
                      schId={selectedSchId}
                      onExplain={handleExplainDispute}
                      t={t}
                    />
                  )}
                  {disputeTab === 'review' && (
                    <div className="space-y-2">
                      {disputesData.requires_review.length === 0 ? (
                        <div className="rounded border border-slate-200 p-6 text-sm text-slate-500 text-center">{t.noData}</div>
                      ) : (
                        disputesData.requires_review.map((rc) => (
                          <div key={rc.case_id} className="rounded-lg border border-violet-200 bg-violet-50 p-4 text-sm space-y-1">
                            <div className="flex items-center justify-between">
                              <span className="font-bold text-violet-900">{rc.case_type} — Root: {rc.root_message_id}</span>
                              <StatusBadge status="REQUIRES_REVIEW" text={t.status.REQUIRES_REVIEW} />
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
                <div className="text-sm text-slate-500">{t.noData}</div>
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
                    <div className="flex flex-wrap gap-2">
                      <a
                        href={getExportUrl(selectedSchId, 'json')}
                        className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        {t.buttons.exportJson}
                      </a>
                      <a
                        href={getExportUrl(selectedSchId, 'csv')}
                        className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        {t.buttons.exportCsv}
                      </a>
                    </div>
                  </div>

                  {filteredNotes.length === 0 ? (
                    <div className="rounded border border-slate-200 p-6 text-sm text-slate-500 text-center">{t.noData}</div>
                  ) : (
                    <div className="space-y-3">
                      {filteredNotes.map((n) => (
                        <div
                          key={n.note_id}
                          className={`rounded-lg border p-4 space-y-2 ${n.status === 'WITHDRAWN' ? 'border-slate-300 bg-slate-50' : 'border-slate-200 bg-white'}`}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex flex-wrap items-center gap-2">
                              <StatusBadge status={n.status} text={t.status[n.status]} />
                              <StatusBadge status={n.note_category} text={t.status[n.note_category]} />
                              <code className="text-xs rounded bg-slate-100 px-1.5 py-0.5 border border-slate-200">{n.group_key}</code>
                            </div>
                            <div className="flex items-center gap-2">
                              <button
                                onClick={() => handleExplainDispute(selectedSchId, n.group_key)}
                                className="rounded-md bg-blue-700 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-blue-800"
                              >
                                {t.buttons.whyDisputed}
                              </button>
                              <span className="text-xs text-slate-500">
                                Created v{n.created_office_version}
                                {n.withdrawn_office_version ? ` → Withdrawn v${n.withdrawn_office_version}` : ''}
                              </span>
                            </div>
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

          {/* SCREEN 6 — OFFICE UPDATES, PREVIEW IMPACT & AUDIT */}
          {screen === 'audit' && (
            <div className="space-y-6">
              {!activeSch ? (
                <div className="text-sm text-slate-500">{t.emptyImportPrompt}</div>
              ) : (
                <>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 space-y-2 text-sm">
                      <h2 className="font-bold text-slate-900">
                        {t.preview.currentOffice} (v{activeSch.active_office_version} — ACTIVE)
                      </h2>
                      <div>Fee: <strong className="text-slate-900">{activeSch.official_fee}</strong></div>
                      <div>Deadline: <strong className="text-slate-900">{activeSch.official_deadline}</strong></div>
                      <p className="text-xs text-slate-500 pt-1">
                        Use <strong>{t.buttons.previewImpact}</strong> first to simulate read-only changes without modifying SQLite.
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
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={handlePreviewImpact}
                          disabled={busy}
                          className="rounded-md border border-amber-600 bg-amber-50 px-4 py-2 text-sm font-semibold text-amber-900 hover:bg-amber-100 disabled:opacity-50"
                        >
                          {t.buttons.previewImpact}
                        </button>
                        <button
                          type="submit"
                          disabled={busy}
                          className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-50"
                        >
                          {busy ? t.loading : t.buttons.applyUpdate}
                        </button>
                      </div>
                    </form>
                  </div>

                  {/* READ-ONLY PREVIEW IMPACT PANEL */}
                  {previewResult && (
                    <div className="rounded-lg border-2 border-amber-400 bg-amber-50 p-4 space-y-3 text-sm">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="font-bold text-amber-950">
                          {t.preview.title}: v{previewResult.current_office.version} → v{previewResult.proposed_office.version}
                        </div>
                        <button onClick={() => setPreviewResult(null)} className="text-xs font-semibold text-amber-900 underline">
                          {t.dismiss}
                        </button>
                      </div>
                      <div className="rounded border border-amber-300 bg-white px-3 py-2 text-xs font-semibold text-amber-900">
                        {t.preview.banner}
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                        <div className="rounded border border-amber-200 bg-white p-2.5">
                          <strong>{t.preview.currentOffice} (v{previewResult.current_office.version}):</strong> Fee{' '}
                          {previewResult.current_office.official_fee} | Deadline {previewResult.current_office.official_deadline}
                        </div>
                        <div className="rounded border border-amber-200 bg-white p-2.5">
                          <strong>{t.preview.proposedOffice} (v{previewResult.proposed_office.version}):</strong> Fee{' '}
                          {previewResult.proposed_office.official_fee} | Deadline {previewResult.proposed_office.official_deadline}
                        </div>
                      </div>
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                        <div className="rounded border border-slate-200 bg-white p-3">
                          <div className="text-slate-500">{t.preview.expectedWithdraw}</div>
                          <div className="text-xl font-bold text-slate-900">{previewResult.recalculation_summary.notes_withdrawn}</div>
                        </div>
                        <div className="rounded border border-blue-200 bg-white p-3">
                          <div className="text-blue-700">{t.preview.expectedKeep}</div>
                          <div className="text-xl font-bold text-blue-800">{previewResult.recalculation_summary.notes_kept_active}</div>
                        </div>
                        <div className="rounded border border-red-200 bg-white p-3">
                          <div className="text-red-700">{t.preview.expectedNew}</div>
                          <div className="text-xl font-bold text-red-800">{previewResult.new_incorrect_groups_expected.length}</div>
                        </div>
                        <div className="rounded border border-amber-300 bg-white p-3">
                          <div className="text-amber-800">{t.preview.changedDecisions}</div>
                          <div className="text-xl font-bold text-amber-900">{previewResult.recalculation_summary.messages_changed_decision}</div>
                        </div>
                      </div>
                      {previewResult.notes_expected_to_withdraw.length > 0 && (
                        <div className="text-xs space-y-1">
                          <div className="font-bold text-amber-950">{t.preview.expectedWithdraw}:</div>
                          {previewResult.notes_expected_to_withdraw.map((w) => (
                            <div key={w.group_key} className="rounded border border-amber-200 bg-white px-2.5 py-1.5 font-mono">
                              {w.group_key} — <span className="font-sans text-slate-700">{w.expected_reason}</span>
                            </div>
                          ))}
                        </div>
                      )}
                      {previewResult.new_incorrect_groups_expected.length > 0 && (
                        <div className="text-xs space-y-1">
                          <div className="font-bold text-red-900">{t.preview.expectedNew}:</div>
                          {previewResult.new_incorrect_groups_expected.map((g) => (
                            <div key={g.group_key} className="rounded border border-red-200 bg-white px-2.5 py-1.5 font-mono">
                              {g.group_key} — affected: [{g.affected_message_ids.join(', ')}]
                            </div>
                          ))}
                        </div>
                      )}
                      {previewResult.changed_decisions.length > 0 && (
                        <div className="max-h-40 overflow-y-auto rounded border border-amber-200 bg-white">
                          <table className="w-full text-xs">
                            <thead className="bg-slate-50 border-b border-slate-200">
                              <tr>
                                <th className="px-3 py-1.5 text-left">Message</th>
                                <th className="px-3 py-1.5 text-left">Field</th>
                                <th className="px-3 py-1.5 text-left">Previous</th>
                                <th className="px-3 py-1.5 text-left">Expected</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100">
                              {previewResult.changed_decisions.map((c, idx) => (
                                <tr key={idx}>
                                  <td className="px-3 py-1.5 font-mono">{c.message_id}</td>
                                  <td className="px-3 py-1.5">{c.field_name}</td>
                                  <td className="px-3 py-1.5"><StatusBadge status={c.previous_status} text={t.status[c.previous_status]} /></td>
                                  <td className="px-3 py-1.5"><StatusBadge status={c.new_status} text={t.status[c.new_status]} /></td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>
                  )}

                  {updateResult && (
                    <div className="rounded-lg border border-blue-200 bg-blue-50 p-4 space-y-3 text-sm">
                      <div className="font-bold text-blue-900">
                        Recalculation Summary: v{updateResult.previous_version.version} → v{updateResult.new_version.version}
                      </div>
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                        <div className="rounded border border-slate-200 bg-white p-3">
                          <div className="text-slate-500">Notes Withdrawn</div>
                          <div className="text-xl font-bold text-slate-900">{updateResult.recalculation_summary.notes_withdrawn}</div>
                        </div>
                        <div className="rounded border border-blue-200 bg-white p-3">
                          <div className="text-blue-700">Notes Kept Active</div>
                          <div className="text-xl font-bold text-blue-800">{updateResult.recalculation_summary.notes_kept_active}</div>
                        </div>
                        <div className="rounded border border-red-200 bg-white p-3">
                          <div className="text-red-700">New Notes Created</div>
                          <div className="text-xl font-bold text-red-800">{updateResult.recalculation_summary.notes_created}</div>
                        </div>
                        <div className="rounded border border-amber-200 bg-white p-3">
                          <div className="text-amber-800">Changed Decisions</div>
                          <div className="text-xl font-bold text-amber-900">{updateResult.recalculation_summary.messages_changed_decision}</div>
                        </div>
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
                                  <td className="px-3 py-1.5"><StatusBadge status={c.previous_status} text={t.status[c.previous_status]} /></td>
                                  <td className="px-3 py-1.5"><StatusBadge status={c.new_status} text={t.status[c.new_status]} /></td>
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
                      <div className="p-6 text-sm text-slate-500 text-center">{t.noData}</div>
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

      {/* Explain Dispute Modal */}
      {explainOpen && (
        <ExplainDisputeModal
          data={explainData}
          loading={explainLoading}
          error={explainError}
          onClose={() => setExplainOpen(false)}
          t={t}
          StatusBadge={StatusBadge}
        />
      )}

      {/* Evidence Report Modal */}
      {reportOpen && (
        <EvidenceReportModal
          report={reportData}
          loading={reportLoading}
          error={reportError}
          onClose={() => setReportOpen(false)}
          t={t}
          StatusBadge={StatusBadge}
        />
      )}
    </div>
  );
}

function DisputeTable({ rows, status, schId, onExplain, t }) {
  if (!rows || rows.length === 0) {
    return <div className="rounded border border-slate-200 p-6 text-sm text-slate-500 text-center">{t.noData}</div>;
  }
  return (
    <div className="rounded-lg border border-slate-200 overflow-x-auto bg-white">
      <table className="w-full text-sm">
        <thead className="bg-slate-50 text-xs uppercase text-slate-600 border-b border-slate-200">
          <tr>
            <th className="px-4 py-2.5 text-left">Field</th>
            <th className="px-4 py-2.5 text-left" title={t.tooltips.originatingEdit}>Originating Edit ⓘ</th>
            <th className="px-4 py-2.5 text-left">Official</th>
            <th className="px-4 py-2.5 text-left">Effective</th>
            <th className="px-4 py-2.5 text-left">Affected Message IDs</th>
            <th className="px-4 py-2.5 text-left">Status</th>
            <th className="px-4 py-2.5 text-right">Action</th>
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
                <td className="px-4 py-2.5"><StatusBadge status={status} text={t.status[status]} /></td>
                <td className="px-4 py-2.5 text-right whitespace-nowrap">
                  <button
                    onClick={() => onExplain(schId, r.group_key)}
                    className="rounded-md bg-blue-700 px-2.5 py-1 text-xs font-semibold text-white hover:bg-blue-800"
                  >
                    {t.buttons.whyDisputed}
                  </button>
                </td>
              </tr>
              <tr className="bg-slate-50/70">
                <td colSpan={7} className="px-4 py-2 text-xs text-slate-600">{r.explanation}</td>
              </tr>
            </React.Fragment>
          ))}
        </tbody>
      </table>
    </div>
  );
}
