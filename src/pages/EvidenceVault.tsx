import React, { useEffect, useState } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { ShieldCheck, Hash, Download } from 'lucide-react';
import { api } from '../api';
import type { CaseRow, EvidenceRow, VerifyResult } from '../types';

const EvidenceVault = () => {
  const [cases, setCases] = useState<CaseRow[]>([]);
  const [caseId, setCaseId] = useState('');
  const [items, setItems] = useState<EvidenceRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [results, setResults] = useState<Record<number, VerifyResult>>({});
  const [verifying, setVerifying] = useState<number | null>(null);

  useEffect(() => {
    api.cases.list()
      .then(c => { setCases(c); if (c.length) setCaseId(c[0].case_id); })
      .catch(e => setError(e.message));
  }, []);

  useEffect(() => {
    if (!caseId) return;
    setLoading(true); setError(''); setResults({});
    api.evidence.list(caseId).then(setItems).catch(e => setError(e.message)).finally(() => setLoading(false));
  }, [caseId]);

  const verify = async (id: number) => {
    setError('');
    setVerifying(id);
    try {
      const res = await api.evidence.verify(caseId, id);
      setResults(prev => ({ ...prev, [id]: res }));
    } catch (e: any) {
      setError(e.message);
    } finally {
      setVerifying(null);
    }
  };

  const download = async (e: EvidenceRow) => {
    setError('');
    try {
      await api.evidence.download(caseId, e.id, e.filename);
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div style={{ display: 'grid', gap: '1rem' }}>
      <div>
        <label htmlFor="vault-case" style={{ marginRight: '0.5rem' }}>Case:</label>
        <select id="vault-case" className="ui-select" value={caseId} onChange={e => setCaseId(e.target.value)}>
          {cases.length === 0 && <option value="">No cases</option>}
          {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
        </select>
      </div>
      {error && <div style={{ color: 'var(--danger-color)' }} role="alert">{error}</div>}
      {loading ? <p>Loading...</p> : (
        <div style={{ display: 'grid', gap: '0.75rem' }}>
          {items.length === 0 && <p style={{ color: 'var(--text-secondary)' }}>No evidence in this case.</p>}
          {items.map(e => {
            const v = results[e.id];
            return (
              <Card key={e.id}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                  <div style={{ minWidth: 0 }}>
                    <h4 style={{ margin: 0 }}>{e.filename}</h4>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                      {e.source_format} • {(e.file_size / 1024).toFixed(1)} KB • {e.record_count} records • upload: {e.processing_status}
                      {e.duplicate_of ? ` • duplicate of #${e.duplicate_of}` : ''}
                      {e.device_id ? ` • device #${e.device_id}` : ''}
                    </div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)', fontFamily: 'monospace', wordBreak: 'break-all' }}>
                      <Hash size={12} /> {e.sha256}
                    </div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>Uploaded {e.upload_timestamp}</div>
                    {e.processing_error && <div style={{ fontSize: '0.75rem', color: 'var(--warning-color)' }}>{e.processing_error}</div>}
                    {v && (
                      <div style={{ marginTop: '0.4rem', fontSize: '0.8rem' }} role="status">
                        <Badge variant={v.intact ? 'success' : 'danger'}>{v.intact ? 'Hash intact' : 'Hash mismatch or file missing'}</Badge>
                        <div style={{ fontFamily: 'monospace', fontSize: '0.7rem', color: 'var(--text-tertiary)', wordBreak: 'break-all' }}>
                          stored: {v.stored_hash}<br />current: {v.current_hash || 'missing'}
                        </div>
                      </div>
                    )}
                  </div>
                  <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
                    <Badge variant={e.processing_status === 'completed' ? 'success' : e.processing_status === 'failed' ? 'danger' : 'warning'}>{e.processing_status}</Badge>
                    <Badge variant={v ? (v.intact ? 'success' : 'danger') : 'default'}>{v ? (v.intact ? 'verified intact' : 'mismatch') : 'not verified this session'}</Badge>
                    <button className="btn-outline" onClick={() => verify(e.id)} disabled={verifying === e.id}>
                      <ShieldCheck size={16} /> {verifying === e.id ? 'Verifying...' : 'Verify SHA-256'}
                    </button>
                    <button className="btn-outline" onClick={() => download(e)} aria-label={`Download ${e.filename}`}>
                      <Download size={16} /> Download
                    </button>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default EvidenceVault;
