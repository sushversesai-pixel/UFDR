import React, { useState, useEffect } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { api } from '../api';

const EntityIntelligence = () => {
  const [cases, setCases] = useState<any[]>([]);
  const [caseId, setCaseId] = useState('');
  const [entities, setEntities] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [filter, setFilter] = useState('');

  useEffect(() => { api.cases.list().then(c => { setCases(c); if (c.length) setCaseId(c[0].case_id); }); }, []);
  useEffect(() => {
    if (!caseId) return;
    setLoading(true);
    api.entities(caseId).then(setEntities).finally(() => setLoading(false));
  }, [caseId]);

  const filtered = entities.filter(e => !filter || e.entity_type === filter || e.value.toLowerCase().includes(filter.toLowerCase()));

  return (
    <div style={{ padding: '1rem' }}>
      <h2>Entity Intelligence</h2>
      <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1rem' }}>
        <select className="ui-select" value={caseId} onChange={e => setCaseId(e.target.value)}>
          {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
        </select>
        <select className="ui-select" value={filter} onChange={e => setFilter(e.target.value)}>
          <option value="">All types</option>
          <option value="person">Person</option><option value="organization">Organization</option>
          <option value="location">Location</option><option value="phone">Phone</option>
          <option value="email">Email</option><option value="url">URL</option>
          <option value="ip">IP</option><option value="financial">Financial</option>
          <option value="date">Date</option>
        </select>
      </div>
      {loading ? <p>Loading...</p> : (
        <div style={{ display: 'grid', gap: '0.5rem' }}>
          {filtered.map(e => (
            <Card key={e.id}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <div>
                  <Badge variant="info">{e.entity_type}</Badge> <strong>{e.value}</strong>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Frequency: {e.frequency} • First: {e.first_seen || 'n/a'} • Last: {e.last_seen || 'n/a'}</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>Records: {e.record_ids?.slice(0,8).join(', ')}{e.record_ids?.length > 8 ? '...' : ''}</div>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export default EntityIntelligence;
