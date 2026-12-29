import React, { useState } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { PlayCircle, CheckCircle } from 'lucide-react';
import { api } from '../api';

const GuidedDemo = () => {
  const [caseId, setCaseId] = useState('');
  const [log, setLog] = useState<string[]>([]);
  const [running, setRunning] = useState(false);

  const step = (msg: string) => setLog(prev => [...prev, msg]);

  const run = async () => {
    setRunning(true); setLog([]);
    try {
      step('1. Generating synthetic investigation case...');
      const g = await api.demo.generate('small', 42);
      setCaseId(g.case_id);
      step(`   Created case ${g.case_id} with ${g.records} records.`);

      step('2. Verifying evidence integrity...');
      const evs = await api.evidence.list(g.case_id);
      if (evs.length === 0) {
        step('   No evidence files found.');
      } else {
        const v = await api.evidence.verify(g.case_id, evs[0].id);
        step(`   Integrity ${v.intact ? 'INTACT' : 'BROKEN'} (SHA-256 ${v.stored_hash.slice(0,12)}...)`);
      }

      step('3. Performing natural language search...');
      const s = await api.search(g.case_id, { q: 'financial transfer', limit: '5' });
      step(`   Found ${s.total} matching records (mode: ${s.ai_mode}).`);

      step('4. Inspecting cited evidence...');
      step(`   Top record: ${s.results[0]?.content?.slice(0,60) || 'none'}`);

      step('5. Exploring timeline...');
      const t = await api.timeline(g.case_id);
      step(`   ${t.total} timeline events.`);

      step('6. Reviewing entity relationships...');
      const gr = await api.graph(g.case_id);
      step(`   ${gr.stats.node_count} nodes, ${gr.stats.edge_count} edges.`);

      step('7. Asking the evidence-grounded assistant...');
      const ans = await api.assistant.ask(g.case_id, 'Show messages about financial transfers');
      step(`   Assistant mode: ${ans.mode}, ${ans.citations.length} citation(s), insufficient_evidence=${ans.insufficient_evidence}.`);

      step('8. Investigating an anomaly...');
      await api.anomalies.detect(g.case_id);
      const an = await api.anomalies.list(g.case_id);
      step(`   ${an.length} anomalies detected.`);

      step('9. Reviewing custody trail...');
      const audit = await api.audit.case(g.case_id);
      step(`   ${audit.length} custody events.`);

      step('10. Generating forensic report...');
      const rep = await api.reports.create({ case_id: g.case_id, report_type: 'investigation', format: 'pdf' });
      step(`   Report generated: ${rep.filename}`);

      step('11. Demo complete. All analysis performed by the backend.');
    } catch (e: any) {
      step(`ERROR: ${e.message}`);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div style={{ padding: '1rem' }}>
      <h2>Guided Demonstration</h2>
      <p style={{ color: 'var(--text-secondary)' }}>Runs a full investigation workflow on a synthetic case using the real backend.</p>
      <button className="btn-primary" onClick={run} disabled={running} style={{ marginBottom: '1rem' }}>
        <PlayCircle size={18} /> {running ? 'Running...' : 'Start Guided Demo'}
      </button>
      {caseId && <p>Case: <strong>{caseId}</strong></p>}
      <Card>
        <div style={{ fontFamily: 'monospace', fontSize: '0.85rem', whiteSpace: 'pre-wrap' }}>
          {log.map((l, i) => <div key={i}>{l}</div>)}
          {log.length === 0 && <div style={{ color: 'var(--text-tertiary)' }}>Click start to begin.</div>}
        </div>
      </Card>
      {log.some(l => l.startsWith('11.')) && <div style={{ marginTop: '1rem' }}><Badge variant="success"><CheckCircle size={14} /> Demo complete</Badge></div>}
    </div>
  );
};

export default GuidedDemo;
