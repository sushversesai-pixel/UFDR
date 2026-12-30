import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { api } from '../api';

const CaseDetail = () => {
  const { caseId } = useParams();
  const [caseData, setCaseData] = useState<any>(null);
  const [notes, setNotes] = useState<any[]>([]);
  const [noteText, setNoteText] = useState('');
  const [devices, setDevices] = useState<any[]>([]);
  const [error, setError] = useState('');

  const load = async () => {
    if (!caseId) return;
    try {
      const c = await api.cases.get(caseId);
      setCaseData(c);
      setNotes(await api.cases.notes(caseId));
      setDevices(await api.cases.devices(caseId));
    } catch (e: any) { setError(e.message); }
  };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, [caseId]);

  const addNote = async () => {
    if (!caseId || !noteText.trim()) return;
    await api.cases.addNote(caseId, noteText.trim());
    setNoteText('');
    setNotes(await api.cases.notes(caseId));
  };

  if (error) return <div style={{ padding: '2rem', color: 'var(--danger-color)' }}>{error}</div>;
  if (!caseData) return <div style={{ padding: '2rem' }}>Loading...</div>;

  return (
    <div style={{ padding: '1rem' }}>
      <h2>{caseData.case_id} — {caseData.title}</h2>
      <p style={{ color: 'var(--text-secondary)' }}>{caseData.description}</p>
      <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
        <Badge variant="info">Status: {caseData.status}</Badge>
        <Badge variant="info">Priority: {caseData.priority}</Badge>
        <Badge variant="info">Evidence: {caseData.evidence_count}</Badge>
        <Badge variant="info">Records: {caseData.record_count}</Badge>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
        <Card>
          <h3>Devices</h3>
          {devices.length === 0 && <p style={{ color: 'var(--text-secondary)' }}>No devices.</p>}
          {devices.map(d => <div key={d.id}>{d.name} ({d.device_type})</div>)}
        </Card>
        <Card>
          <h3>Notes</h3>
          <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.5rem' }}>
            <input className="ui-input" value={noteText} onChange={e => setNoteText(e.target.value)} placeholder="Add a note..." />
            <button className="btn-primary" onClick={addNote}>Add</button>
          </div>
          {notes.map(n => <div key={n.id} style={{ padding: '0.5rem 0', borderBottom: '1px solid var(--border-color)' }}>{n.content} <span style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>{n.created_at}</span></div>)}
        </Card>
      </div>
    </div>
  );
};

export default CaseDetail;
