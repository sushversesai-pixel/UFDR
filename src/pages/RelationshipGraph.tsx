import React, { useState, useEffect, useRef } from 'react';
import { Card } from '../components/ui/Card';
import ForceGraph2D from 'react-force-graph-2d';
import { api } from '../api';

const RelationshipGraph = () => {
  const [cases, setCases] = useState<any[]>([]);
  const [caseId, setCaseId] = useState('');
  const [graph, setGraph] = useState<any>({ nodes: [], links: [] });
  const [loading, setLoading] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const [dims, setDims] = useState({ width: 800, height: 500 });

  useEffect(() => { api.cases.list().then(c => { setCases(c); if (c.length) setCaseId(c[0].case_id); }); }, []);
  useEffect(() => {
    if (!caseId) return;
    setLoading(true);
    api.graph(caseId).then(setGraph).finally(() => setLoading(false));
  }, [caseId]);
  useEffect(() => {
    const update = () => { if (containerRef.current) setDims({ width: containerRef.current.clientWidth, height: 500 }); };
    update(); window.addEventListener('resize', update);
    return () => window.removeEventListener('resize', update);
  }, []);

  return (
    <div style={{ padding: '1rem' }}>
      <h2>Relationship Graph</h2>
      <div style={{ marginBottom: '1rem' }}>
        <select className="ui-select" value={caseId} onChange={e => setCaseId(e.target.value)}>
          {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
        </select>
        <span style={{ marginLeft: '1rem', color: 'var(--text-secondary)' }}>{graph?.stats?.node_count} nodes • {graph?.stats?.edge_count} edges</span>
      </div>
      {loading ? <p>Loading...</p> : (
        <Card>
          <div ref={containerRef} style={{ height: 500, overflow: 'hidden' }}>
            <ForceGraph2D width={dims.width} height={dims.height} graphData={graph}
              nodeLabel={(n: any) => `${n.name} (${n.type}) centrality:${n.centrality}`}
              nodeColor={(n: any) => n.type === 'contact' ? '#3b82f6' : n.type === 'person' ? '#8b5cf6' : n.type === 'location' ? '#ef4444' : '#10b981'}
              linkColor={() => 'rgba(255,255,255,0.2)'}
              linkWidth={(l: any) => Math.max(1, l.value)}
              backgroundColor="transparent" />
          </div>
        </Card>
      )}
    </div>
  );
};

export default RelationshipGraph;
