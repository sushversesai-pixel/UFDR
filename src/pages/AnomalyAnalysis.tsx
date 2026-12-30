import React, { useState, useEffect } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { api } from '../api';

const AnomalyAnalysis = () => {
  const [cases, setCases] = useState<any[]>([]);
  const [caseId, setCaseId] = useState('');
  const [anomalies, setAnomalies] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  const load = async (cid: string) => {
    if (!cid) return;
    setLoading(true);
    const a = await api.anomalies.list(cid);
    setAnomalies(a);
    setLoading(false);
  };
  useEffect(() => { api.cases.list().then(c => { setCases(c); if (c.length) { setCaseId(c[0].case_id); load(c[0].case_id); } }); }, []);

  const detect = async () => { if (!caseId) return; await api.anomalies.detect(caseId); load(caseId); };
  const review = async (id: number, status: string) => { await api.anomalies.review(caseId, id, status); load(caseId); };

  return (
    <div style={{ padding: '1rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
        <h2>Anomaly Analysis</h2>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <select className="ui-select" value={caseId} onChange={e => { setCaseId(e.target.value); load(e.target.value); }}>
            {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
          </select>
          <button className="btn-primary" onClick={detect}>Run Detection</button>
        </div>
      </div>
      {loading ? <p>Loading...</p> : (
        <div style={{ display: 'grid', gap: '0.75rem' }}>
          {anomalies.length === 0 && <p style={{ color: 'var(--text-secondary)' }}>No anomalies. Run detection.</p>}
          {anomalies.map(a => (
            <Card key={a.id}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <div style={{ flex: 1 }}>
                  <Badge variant="warning">{a.anomaly_type}</Badge> <span style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>score {a.score?.toFixed(3)} • {a.method}</span>
                  <p style={{ margin: '0.25rem 0' }}>{a.explanation}</p>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Observed: {a.observed_value} • Baseline: {a.baseline}</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>Limitations: {a.limitations}</div>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                  <Badge variant={a.review_status === 'confirmed' ? 'success' : a.review_status === 'dismissed' ? 'danger' : 'info'}>{a.review_status}</Badge>
                  <button className="btn-outline" onClick={() => review(a.id, 'confirmed')}>Confirm</button>
                  <button className="btn-outline" onClick={() => review(a.id, 'dismissed')}>Dismiss</button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export default AnomalyAnalysis;
