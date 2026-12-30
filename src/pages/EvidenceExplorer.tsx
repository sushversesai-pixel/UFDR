import React, { useEffect, useState } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { api } from '../api';
import type { CaseRow, RecordRow } from '../types';

const PAGE_SIZE = 50;

const EvidenceExplorer = () => {
  const [cases, setCases] = useState<CaseRow[]>([]);
  const [caseId, setCaseId] = useState('');
  const [records, setRecords] = useState<RecordRow[]>([]);
  const [total, setTotal] = useState(0);
  const [type, setType] = useState('');
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api.cases.list()
      .then(c => { setCases(c); if (c.length) setCaseId(c[0].case_id); })
      .catch(e => setError(e.message));
  }, []);

  useEffect(() => {
    if (!caseId) return;
    setLoading(true); setError('');
    api.evidence.records(caseId, { limit: PAGE_SIZE, offset, record_type: type || undefined })
      .then(d => { setRecords(d.records); setTotal(d.total); })
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, [caseId, type, offset]);

  const page = Math.floor(offset / PAGE_SIZE) + 1;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div style={{ display: 'grid', gap: '1rem' }}>
      <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
        <select className="ui-select" aria-label="Case" value={caseId} onChange={e => { setCaseId(e.target.value); setOffset(0); }}>
          {cases.length === 0 && <option value="">No cases</option>}
          {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
        </select>
        <select className="ui-select" aria-label="Record type" value={type} onChange={e => { setType(e.target.value); setOffset(0); }}>
          <option value="">All types</option>
          <option value="message">Message</option><option value="call">Call</option>
          <option value="location">Location</option><option value="contact">Contact</option>
          <option value="event">Event</option>
        </select>
      </div>
      {error && <div style={{ color: 'var(--danger-color)' }} role="alert">{error}</div>}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
        <span style={{ color: 'var(--text-secondary)' }}>{total} records • page {page} of {pages}</span>
        <div style={{ display: 'flex', gap: '0.25rem' }}>
          <button className="btn-outline" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>Previous</button>
          <button className="btn-outline" disabled={offset + PAGE_SIZE >= total} onClick={() => setOffset(offset + PAGE_SIZE)}>Next</button>
        </div>
      </div>
      {loading ? <p>Loading...</p> : (
        <div style={{ display: 'grid', gap: '0.5rem' }}>
          {records.map(r => (
            <Card key={r.id}>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.5rem' }}>
                <div style={{ minWidth: 0 }}>
                  <Badge variant="info">{r.record_type}</Badge>{' '}
                  <span style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>
                    {r.timestamp_utc || 'no timestamp'} • {r.source} • evidence #{r.evidence_id} • {r.source_locator}
                  </span>
                  <p style={{ margin: '0.25rem 0', wordBreak: 'break-word' }}>{r.content}</p>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                    {r.sender || '—'} → {r.recipient || '—'}
                    {r.timezone ? ` • timezone ${r.timezone}` : r.timestamp_utc ? ' • timezone assumed UTC' : ''}
                  </div>
                </div>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)', flexShrink: 0 }}>#{r.id}</span>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export default EvidenceExplorer;
