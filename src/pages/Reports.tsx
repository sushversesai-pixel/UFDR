import React, { useEffect, useState } from 'react';
import { Card } from '../components/ui/Card';
import { Plus, File, Download, Loader } from 'lucide-react';
import { api } from '../api';
import type { CaseRow, ReportRow } from '../types';
import './Reports.css';

const Reports = () => {
  const [cases, setCases] = useState<CaseRow[]>([]);
  const [caseId, setCaseId] = useState('');
  const [format, setFormat] = useState<'pdf' | 'docx' | 'json' | 'csv'>('pdf');
  const [reportType, setReportType] = useState('investigation');
  const [reports, setReports] = useState<ReportRow[]>([]);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadReports = async (cid: string) => {
    if (!cid) return;
    try {
      setReports(await api.reports.list(cid));
    } catch (e: any) {
      setError(e.message);
    }
  };

  useEffect(() => {
    api.cases.list()
      .then(c => { setCases(c); if (c.length) { setCaseId(c[0].case_id); loadReports(c[0].case_id); } })
      .catch(e => setError(e.message));
  }, []);

  const generate = async () => {
    if (!caseId) return;
    setGenerating(true); setError(''); setNotice('');
    try {
      const res = await api.reports.create({ case_id: caseId, report_type: reportType, format });
      await loadReports(caseId);
      await api.reports.download(caseId, res.id, res.filename || 'report');
      setNotice(`Generated ${res.filename}. SHA-256: ${res.file_hash}`);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setGenerating(false);
    }
  };

  const download = async (r: ReportRow) => {
    setError('');
    try {
      await api.reports.download(caseId, r.id, r.filename);
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <div className="reports-page">
      <Card className="generate-report-card">
        <div className="generate-header"><Plus size={20} className="accent-icon" /><h3 style={{ margin: 0 }}>Generate New Report</h3></div>
        {error && <div style={{ color: 'var(--danger-color)', margin: '0.5rem 0' }} role="alert">{error}</div>}
        {notice && <div style={{ color: 'var(--success-color)', margin: '0.5rem 0', fontSize: '0.8rem', wordBreak: 'break-all' }}>{notice}</div>}
        <div className="form-group">
          <label htmlFor="rep-case">Select Case</label>
          <select id="rep-case" className="ui-select" value={caseId} onChange={e => { setCaseId(e.target.value); loadReports(e.target.value); }}>
            {cases.length === 0 && <option value="">No cases</option>}
            {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
          </select>
        </div>
        <div className="form-group">
          <label htmlFor="rep-type">Report Type</label>
          <select id="rep-type" className="ui-select" value={reportType} onChange={e => setReportType(e.target.value)}>
            <option value="investigation">Investigation</option>
            <option value="communication">Communication Analysis</option>
            <option value="entity">Entity Extraction</option>
            <option value="timeline">Timeline Analysis</option>
          </select>
        </div>
        <div className="form-group">
          <label>Export Format</label>
          <div className="format-toggle">
            {(['pdf', 'docx', 'json', 'csv'] as const).map(f => (
              <button key={f} className={`toggle-btn ${format === f ? 'active' : ''}`} onClick={() => setFormat(f)}>{f.toUpperCase()}</button>
            ))}
          </div>
        </div>
        <button className="btn-primary generate-btn" onClick={generate} disabled={generating || !caseId}>
          {generating ? <><Loader size={18} className="spin" style={{ animation: 'spin 2s linear infinite' }} /> Generating...</> : <><File size={18} /> Generate Report</>}
        </button>
        <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginTop: '0.5rem' }}>
          Reports list evidence hashes, record references, confirmed anomalies separately from analyst notes, and audit chain status.
        </p>
      </Card>

      <div className="previous-reports-section">
        <h3 className="section-title">Previous Reports</h3>
        <div className="reports-list">
          {reports.length === 0 && <p style={{ color: 'var(--text-secondary)' }}>No reports for this case yet.</p>}
          {reports.map(r => (
            <Card key={r.id} className="report-list-item">
              <div className="report-item-icon">{r.format === 'pdf' ? <File size={24} className="accent-icon" /> : <div className="code-icon-lg">{'{}'}</div>}</div>
              <div className="report-item-info">
                <h4>{r.filename}</h4>
                <div className="report-meta">
                  <span>{r.created_at}</span><span className="dot">•</span>
                  <span>{r.size_bytes} bytes</span><span className="dot">•</span>
                  <span title={r.file_hash}>{r.file_hash?.slice(0, 12)}...</span>
                </div>
              </div>
              <div className="report-item-actions">
                <span className={`format-badge ${r.format === 'pdf' ? 'badge-pdf' : 'badge-json'}`}>{r.format}</span>
                <button className="icon-btn" onClick={() => download(r)} aria-label={`Download ${r.filename}`} title="Download"><Download size={18} /></button>
              </div>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
};

export default Reports;
