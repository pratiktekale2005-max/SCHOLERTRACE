import React from 'react';

export default function ExplainDisputeModal({ data, loading, error, onClose, t, StatusBadge }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 no-print" role="dialog" aria-modal="true">
      <div className="w-full max-w-3xl max-h-[88vh] flex flex-col rounded-xl border border-slate-200 bg-white shadow-xl overflow-hidden">
        <div className="flex items-center justify-between gap-3 border-b border-slate-200 bg-slate-50 px-5 py-3.5">
          <div>
            <h2 className="text-base font-bold text-slate-900">{t.explain.title}</h2>
            {data && (
              <div className="text-xs text-slate-600 mt-0.5">
                <code>{data.scholarship_id}</code> • <strong>{data.field_name}</strong> • <code>{data.originating_edit_id}</code>
              </div>
            )}
          </div>
          <button
            onClick={onClose}
            className="rounded-md border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            {t.close}
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4 text-sm">
          {loading && <div className="p-6 text-center text-slate-500">{t.loading}</div>}
          {error && <div className="rounded border border-red-200 bg-red-50 p-3 text-red-800">{error}</div>}
          {data && !loading && (
            <>
              <div
                className={`rounded-lg border p-3.5 text-xs ${
                  data.status === 'UNKNOWN'
                    ? 'border-amber-200 bg-amber-50 text-amber-900'
                    : 'border-red-200 bg-red-50 text-red-900'
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <StatusBadge status={data.status} text={t.status[data.status]} />
                  <span className="font-mono text-[11px]">Office v{data.office_version}</span>
                </div>
                <p className="font-medium mt-1">{data.explanation}</p>
                <p className="mt-1 opacity-80">
                  {data.status === 'UNKNOWN' ? t.explain.unknownNote : t.explain.incorrectNote}
                </p>
              </div>

              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                <div className="rounded border border-slate-200 bg-slate-50 p-2.5">
                  <div className="text-slate-500">scholarship_id</div>
                  <div className="font-bold font-mono text-slate-900 mt-0.5">{data.scholarship_id}</div>
                </div>
                <div className="rounded border border-slate-200 bg-slate-50 p-2.5">
                  <div className="text-slate-500">official_value (v{data.office_version})</div>
                  <div className="font-bold text-slate-900 mt-0.5">{data.official_value}</div>
                </div>
                <div className="rounded border border-slate-200 bg-slate-50 p-2.5">
                  <div className="text-slate-500">effective_value</div>
                  <div className="font-bold text-slate-900 mt-0.5">{data.effective_value ?? 'UNKNOWN'}</div>
                </div>
                <div className="rounded border border-slate-200 bg-slate-50 p-2.5">
                  <div className="text-slate-500">originating_message_id</div>
                  <div className="font-bold font-mono text-slate-900 mt-0.5">{data.originating_message_id}</div>
                </div>
              </div>

              <div>
                <h3 className="text-xs font-bold uppercase tracking-wide text-slate-600 mb-2">{t.explain.pathTitle}</h3>
                <div className="flex flex-wrap items-center gap-1.5">
                  {data.parent_child_path.map((step, idx) => (
                    <React.Fragment key={step.message_id}>
                      {idx > 0 && <span className="text-slate-400 font-bold">→</span>}
                      <div
                        className={`rounded-md border px-2.5 py-1.5 text-xs ${
                          step.is_origin
                            ? data.status === 'UNKNOWN'
                              ? 'border-amber-400 bg-amber-100 text-amber-950 font-semibold'
                              : 'border-red-400 bg-red-100 text-red-950 font-semibold'
                            : 'border-slate-200 bg-slate-50 text-slate-800'
                        }`}
                      >
                        <div className="font-mono">{step.message_id}{step.is_root ? ' (ROOT)' : ''}</div>
                        <div className="text-[10px] opacity-80">
                          {step.operation}
                          {step.value !== null && step.value !== undefined ? `: ${step.value}` : ''}
                        </div>
                      </div>
                    </React.Fragment>
                  ))}
                </div>
              </div>

              <div>
                <div className="text-xs font-bold uppercase tracking-wide text-slate-600 mb-1.5">
                  affected_message_ids ({data.affected_message_ids.length})
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {data.affected_message_ids.map((mid) => (
                    <span key={mid} className="rounded bg-slate-100 border border-slate-200 px-2 py-0.5 font-mono text-xs text-slate-800">
                      {mid}
                    </span>
                  ))}
                </div>
              </div>

              <div>
                <h3 className="text-xs font-bold uppercase tracking-wide text-slate-600 mb-2">{t.explain.timelineTitle}</h3>
                <ol className="space-y-2 border-l-2 border-blue-200 pl-4">
                  {data.timeline.map((item, idx) => (
                    <li key={idx} className="relative text-xs">
                      <span className="absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full bg-blue-700" />
                      <div className="font-semibold text-slate-900">
                        {item.step_type}
                        {item.edit_id ? <code className="ml-2 text-[10px] rounded bg-slate-100 px-1 border border-slate-200">{item.edit_id}</code> : null}
                      </div>
                      <p className="text-slate-700 mt-0.5">{item.detail}</p>
                    </li>
                  ))}
                </ol>
              </div>

              {data.associated_note && (
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-slate-900">{t.explain.associatedNote} #{data.associated_note.note_id}</span>
                    <div className="flex gap-1.5">
                      <StatusBadge status={data.associated_note.note_category} text={t.status[data.associated_note.note_category]} />
                      <StatusBadge status={data.associated_note.status} text={t.status[data.associated_note.status]} />
                    </div>
                  </div>
                  <p className="text-slate-800">{data.associated_note.note_text}</p>
                  {data.associated_note.withdrawal_reason && (
                    <p className="text-slate-600"><strong>Withdrawal:</strong> {data.associated_note.withdrawal_reason}</p>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
