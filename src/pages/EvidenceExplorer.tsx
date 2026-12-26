import React, { useState, useEffect } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { api } from '../api';

const EvidenceExplorer = () => {
  const [cases, setCases] = useState<any[]>([]);
  const [caseId, setCaseId] = useState('');
  const [records, setRecords] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [type, setType] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => { api.cases.list().then(c => { setCases(c); if (c.length) setCaseId(c[0].case_id); }); }, []);
  useEffect(() => {
    if (!caseId) return;
    setLoading(true);
    const params: any = { limit: '100' };
    if (type) params.record_type = type;
    api.evidence.records(caseId, params).then(d => { setRecords(d.records); setTotal(d.total); }).finally(() => setLoading(false));
  }, [caseId, type]);

  return (
    <div style={{ padding: '1rem' }}>
      <h2>Evidence Explorer</h2>
      <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1rem' }}>
        <select className="ui-select" value={caseId} onChange={e => setCaseId(e.target.value)}>
          {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
        </select>
        <select className="ui-select" value={type} onChange={e => setType(e.target.value)}>
          <option value="">All types</option>
          <option value="message">Message</option><option value="call">Call</option>
          <option value="location">Location</option><option value="contact">Contact</option>
          <option value="event">Event</option>
        </select>
      </div>
      <p style={{ color: 'var(--text-secondary)' }}>{total} records</p>
      {loading ? <p>Loading...</p> : (
        <div style={{ display: 'grid', gap: '0.5rem' }}>
          {records.map(r => (
            <Card key={r.id}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <div>
                  <Badge variant="info">{r.record_type}</Badge> <span style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>{r.timestamp_utc || 'no timestamp'} • {r.source}</span>
                  <p style={{ margin: '0.25rem 0' }}>{r.content}</p>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{r.sender} → {r.recipient}</div>
                </div>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>#{r.id}</span>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export default EvidenceExplorer;
