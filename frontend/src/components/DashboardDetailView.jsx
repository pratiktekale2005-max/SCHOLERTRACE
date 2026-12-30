import React, { useMemo, useState } from 'react';

const PAGE_SIZE = 10;

export default function DashboardDetailView({
  section,
  scholarships,
  messages,
  overviewDetails,
  filters,
  onFiltersChange,
  onBack,
  onRefresh,
  onOpenScholarshipTree,
  onExplainDispute,
  onGenerateReport,
  loading,
  error,
  t,
  StatusBadge,
}) {
  const [page, setPage] = useState(1);

  const search = filters.search || '';
  const schFilter = filters.scholarshipId || '';
  const sortDir = filters.sortDir || 'asc';

  const setFilter = (patch) => {
    onFiltersChange({ ...filters, ...patch });
    setPage(1);
  };

  const rows = useMemo(() => {
    const q = search.trim().toLowerCase();
    const matches = (obj) => {
      if (schFilter && obj.scholarship_id && obj.scholarship_id !== schFilter) return false;
      if (schFilter && section === 'review_cases' && obj.scholarship_id !== schFilter) return false;
      if (!q) return true;
      return JSON.stringify(obj).toLowerCase().includes(q);
    };

    let list = [];
    if (section === 'scholarships') list = scholarships.filter(matches);
    else if (section === 'messages') list = messages.filter(matches);
    else if (section === 'incorrect') list = (overviewDetails?.incorrect_disputes || []).filter(matches);
    else if (section === 'unknown') list = (overviewDetails?.unknown_items || []).filter(matches);
    else if (section === 'review_cases') list = (overviewDetails?.review_cases || []).filter(matches);
    else if (section === 'invalid_chains') list = (overviewDetails?.invalid_messages || []).filter(matches);
    else if (section === 'active_notes') list = (overviewDetails?.active_notes || []).filter(matches);
    else if (section === 'withdrawn_notes') list = (overviewDetails?.withdrawn_notes || []).filter(matches);

    const keyFn = (r) =>
      String(r.group_key || r.message_id || r.scholarship_id || r.root_message_id || r.note_id || '');
    list = [...list].sort((a, b) =>
      sortDir === 'asc' ? keyFn(a).localeCompare(keyFn(b)) : keyFn(b).localeCompare(keyFn(a))
    );
    return list;
  }, [section, scholarships, messages, overviewDetails, search, schFilter, sortDir]);

  const totalPages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageRows = rows.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  return (
    <div className="space-y-4">
      {/* Breadcrumb & Actions */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <nav className="text-xs text-slate-500 flex items-center gap-1.5" aria-label="Breadcrumb">
            <button onClick={onBack} className="font-semibold text-blue-700 hover:underline">
              {t.nav.dashboard}
            </button>
            <span>/</span>
            <span className="text-slate-800 font-medium">{t.detailTitles[section]}</span>
          </nav>
          <h2 className="text-lg font-bold text-slate-900">
            {t.detailTitles[section]} <span className="text-sm font-medium text-slate-500">({rows.length})</span>
          </h2>
          <p className="text-xs text-slate-600">{t.detailSubtitles[section]}</p>
        </div>

        <div className="flex gap-2">
          <button
            onClick={onRefresh}
            disabled={loading}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
          >
            {t.refresh}
          </button>
          <button
            onClick={onBack}
            className="rounded-md bg-blue-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-800"
          >
            {t.backToDashboard}
          </button>
        </div>
      </div>

      {/* Filters & Search */}
      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3">
        <input
          value={search}
          onChange={(e) => setFilter({ search: e.target.value })}
          placeholder={t.searchPlaceholder}
          className="flex-1 min-w-[200px] rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs"
        />
        <select
          value={schFilter}
          onChange={(e) => setFilter({ scholarshipId: e.target.value })}
          className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
        >
          <option value="">{t.allScholarships}</option>
          {scholarships.map((s) => (
            <option key={s.scholarship_id} value={s.scholarship_id}>
              {s.scholarship_id}
            </option>
          ))}
        </select>
        <button
          onClick={() => setFilter({ sortDir: sortDir === 'asc' ? 'desc' : 'asc' })}
          className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
        >
          {sortDir === 'asc' ? t.sortAsc : t.sortDesc}
        </button>
      </div>

      {error && <div className="rounded border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">{error}</div>}
      {loading && <div className="rounded border border-slate-200 p-6 text-center text-sm text-slate-500">{t.loading}</div>}

      {!loading && pageRows.length === 0 && (
        <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          {t.noData}
        </div>
      )}

      {!loading && pageRows.length > 0 && (
        <div className="rounded-lg border border-slate-200 bg-white overflow-x-auto">
          {section === 'scholarships' && (
            <table className="w-full text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-2.5 text-left">scholarship_id</th>
                  <th className="px-4 py-2.5 text-left">name</th>
                  <th className="px-4 py-2.5 text-left">official_fee</th>
                  <th className="px-4 py-2.5 text-left">official_deadline</th>
                  <th className="px-4 py-2.5 text-left">version</th>
                  <th className="px-4 py-2.5 text-right">Msgs / Inc / Unk</th>
                  <th className="px-4 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {pageRows.map((s) => (
                  <tr key={s.scholarship_id} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5 font-mono font-bold text-blue-700">{s.scholarship_id}</td>
                    <td className="px-4 py-2.5">{s.name}</td>
                    <td className="px-4 py-2.5 font-semibold">{s.official_fee}</td>
                    <td className="px-4 py-2.5">{s.official_deadline}</td>
                    <td className="px-4 py-2.5"><StatusBadge status="ACTIVE" text={`v${s.active_office_version}`} /></td>
                    <td className="px-4 py-2.5 text-right font-mono">
                      {s.message_count} / <span className="text-red-700 font-bold">{s.incorrect_fields}</span> / <span className="text-amber-700 font-bold">{s.unknown_fields}</span>
                    </td>
                    <td className="px-4 py-2.5 text-right space-x-2 whitespace-nowrap">
                      <button
                        onClick={() => onOpenScholarshipTree(s.scholarship_id)}
                        className="rounded border border-blue-700 px-2 py-1 text-[11px] font-semibold text-blue-700 hover:bg-blue-50"
                      >
                        {t.buttons.openDetails}
                      </button>
                      <button
                        onClick={() => onGenerateReport(s.scholarship_id)}
                        className="rounded border border-slate-300 bg-white px-2 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        {t.buttons.generateEvidence}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {section === 'messages' && (
            <table className="w-full text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                <tr>
                  <th className="px-3 py-2.5 text-left">message_id</th>
                  <th className="px-3 py-2.5 text-left">scholarship_id</th>
                  <th className="px-3 py-2.5 text-left">parent_message_id</th>
                  <th className="px-3 py-2.5 text-left">sender</th>
                  <th className="px-3 py-2.5 text-left">timestamp</th>
                  <th className="px-3 py-2.5 text-left">changed_fields</th>
                  <th className="px-3 py-2.5 text-left">status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {pageRows.map((m) => (
                  <tr key={m.message_id} className="hover:bg-slate-50">
                    <td className="px-3 py-2 font-mono font-semibold text-slate-900">{m.message_id}</td>
                    <td className="px-3 py-2 font-mono text-blue-700">{m.scholarship_id}</td>
                    <td className="px-3 py-2 font-mono">{m.parent_message_id || 'NULL (ROOT)'}</td>
                    <td className="px-3 py-2">{m.sender || '—'}</td>
                    <td className="px-3 py-2 font-mono text-[11px] text-slate-600">{m.timestamp}</td>
                    <td className="px-3 py-2 font-mono text-[11px]">
                      {m.changed_fields.length === 0
                        ? 'Omitted (inherit)'
                        : m.changed_fields.map((e) => `${e.field_name}:${e.operation}${e.new_value !== null ? `=${e.new_value}` : ''}`).join(', ')}
                    </td>
                    <td className="px-3 py-2"><StatusBadge status={m.structural_status} text={t.status[m.structural_status]} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {(section === 'incorrect' || section === 'unknown') && (
            <table className="w-full text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                <tr>
                  <th className="px-3 py-2.5 text-left">scholarship_id</th>
                  <th className="px-3 py-2.5 text-left">field</th>
                  <th className="px-3 py-2.5 text-left">official</th>
                  <th className="px-3 py-2.5 text-left">effective</th>
                  <th className="px-3 py-2.5 text-left" title={t.tooltips.originatingEdit}>originating_edit_id ⓘ</th>
                  <th className="px-3 py-2.5 text-left">affected_message_ids</th>
                  <th className="px-3 py-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {pageRows.map((d) => (
                  <React.Fragment key={d.group_key}>
                    <tr className="hover:bg-slate-50">
                      <td className="px-3 py-2 font-mono text-blue-700 font-semibold">{d.scholarship_id}</td>
                      <td className="px-3 py-2 font-semibold uppercase">{d.field_name}</td>
                      <td className="px-3 py-2">{d.official_value}</td>
                      <td className="px-3 py-2 font-semibold">
                        {section === 'unknown' ? <StatusBadge status="UNKNOWN" text={t.status.UNKNOWN} /> : d.effective_value}
                      </td>
                      <td className="px-3 py-2 font-mono">{d.originating_edit_id} ({d.originating_message_id})</td>
                      <td className="px-3 py-2 font-mono">{d.affected_message_ids.join(', ')}</td>
                      <td className="px-3 py-2 text-right whitespace-nowrap">
                        <button
                          onClick={() => onExplainDispute(d.scholarship_id, d.group_key)}
                          className="rounded-md bg-blue-700 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-blue-800"
                        >
                          {t.buttons.whyDisputed}
                        </button>
                      </td>
                    </tr>
                    <tr className="bg-slate-50/70">
                      <td colSpan={7} className="px-3 py-1.5 text-[11px] text-slate-600">{d.explanation}</td>
                    </tr>
                  </React.Fragment>
                ))}
              </tbody>
            </table>
          )}

          {section === 'review_cases' && (
            <table className="w-full text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                <tr>
                  <th className="px-3 py-2.5 text-left">case_type</th>
                  <th className="px-3 py-2.5 text-left">scholarship_id</th>
                  <th className="px-3 py-2.5 text-left">root_message_id</th>
                  <th className="px-3 py-2.5 text-left">affected_message_ids</th>
                  <th className="px-3 py-2.5 text-left">details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {pageRows.map((rc) => (
                  <tr key={rc.case_id} className="hover:bg-violet-50/40">
                    <td className="px-3 py-2.5"><StatusBadge status="REQUIRES_REVIEW" text={rc.case_type} /></td>
                    <td className="px-3 py-2.5 font-mono text-blue-700">{rc.scholarship_id || 'GLOBAL'}</td>
                    <td className="px-3 py-2.5 font-mono font-semibold">{rc.root_message_id}</td>
                    <td className="px-3 py-2.5 font-mono">{rc.affected_message_ids.join(', ')}</td>
                    <td className="px-3 py-2.5 text-slate-700">{rc.details}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {section === 'invalid_chains' && (
            <table className="w-full text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                <tr>
                  <th className="px-3 py-2.5 text-left">message_id</th>
                  <th className="px-3 py-2.5 text-left">scholarship_id</th>
                  <th className="px-3 py-2.5 text-left">parent_message_id</th>
                  <th className="px-3 py-2.5 text-left">status</th>
                  <th className="px-3 py-2.5 text-left">structural_reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {pageRows.map((m) => (
                  <tr key={m.message_id} className="hover:bg-violet-50/40">
                    <td className="px-3 py-2.5 font-mono font-semibold">{m.message_id}</td>
                    <td className="px-3 py-2.5 font-mono text-blue-700">{m.scholarship_id}</td>
                    <td className="px-3 py-2.5 font-mono">{m.parent_message_id || 'NULL'}</td>
                    <td className="px-3 py-2.5"><StatusBadge status="REQUIRES_REVIEW" text={t.status.REQUIRES_REVIEW} /></td>
                    <td className="px-3 py-2.5 text-violet-900">{m.structural_reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {(section === 'active_notes' || section === 'withdrawn_notes') && (
            <table className="w-full text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                <tr>
                  <th className="px-3 py-2.5 text-left">note_id</th>
                  <th className="px-3 py-2.5 text-left">scholarship_id</th>
                  <th className="px-3 py-2.5 text-left">category / field</th>
                  <th className="px-3 py-2.5 text-left">originating_edit_id</th>
                  <th className="px-3 py-2.5 text-left">affected_message_ids</th>
                  <th className="px-3 py-2.5 text-left">{section === 'withdrawn_notes' ? 'withdrawal_reason' : 'note_text'}</th>
                  {section === 'active_notes' && <th className="px-3 py-2.5 text-right">Action</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {pageRows.map((n) => (
                  <tr key={n.note_id} className="hover:bg-slate-50">
                    <td className="px-3 py-2.5 font-mono font-bold">#{n.note_id}</td>
                    <td className="px-3 py-2.5 font-mono text-blue-700">{n.scholarship_id}</td>
                    <td className="px-3 py-2.5 space-y-1">
                      <StatusBadge status={n.note_category} text={t.status[n.note_category]} />
                      <div className="font-semibold uppercase text-[10px] text-slate-600">{n.field_name} (v{n.created_office_version}{n.withdrawn_office_version ? `→v${n.withdrawn_office_version}` : ''})</div>
                    </td>
                    <td className="px-3 py-2.5 font-mono">{n.originating_edit_id}</td>
                    <td className="px-3 py-2.5 font-mono">{n.affected_message_ids.join(', ')}</td>
                    <td className="px-3 py-2.5 text-slate-700">{section === 'withdrawn_notes' ? (n.withdrawal_reason || '—') : n.note_text}</td>
                    {section === 'active_notes' && (
                      <td className="px-3 py-2.5 text-right whitespace-nowrap">
                        <button
                          onClick={() => onExplainDispute(n.scholarship_id, n.group_key)}
                          className="rounded-md bg-blue-700 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-blue-800"
                        >
                          {t.buttons.whyDisputed}
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {totalPages > 1 && (
        <div className="flex items-center justify-between text-xs text-slate-600">
          <span>
            {t.pageOf} {safePage} / {totalPages}
          </span>
          <div className="flex gap-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={safePage <= 1}
              className="rounded border border-slate-300 bg-white px-3 py-1 disabled:opacity-40"
            >
              {t.prevPage}
            </button>
            <button
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={safePage >= totalPages}
              className="rounded border border-slate-300 bg-white px-3 py-1 disabled:opacity-40"
            >
              {t.nextPage}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
