import React, { useState, useEffect } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { api } from '../api';

const TimelinePage = () => {
  const [cases, setCases] = useState<any[]>([]);
  const [caseId, setCaseId] = useState('');
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => { api.cases.list().then(c => { setCases(c); if (c.length) setCaseId(c[0].case_id); }); }, []);
  useEffect(() => {
    if (!caseId) return;
    setLoading(true);
    api.timeline(caseId).then(setData).finally(() => setLoading(false));
  }, [caseId]);

  return (
    <div style={{ padding: '1rem' }}>
      <h2>Forensic Timeline</h2>
      <div style={{ marginBottom: '1rem' }}>
        <select className="ui-select" value={caseId} onChange={e => setCaseId(e.target.value)}>
          {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
        </select>
      </div>
      {loading ? <p>Loading...</p> : (
        <>
          <p style={{ color: 'var(--text-secondary)' }}>
            {data?.total} events{data?.unparsed_timestamp_count ? ` • ${data.unparsed_timestamp_count} records without a parseable timestamp are excluded` : ''}
          </p>
          {data?.note && <p style={{ color: 'var(--text-tertiary)', fontSize: '0.8rem' }}>{data.note}</p>}
          <div style={{ display: 'grid', gap: '0.5rem' }}>
            {data?.events?.map((e: any) => (
              <Card key={e.id}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <div>
                    <span style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>{e.timestamp_utc}</span>
                    <Badge variant={e.timestamp_status === 'verified_timezone' ? 'success' : 'warning'}>{e.timestamp_status}</Badge>
                    <Badge variant="info">{e.record_type}</Badge>
                    <p style={{ margin: '0.25rem 0' }}>{e.content}</p>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{e.sender} → {e.recipient} • {e.source}</div>
                  </div>
                  <span style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>#{e.id}</span>
                </div>
              </Card>
            ))}
          </div>
        </>
      )}
    </div>
  );
};

export default TimelinePage;
