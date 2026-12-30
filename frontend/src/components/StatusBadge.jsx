import React from 'react';

const STYLES = {
  CORRECT: { bg: 'bg-green-100', text: 'text-green-800', border: 'border-green-200', icon: '✓', label: 'Correct' },
  INCORRECT: { bg: 'bg-red-100', text: 'text-red-800', border: 'border-red-200', icon: '✕', label: 'Incorrect' },
  UNKNOWN: { bg: 'bg-amber-100', text: 'text-amber-800', border: 'border-amber-200', icon: '?', label: 'Unknown' },
  REQUIRES_REVIEW: { bg: 'bg-violet-100', text: 'text-violet-800', border: 'border-violet-200', icon: '⚠', label: 'Review' },
  VALID: { bg: 'bg-green-50', text: 'text-green-700', border: 'border-green-200', icon: '✓', label: 'Valid' },
  ACTIVE: { bg: 'bg-blue-100', text: 'text-blue-800', border: 'border-blue-200', icon: '●', label: 'Active' },
  WITHDRAWN: { bg: 'bg-slate-200', text: 'text-slate-700', border: 'border-slate-300', icon: '↩', label: 'Withdrawn' },
  INCORRECT_CORRECTION: { bg: 'bg-red-50', text: 'text-red-800', border: 'border-red-200', icon: '✕', label: 'Correction' },
  UNKNOWN_CLARIFICATION: { bg: 'bg-amber-50', text: 'text-amber-800', border: 'border-amber-200', icon: '?', label: 'Unknown Clarification' },
};

export default function StatusBadge({ status, text }) {
  const s = STYLES[status] || { bg: 'bg-slate-100', text: 'text-slate-700', border: 'border-slate-200', icon: '•', label: status };
  return (
    <span className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-semibold whitespace-nowrap ${s.bg} ${s.text} ${s.border}`}>
      <span aria-hidden="true">{s.icon}</span>
      <span>{text || s.label}</span>
    </span>
  );
}
