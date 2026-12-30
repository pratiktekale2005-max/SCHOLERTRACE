import React, { useMemo, useState } from 'react';
import {
  Background,
  Controls,
  Handle,
  Position,
  ReactFlow,
} from '@xyflow/react';
import StatusBadge from './StatusBadge.jsx';

function borderForNode(node) {
  if (node.structural_status !== 'VALID') return 'border-violet-500 bg-violet-50';
  const statuses = [node.fields?.fee?.evaluation_status, node.fields?.deadline?.evaluation_status];
  if (statuses.includes('INCORRECT')) return 'border-red-400 bg-white';
  if (statuses.includes('UNKNOWN')) return 'border-amber-400 bg-white';
  return 'border-green-400 bg-white';
}

function MessageNode({ data }) {
  const n = data.raw;
  const fee = n.fields?.fee || {};
  const dl = n.fields?.deadline || {};
  return (
    <div className={`w-56 rounded-lg border-2 p-2.5 shadow-sm text-left ${borderForNode(n)}`}>
      <Handle type="target" position={Position.Top} className="!bg-slate-400" />
      <div className="flex items-center justify-between gap-1 mb-1.5">
        <span className="font-bold text-xs text-slate-900 truncate">{n.message_id}</span>
        {n.is_root && (
          <span className="rounded bg-blue-700 px-1.5 py-0.5 text-[10px] font-semibold text-white">ROOT</span>
        )}
        {n.structural_status !== 'VALID' && (
          <span className="rounded bg-violet-700 px-1.5 py-0.5 text-[10px] font-semibold text-white">REVIEW</span>
        )}
      </div>
      {n.structural_status !== 'VALID' ? (
        <p className="text-[11px] text-violet-900 line-clamp-2">{n.structural_reason || 'Isolated chain'}</p>
      ) : (
        <div className="space-y-1 text-[11px]">
          <div className="flex items-center justify-between gap-1">
            <span className="text-slate-600 truncate">
              Fee: <strong className="text-slate-900">{fee.effective_value ?? '—'}</strong>
              {fee.is_explicit_edit_here ? ` (${fee.edit_operation_here})` : ''}
            </span>
            <StatusBadge status={fee.evaluation_status} text={fee.evaluation_status === 'CORRECT' ? 'OK' : fee.evaluation_status === 'INCORRECT' ? 'Wrong' : fee.evaluation_status === 'UNKNOWN' ? 'Unk' : 'Rev'} />
          </div>
          <div className="flex items-center justify-between gap-1">
            <span className="text-slate-600 truncate">
              DL: <strong className="text-slate-900">{dl.effective_value ?? '—'}</strong>
              {dl.is_explicit_edit_here ? ` (${dl.edit_operation_here})` : ''}
            </span>
            <StatusBadge status={dl.evaluation_status} text={dl.evaluation_status === 'CORRECT' ? 'OK' : dl.evaluation_status === 'INCORRECT' ? 'Wrong' : dl.evaluation_status === 'UNKNOWN' ? 'Unk' : 'Rev'} />
          </div>
        </div>
      )}
      <Handle type="source" position={Position.Bottom} className="!bg-slate-400" />
    </div>
  );
}

const nodeTypes = { messageNode: MessageNode };

function layoutNodes(rawNodes, rawEdges) {
  const validNodes = rawNodes.filter((n) => n.structural_status === 'VALID');
  const invalidNodes = rawNodes.filter((n) => n.structural_status !== 'VALID');
  const validSet = new Set(validNodes.map((n) => n.message_id));

  const children = {};
  for (const e of rawEdges) {
    if (validSet.has(e.source) && validSet.has(e.target)) {
      if (!children[e.source]) children[e.source] = [];
      children[e.source].push(e.target);
    }
  }
  Object.values(children).forEach((arr) => arr.sort());

  const roots = validNodes.filter((n) => n.is_root || !validSet.has(n.parent_message_id)).sort((a, b) => a.message_id.localeCompare(b.message_id));
  const depthMap = {};
  const byLevel = {};
  const visited = new Set();
  const queue = roots.map((r) => ({ id: r.message_id, depth: 0 }));

  while (queue.length > 0) {
    const { id, depth } = queue.shift();
    if (visited.has(id)) continue;
    visited.add(id);
    depthMap[id] = depth;
    if (!byLevel[depth]) byLevel[depth] = [];
    byLevel[depth].push(id);
    for (const c of children[id] || []) {
      if (!visited.has(c)) queue.push({ id: c, depth: depth + 1 });
    }
  }

  const nodeById = Object.fromEntries(rawNodes.map((n) => [n.message_id, n]));
  const positioned = [];

  Object.keys(byLevel)
    .map(Number)
    .sort((a, b) => a - b)
    .forEach((depth) => {
      const ids = byLevel[depth];
      ids.forEach((id, idx) => {
        positioned.push({
          id,
          type: 'messageNode',
          position: { x: idx * 260, y: depth * 150 },
          data: { raw: nodeById[id] },
        });
      });
    });

  // Place isolated/broken/circular nodes in a separate column to the right
  const maxWidth = Object.values(byLevel).reduce((m, arr) => Math.max(m, arr.length), 1);
  const isolatedBaseX = Math.max(maxWidth, 2) * 260 + 80;
  invalidNodes
    .sort((a, b) => a.message_id.localeCompare(b.message_id))
    .forEach((n, idx) => {
      positioned.push({
        id: n.message_id,
        type: 'messageNode',
        position: { x: isolatedBaseX + (idx % 2) * 260, y: Math.floor(idx / 2) * 140 },
        data: { raw: n },
      });
    });

  const rfEdges = rawEdges.map((e, i) => ({
    id: `e-${e.source}-${e.target}-${i}`,
    source: e.source,
    target: e.target,
    animated: e.edge_status !== 'VALID',
    style: {
      stroke: e.edge_status === 'VALID' ? '#64748b' : '#7c3aed',
      strokeWidth: e.edge_status === 'VALID' ? 1.5 : 2,
      strokeDasharray: e.edge_status === 'VALID' ? undefined : '5,4',
    },
  }));

  return { positioned, rfEdges };
}

export default function TreeScreen({ treeData, loading, error }) {
  const [selectedId, setSelectedId] = useState(null);

  const { positioned, rfEdges } = useMemo(() => {
    if (!treeData?.nodes) return { positioned: [], rfEdges: [] };
    return layoutNodes(treeData.nodes, treeData.edges || []);
  }, [treeData]);

  const selectedNode = useMemo(() => {
    if (!treeData?.nodes || !selectedId) return null;
    return treeData.nodes.find((n) => n.message_id === selectedId) || null;
  }, [treeData, selectedId]);

  if (loading) return <div className="p-6 text-sm text-slate-600">Loading forwarding tree...</div>;
  if (error) return <div className="p-6 text-sm text-red-700">{error}</div>;
  if (!treeData) return <div className="p-6 text-sm text-slate-600">Select a scholarship to inspect its forwarding tree.</div>;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm">
        <div>
          <span className="font-semibold text-slate-900">{treeData.scholarship_id}</span>
          <span className="mx-2 text-slate-400">|</span>
          <span className="text-slate-700">
            Office v{treeData.office_record.version}: Fee <strong>{treeData.office_record.official_fee}</strong>, Deadline{' '}
            <strong>{treeData.office_record.official_deadline}</strong>
          </span>
        </div>
        <div className="flex flex-wrap gap-2">
          <StatusBadge status="CORRECT" />
          <StatusBadge status="INCORRECT" />
          <StatusBadge status="UNKNOWN" />
          <StatusBadge status="REQUIRES_REVIEW" />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 h-[540px] rounded-lg border border-slate-200 bg-slate-50 overflow-hidden">
          <ReactFlow
            key={treeData.scholarship_id}
            nodes={positioned}
            edges={rfEdges}
            nodeTypes={nodeTypes}
            onNodeClick={(_, node) => setSelectedId(node.id)}
            fitView
          >
            <Background color="#cbd5e1" gap={18} />
            <Controls />
          </ReactFlow>
        </div>

        <div className="space-y-4">
          <div className="rounded-lg border border-slate-200 bg-white p-4">
            <h3 className="text-sm font-bold text-slate-900 mb-2">Node Inspector</h3>
            {!selectedNode ? (
              <p className="text-xs text-slate-500">Click any message node in the graph to inspect effective values, inheritance, and originating edit attribution.</p>
            ) : (
              <div className="space-y-3 text-xs">
                <div className="grid grid-cols-2 gap-1 border-b border-slate-100 pb-2">
                  <span className="text-slate-500">Message ID</span>
                  <span className="font-semibold text-slate-900">{selectedNode.message_id}</span>
                  <span className="text-slate-500">Parent ID</span>
                  <span className="font-medium text-slate-800">{selectedNode.parent_message_id || 'None (Root)'}</span>
                  <span className="text-slate-500">Structure</span>
                  <span><StatusBadge status={selectedNode.structural_status} /></span>
                </div>
                {selectedNode.structural_reason && (
                  <p className="rounded border border-violet-200 bg-violet-50 p-2 text-violet-900">{selectedNode.structural_reason}</p>
                )}
                {['fee', 'deadline'].map((fname) => {
                  const f = selectedNode.fields?.[fname];
                  if (!f) return null;
                  return (
                    <div key={fname} className="rounded border border-slate-200 bg-slate-50 p-2.5 space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="font-bold uppercase tracking-wide text-slate-700">{fname}</span>
                        <StatusBadge status={f.evaluation_status} />
                      </div>
                      <div>Effective: <strong>{f.effective_value ?? 'UNKNOWN / N/A'}</strong></div>
                      <div>Knowledge: <span className="font-medium">{f.knowledge_status}</span></div>
                      <div>Source: {f.is_explicit_edit_here ? `Explicit ${f.edit_operation_here} here` : 'Inherited (omitted)'}</div>
                      <div>Origin Edit: <code className="rounded bg-white px-1 border border-slate-200">{f.originating_edit_id || '—'}</code></div>
                      <div>Last Changed By: <strong>{f.last_changing_message_id || '—'}</strong></div>
                      <p className="text-slate-600 pt-1">{f.explanation}</p>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-4">
            <h3 className="text-sm font-bold text-slate-900 mb-2">
              Isolated Review Cases ({treeData.review_cases?.length || 0})
            </h3>
            {(!treeData.review_cases || treeData.review_cases.length === 0) ? (
              <p className="text-xs text-slate-500">No broken, circular, or quarantined chains in this scholarship.</p>
            ) : (
              <ul className="space-y-2 max-h-56 overflow-y-auto text-xs">
                {treeData.review_cases.map((rc) => (
                  <li key={rc.case_id} className="rounded border border-violet-200 bg-violet-50 p-2">
                    <div className="font-semibold text-violet-900">{rc.case_type} — {rc.root_message_id}</div>
                    <div className="text-violet-800 mt-0.5">{rc.details}</div>
                    <div className="text-violet-700 mt-1">IDs: {(rc.affected_message_ids || []).join(', ')}</div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
