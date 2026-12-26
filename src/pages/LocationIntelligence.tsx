import React, { useState, useEffect } from 'react';
import { Card } from '../components/ui/Card';
import { api } from '../api';

const LocationIntelligence = () => {
  const [cases, setCases] = useState<any[]>([]);
  const [caseId, setCaseId] = useState('');
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => { api.cases.list().then(c => { setCases(c); if (c.length) setCaseId(c[0].case_id); }); }, []);
  useEffect(() => {
    if (!caseId) return;
    setLoading(true);
    api.locations(caseId).then(setData).finally(() => setLoading(false));
  }, [caseId]);

  return (
    <div style={{ padding: '1rem' }}>
      <h2>Location Intelligence</h2>
      <div style={{ marginBottom: '1rem' }}>
        <select className="ui-select" value={caseId} onChange={e => setCaseId(e.target.value)}>
          {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
        </select>
      </div>
      {loading ? <p>Loading...</p> : (
        <>
          <p style={{ color: 'var(--text-secondary)' }}>{data?.total} location events • {data?.impossible_travel_flags?.length} impossible-travel flags</p>
          <Card style={{ marginBottom: '1rem' }}>
            <h3>Impossible Travel Flags</h3>
            {data?.impossible_travel_flags?.length === 0 && <p style={{ color: 'var(--text-secondary)' }}>None.</p>}
            {data?.impossible_travel_flags?.map((f: any, i: number) => (
              <div key={i} style={{ padding: '0.5rem 0', borderBottom: '1px solid var(--border-color)' }}>
                Records #{f.from_record_id} → #{f.to_record_id}: {f.distance_km} km in {f.hours} h ({f.speed_kmh} km/h). {f.note}
              </div>
            ))}
          </Card>
          <div style={{ display: 'grid', gap: '0.5rem' }}>
            {data?.events?.map((e: any) => (
              <Card key={e.record_id}>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>{e.timestamp_utc}</div>
                <div>{e.content}</div>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>lat {e.latitude}, lon {e.longitude} • {e.source}</div>
              </Card>
            ))}
          </div>
        </>
      )}
    </div>
  );
};

export default LocationIntelligence;
