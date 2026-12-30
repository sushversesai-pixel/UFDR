import React, { useState, useEffect } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Upload, File, CheckCircle, Database } from 'lucide-react';
import { ProgressBar } from '../components/ui/ProgressBar';
import { api } from '../api';

const UploadFile = () => {
  const [cases, setCases] = useState<any[]>([]);
  const [caseId, setCaseId] = useState('');
  const [uploads, setUploads] = useState<any[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => { api.cases.list().then(c => { setCases(c); if (c.length) setCaseId(c[0].case_id); }); }, []);

  const doUpload = async (file: File) => {
    if (!caseId) { setError('Select a case first'); return; }
    const item = { id: String(Date.now()), name: file.name, status: 'Processing', progress: 0 };
    setUploads(prev => [item, ...prev]);
    try {
      const res = await api.evidence.upload(caseId, file);
      setUploads(prev => prev.map(u => u.id === item.id ? { ...u, status: res.status, progress: 100, info: res } : u));
    } catch (e: any) {
      setUploads(prev => prev.map(u => u.id === item.id ? { ...u, status: 'Failed', error: e.message } : u));
      setError(e.message);
    }
  };

  const handleDrop = (e: React.DragEvent) => { e.preventDefault(); setIsDragging(false); Array.from(e.dataTransfer.files).forEach(doUpload); };
  const handleInput = (e: React.ChangeEvent<HTMLInputElement>) => { if (e.target.files) Array.from(e.target.files).forEach(doUpload); e.target.value = ''; };

  return (
    <div className="upload-page">
      <div className="upload-container">
        <div style={{ marginBottom: '1rem' }}>
          <label style={{ marginRight: '0.5rem' }}>Target Case:</label>
          <select className="ui-select" value={caseId} onChange={e => setCaseId(e.target.value)}>
            {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id} — {c.title}</option>)}
          </select>
        </div>
        {error && <div style={{ color: 'var(--danger-color)', marginBottom: '1rem' }}>{error}</div>}
        <label className={`drop-zone ${isDragging ? 'dragging' : ''}`} onDragOver={e => { e.preventDefault(); setIsDragging(true); }} onDragLeave={() => setIsDragging(false)} onDrop={handleDrop}>
          <div className="upload-icon-wrapper"><Upload size={32} /></div>
          <h3>Drop evidence files here</h3>
          <p>Supports ZIP, CSV, JSON, XML, SQLite</p>
          <div className="upload-divider"><span>or</span></div>
          <span className="btn-primary browse-btn">Browse Files</span>
          <input type="file" className="file-input" multiple onChange={handleInput} />
        </label>
        <div className="format-info-grid">
          <Card className="format-card"><Database className="format-icon" size={24} /><div><h4>Supported</h4><p>ZIP, CSV, JSON, XML, SQLite, UFDR archives</p></div></Card>
          <Card className="format-card"><File className="format-icon" size={24} /><div><h4>Safety</h4><p>ZIP bomb & path traversal protection enabled</p></div></Card>
        </div>
      </div>
      <div className="recent-uploads-sidebar">
        <h3 className="section-title">Recent Uploads</h3>
        <div className="uploads-list">
          {uploads.map(u => (
            <Card key={u.id} className="upload-item-card">
              <div className="upload-item-header">
                <div className={`upload-item-icon ${u.status.toLowerCase()}`}>
                  {u.status === 'completed' ? <CheckCircle size={20} className="success-icon" /> : <File size={20} className="file-icon" />}
                </div>
                <div className="upload-item-info">
                  <div className="upload-name-row">
                    <h4 className="truncate-text" title={u.name}>{u.name}</h4>
                    <Badge variant={u.status === 'completed' ? 'success' : u.status === 'Failed' ? 'danger' : 'info'}>{u.status}</Badge>
                  </div>
                  {u.info && <span className="upload-desc">{u.info.record_count} records • {u.info.sha256?.slice(0,12)}...</span>}
                  {u.error && <span className="upload-desc" style={{ color: 'var(--danger-color)' }}>{u.error}</span>}
                </div>
              </div>
              {u.progress !== undefined && u.progress < 100 && (
                <div className="upload-progress-container">
                  <div className="progress-labels"><span>Uploading...</span><span>{u.progress}%</span></div>
                  <ProgressBar progress={u.progress} />
                </div>
              )}
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
};

export default UploadFile;
