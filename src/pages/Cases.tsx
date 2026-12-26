import React, { useState, useEffect } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Plus, Folder, RefreshCw } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../api';

const Cases = () => {
  const [cases, setCases] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [priority, setPriority] = useState('medium');

  const load = () => {
    setLoading(true);
    api.cases.list().then(setCases).catch(e => setError(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.cases.create({ title, description, priority });
      setTitle(''); setDescription(''); setShowForm(false);
      load();
    } catch (err: any) { setError(err.message); }
  };

  return (
    <div style={{ padding: '1rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
        <h2 style={{ margin: 0 }}>Case Management</h2>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <button className="btn-outline" onClick={load}><RefreshCw size={16} /> Refresh</button>
          <button className="btn-primary" onClick={() => setShowForm(!showForm)}><Plus size={16} /> New Case</button>
        </div>
      </div>
      {error && <div style={{ color: 'var(--danger-color)', marginBottom: '1rem' }}>{error}</div>}
      {showForm && (
        <Card style={{ marginBottom: '1rem' }}>
          <form onSubmit={create} style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <input className="ui-input" placeholder="Case title" value={title} onChange={e => setTitle(e.target.value)} required />
            <textarea className="ui-input" placeholder="Description" value={description} onChange={e => setDescription(e.target.value)} />
            <select className="ui-select" value={priority} onChange={e => setPriority(e.target.value)}>
              <option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option>
            </select>
            <button className="btn-primary" type="submit">Create Case</button>
          </form>
        </Card>
      )}
      {loading ? <p>Loading...</p> : (
        <div style={{ display: 'grid', gap: '0.75rem' }}>
          {cases.length === 0 && <p style={{ color: 'var(--text-secondary)' }}>No cases found. Create a case or run the Guided Demo.</p>}
          {cases.map(c => (
            <Card key={c.id}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <h3 style={{ margin: 0 }}><Folder size={16} /> {c.case_id} — {c.title}</h3>
                  <p style={{ margin: '0.25rem 0', color: 'var(--text-secondary)' }}>{c.description}</p>
                  <span style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>{c.evidence_count} evidence • {c.record_count} records • priority: {c.priority}</span>
                </div>
                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                  <Badge variant={c.archived ? 'warning' : 'success'}>{c.archived ? 'Archived' : c.status}</Badge>
                  <Link to={`/cases/${c.case_id}`} className="btn-outline" style={{ textDecoration: 'none' }}>Open</Link>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export default Cases;
