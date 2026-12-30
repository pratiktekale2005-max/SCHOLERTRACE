import React from 'react';
import { getEvidenceReportUrl } from '../api.js';

export default function EvidenceReportModal({ report, loading, error, onClose, t, StatusBadge }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 print-only-area" role="dialog" aria-modal="true">
      <div className="w-full max-w-4xl max-h-[90vh] flex flex-col rounded-xl border border-slate-200 bg-white shadow-xl overflow-hidden print-only-area">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-slate-50 px-5 py-3.5 no-print">
          <div>
            <h2 className="text-base font-bold text-slate-900">{t.report.title}</h2>
            {report && <div className="text-xs text-slate-600 font-mono">{report.scholarship_id} — {report.generated_at}</div>}
          </div>
          <div className="flex flex-wrap gap-2">
            {report && (
              <>
                <a
                  href={getEvidenceReportUrl(report.scholarship_id, 'json')}
                  className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-100"
                >
                  {t.buttons.exportJson}
                </a>
                <a
                  href={getEvidenceReportUrl(report.scholarship_id, 'csv')}
                  className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-100"
                >
                  {t.buttons.exportCsv}
                </a>
                <button
                  onClick={() => window.print()}
                  className="rounded-md bg-blue-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-800"
                >
                  {t.buttons.printReport}
                </button>
              </>
            )}
            <button
              onClick={onClose}
              className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
            >
              {t.close}
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-6 space-y-5 text-xs print-only-area">
          {loading && <div className="p-6 text-center text-slate-500 text-sm">{t.loading}</div>}
          {error && <div className="rounded border border-red-200 bg-red-50 p-3 text-red-800 text-sm">{error}</div>}
          {report && !loading && (
            <>
              <div className="border-b border-slate-200 pb-3">
                <div className="text-lg font-extrabold text-blue-800">{report.project_name} — {t.report.title}</div>
                <div className="text-slate-700 font-medium">{report.event}</div>
                <div className="mt-2 rounded border border-amber-200 bg-amber-50 px-3 py-2 text-amber-900 font-medium">
                  {t.report.disclaimer}
                </div>
              </div>

              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <div className="rounded border border-slate-200 bg-slate-50 p-2.5">
                  <div className="text-slate-500">scholarship_id</div>
                  <div className="font-bold font-mono text-slate-900">{report.scholarship_id}</div>
                </div>
                <div className="rounded border border-slate-200 bg-slate-50 p-2.5">
                  <div className="text-slate-500">official_fee (v{report.active_official_record.version})</div>
                  <div className="font-bold text-slate-900">{report.active_official_record.official_fee}</div>
                </div>
                <div className="rounded border border-slate-200 bg-slate-50 p-2.5">
                  <div className="text-slate-500">official_deadline</div>
                  <div className="font-bold text-slate-900">{report.active_official_record.official_deadline}</div>
                </div>
                <div className="rounded border border-slate-200 bg-slate-50 p-2.5">
                  <div className="text-slate-500">Messages (Valid / Invalid)</div>
                  <div className="font-bold text-slate-900">
                    {report.message_summary.total_messages} ({report.message_summary.valid_messages} / {report.message_summary.invalid_chain_messages})
                  </div>
                </div>
              </div>

              <section>
                <h3 className="font-bold text-slate-900 mb-1.5">Incorrect Disputes ({report.incorrect_disputes.length})</h3>
                {report.incorrect_disputes.length === 0 ? (
                  <p className="text-slate-500">{t.noData}</p>
                ) : (
                  <table className="w-full border border-slate-200">
                    <thead className="bg-slate-50 border-b border-slate-200">
                      <tr>
                        <th className="p-2 text-left">field</th>
                        <th className="p-2 text-left">originating_edit_id</th>
                        <th className="p-2 text-left">official</th>
                        <th className="p-2 text-left">effective</th>
                        <th className="p-2 text-left">affected_message_ids</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {report.incorrect_disputes.map((d) => (
                        <tr key={d.group_key}>
                          <td className="p-2 font-semibold">{d.field_name}</td>
                          <td className="p-2 font-mono">{d.originating_edit_id}</td>
                          <td className="p-2">{d.official_value}</td>
                          <td className="p-2">{d.effective_value}</td>
                          <td className="p-2 font-mono">{d.affected_message_ids.join(', ')}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </section>

              <section>
                <h3 className="font-bold text-slate-900 mb-1.5">Unknown Clarifications ({report.unknown_clarifications.length})</h3>
                {report.unknown_clarifications.length === 0 ? (
                  <p className="text-slate-500">{t.noData}</p>
                ) : (
                  <table className="w-full border border-slate-200">
                    <thead className="bg-slate-50 border-b border-slate-200">
                      <tr>
                        <th className="p-2 text-left">field</th>
                        <th className="p-2 text-left">originating_edit_id</th>
                        <th className="p-2 text-left">official</th>
                        <th className="p-2 text-left">affected_message_ids</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {report.unknown_clarifications.map((u) => (
                        <tr key={u.group_key}>
                          <td className="p-2 font-semibold">{u.field_name}</td>
                          <td className="p-2 font-mono">{u.originating_edit_id}</td>
                          <td className="p-2">{u.official_value}</td>
                          <td className="p-2 font-mono">{u.affected_message_ids.join(', ')}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </section>

              <section>
                <h3 className="font-bold text-slate-900 mb-1.5">
                  Active Notes ({report.active_correction_notes.length}) / Withdrawn Notes ({report.withdrawn_correction_notes.length})
                </h3>
                <ul className="space-y-1.5">
                  {[...report.active_correction_notes, ...report.withdrawn_correction_notes].map((n) => (
                    <li key={n.note_id} className="rounded border border-slate-200 p-2 space-y-0.5">
                      <div className="flex items-center gap-2">
                        <StatusBadge status={n.status} text={t.status[n.status]} />
                        <StatusBadge status={n.note_category} text={t.status[n.note_category]} />
                        <code className="font-mono">#{n.note_id} • {n.originating_edit_id}</code>
                      </div>
                      <div>{n.note_text}</div>
                      {n.withdrawal_reason && <div className="text-slate-600"><strong>Withdrawal:</strong> {n.withdrawal_reason}</div>}
                    </li>
                  ))}
                </ul>
              </section>

              <section>
                <h3 className="font-bold text-slate-900 mb-1.5">Office Version History ({report.office_update_history.length})</h3>
                <table className="w-full border border-slate-200">
                  <thead className="bg-slate-50 border-b border-slate-200">
                    <tr>
                      <th className="p-2 text-left">version</th>
                      <th className="p-2 text-left">official_fee</th>
                      <th className="p-2 text-left">official_deadline</th>
                      <th className="p-2 text-left">status</th>
                      <th className="p-2 text-left">change_reason</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {report.office_update_history.map((v) => (
                      <tr key={v.version}>
                        <td className="p-2 font-mono">v{v.version}</td>
                        <td className="p-2">{v.official_fee}</td>
                        <td className="p-2">{v.official_deadline}</td>
                        <td className="p-2">{v.is_active ? 'ACTIVE' : 'SUPERSEDED'}</td>
                        <td className="p-2">{v.change_reason || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>

              <section>
                <h3 className="font-bold text-slate-900 mb-1.5">Audit Events ({report.audit_events.length})</h3>
                <ul className="space-y-1 max-h-48 overflow-y-auto border border-slate-200 rounded p-2">
                  {report.audit_events.map((a) => (
                    <li key={a.audit_id} className="flex justify-between gap-2 border-b border-slate-100 pb-1 last:border-b-0">
                      <span><strong>{a.event_type}</strong> — {a.reason}</span>
                      <span className="font-mono text-slate-500 shrink-0">{a.created_at}</span>
                    </li>
                  ))}
                </ul>
              </section>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
