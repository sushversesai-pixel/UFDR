import React, { useState, useEffect } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Plus, File, Download, Loader } from 'lucide-react';
import { api } from '../api';

const Reports = () => {
  const [cases, setCases] = useState<any[]>([]);
  const [caseId, setCaseId] = useState('');
  const [format, setFormat] = useState<'pdf' | 'docx' | 'json' | 'csv'>('pdf');
  const [reportType, setReportType] = useState('investigation');
  const [reports, setReports] = useState<any[]>([]);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState('');

  const loadReports = async (cid: string) => {
    if (!cid) return;
    const r = await api.reports.list(cid);
    setReports(r);
  };
  useEffect(() => { api.cases.list().then(c => { setCases(c); if (c.length) { setCaseId(c[0].case_id); loadReports(c[0].case_id); } }); }, []);

  const generate = async () => {
    if (!caseId) return;
    setGenerating(true); setError('');
    try {
      const res = await api.reports.create({ case_id: caseId, report_type: reportType, format });
      await loadReports(caseId);
      // download
      const token = localStorage.getItem('ufdr_token');
      const r = await fetch(`http://127.0.0.1:8000/api/cases/${caseId}/reports/${res.id}/download`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a'); a.href = url; a.download = res.filename || 'report'; a.click();
      URL.revokeObjectURL(url);
    } catch (e: any) { setError(e.message); }
    finally { setGenerating(false); }
  };

  return (
    <div className="reports-page">
      <Card className="generate-report-card">
        <div className="generate-header"><Plus size={20} className="accent-icon" /><h3 style={{ margin: 0 }}>Generate New Report</h3></div>
        {error && <div style={{ color: 'var(--danger-color)', margin: '0.5rem 0' }}>{error}</div>}
        <div className="form-group">
          <label>Select Case</label>
          <select className="ui-select" value={caseId} onChange={e => { setCaseId(e.target.value); loadReports(e.target.value); }}>
            {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
          </select>
        </div>
        <div className="form-group">
          <label>Report Type</label>
          <select className="ui-select" value={reportType} onChange={e => setReportType(e.target.value)}>
            <option value="investigation">Investigation</option>
            <option value="communication">Communication Analysis</option>
            <option value="entity">Entity Extraction</option>
            <option value="timeline">Timeline Analysis</option>
          </select>
        </div>
        <div className="form-group">
          <label>Export Format</label>
          <div className="format-toggle">
            {(['pdf','docx','json','csv'] as const).map(f => (
              <button key={f} className={`toggle-btn ${format === f ? 'active' : ''}`} onClick={() => setFormat(f)}>{f.toUpperCase()}</button>
            ))}
          </div>
        </div>
        <button className="btn-primary generate-btn" onClick={generate} disabled={generating || !caseId}>
          {generating ? <><Loader size={18} className="spin" style={{ animation: 'spin 2s linear infinite' }} /> Generating...</> : <><File size={18} /> Generate Report</>}
        </button>
      </Card>

      <div className="previous-reports-section">
        <h3 className="section-title">Previous Reports</h3>
        <div className="reports-list">
          {reports.map(r => (
            <Card key={r.id} className="report-list-item">
              <div className="report-item-icon">{r.format === 'pdf' ? <File size={24} className="accent-icon" /> : <div className="code-icon-lg">{'{}'}</div>}</div>
              <div className="report-item-info">
                <h4>{r.filename}</h4>
                <div className="report-meta"><span>📅 {r.created_at}</span><span className="dot">•</span><span>{r.size_bytes} bytes</span><span className="dot">•</span><span>{r.file_hash?.slice(0,12)}...</span></div>
              </div>
              <div className="report-item-actions">
                <span className={`format-badge ${r.format === 'pdf' ? 'badge-pdf' : 'badge-json'}`}>{r.format}</span>
                <button className="icon-btn" onClick={async () => {
                  const token = localStorage.getItem('ufdr_token');
                  const resp = await fetch(`http://127.0.0.1:8000/api/cases/${caseId}/reports/${r.id}/download`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
                  const blob = await resp.blob();
                  const url = URL.createObjectURL(blob); const a = document.createElement('a'); a.href = url; a.download = r.filename; a.click(); URL.revokeObjectURL(url);
                }}><Download size={18} /></button>
              </div>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
};

export default Reports;
