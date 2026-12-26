import React, { useState, useEffect } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { ShieldCheck, Hash } from 'lucide-react';
import { api } from '../api';

const EvidenceVault = () => {
  const [cases, setCases] = useState<any[]>([]);
  const [caseId, setCaseId] = useState('');
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => { api.cases.list().then(c => { setCases(c); if (c.length) setCaseId(c[0].case_id); }); }, []);
  useEffect(() => {
    if (!caseId) return;
    setLoading(true);
    api.evidence.list(caseId).then(setItems).finally(() => setLoading(false));
  }, [caseId]);

  const verify = async (id: number) => {
    const res = await api.evidence.verify(caseId, id);
    alert(`Integrity: ${res.intact ? 'INTACT' : 'MISMATCH'}\nStored: ${res.stored_hash}\nCurrent: ${res.current_hash}`);
  };

  return (
    <div style={{ padding: '1rem' }}>
      <h2>Evidence Vault</h2>
      <div style={{ marginBottom: '1rem' }}>
        <select className="ui-select" value={caseId} onChange={e => setCaseId(e.target.value)}>
          {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
        </select>
      </div>
      {loading ? <p>Loading...</p> : (
        <div style={{ display: 'grid', gap: '0.75rem' }}>
          {items.length === 0 && <p style={{ color: 'var(--text-secondary)' }}>No evidence in this case.</p>}
          {items.map(e => (
            <Card key={e.id}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <h4 style={{ margin: 0 }}>{e.filename}</h4>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                    {e.file_type} • {(e.file_size/1024).toFixed(1)} KB • {e.record_count} records • {e.processing_status}
                  </div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)', fontFamily: 'monospace' }}><Hash size={12} /> {e.sha256}</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>Uploaded {e.upload_timestamp}</div>
                </div>
                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                  <Badge variant={e.processing_status === 'completed' ? 'success' : 'warning'}>{e.processing_status}</Badge>
                  <button className="btn-outline" onClick={() => verify(e.id)}><ShieldCheck size={16} /> Verify</button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export default EvidenceVault;
