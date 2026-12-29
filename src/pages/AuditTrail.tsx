import React, { useState, useEffect } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { api } from '../api';

const AuditTrail = () => {
  const [cases, setCases] = useState<any[]>([]);
  const [caseId, setCaseId] = useState('');
  const [events, setEvents] = useState<any[]>([]);
  const [verify, setVerify] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => { api.cases.list().then(c => { setCases(c); if (c.length) setCaseId(c[0].case_id); }); }, []);
  useEffect(() => {
    if (!caseId) return;
    setLoading(true);
    api.audit.case(caseId).then(setEvents).finally(() => setLoading(false));
    api.audit.verify().then(setVerify);
  }, [caseId]);

  return (
    <div style={{ padding: '1rem' }}>
      <h2>Audit & Chain of Custody</h2>
      <div style={{ marginBottom: '1rem', display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
        <select className="ui-select" style={{ maxWidth: '320px' }} aria-label="Audit case" value={caseId} onChange={e => setCaseId(e.target.value)}>
          {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
        </select>
        {verify && <Badge variant={verify.valid ? 'success' : 'danger'}>{verify.valid ? 'Chain valid' : 'Chain broken'} • {verify.event_count} events</Badge>}
      </div>
      {loading ? <p>Loading...</p> : (
        <div style={{ display: 'grid', gap: '0.5rem' }}>
          {events.map(e => (
            <Card key={e.id}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <div>
                  <Badge variant="info">{e.event_type}</Badge> <span style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>{e.timestamp}</span>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>actor: {e.actor_id} • target: {e.target_type}#{e.target_id}</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)', fontFamily: 'monospace' }}>{JSON.stringify(e.details)}</div>
                </div>
                <span style={{ fontSize: '0.7rem', color: 'var(--text-tertiary)', fontFamily: 'monospace' }}>{e.event_hash?.slice(0,12)}</span>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export default AuditTrail;
