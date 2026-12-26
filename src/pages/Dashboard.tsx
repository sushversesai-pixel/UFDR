import React, { useState, useEffect } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Upload, Database, Search, FileText, Activity, Network, FolderOpen, AlertTriangle } from 'lucide-react';
import { api } from '../api';
import './Dashboard.css';

const Dashboard = () => {
  const [cases, setCases] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    api.cases.list().then(setCases).catch(e => setError(e.message)).finally(() => setLoading(false));
  }, []);

  const totalRecords = cases.reduce((s, c) => s + (c.record_count || 0), 0);
  const totalEvidence = cases.reduce((s, c) => s + (c.evidence_count || 0), 0);

  if (loading) return <div style={{ padding: '2rem' }}>Loading dashboard...</div>;
  if (error) return <div style={{ padding: '2rem', color: 'var(--danger-color)' }}>{error}</div>;

  return (
    <div className="dashboard">
      <div className="metrics-grid">
        {[
          { title: 'Active Cases', value: String(cases.length), icon: FolderOpen },
          { title: 'Evidence Files', value: String(totalEvidence), icon: Upload },
          { title: 'Processed Records', value: String(totalRecords), icon: Database },
          { title: 'Findings Awaiting Review', value: '—', icon: AlertTriangle },
        ].map((m, i) => (
          <Card key={i} className="metric-card" hoverable>
            <div className="metric-header">
              <span className="metric-title">{m.title}</span>
              <div className="metric-icon-container"><m.icon size={18} /></div>
            </div>
            <div className="metric-content">
              <h3 className="metric-value">{m.value}</h3>
            </div>
          </Card>
        ))}
      </div>

      <div className="dashboard-main-row">
        <Card className="chart-card">
          <div className="chart-header">
            <h3 className="section-title" style={{ margin: 0 }}>Recent Cases</h3>
            <Badge variant="info" icon><Activity size={14} /> Live</Badge>
          </div>
          <div style={{ marginTop: '1rem' }}>
            {cases.length === 0 && <p style={{ color: 'var(--text-secondary)' }}>No cases yet. Create one or generate a demo case.</p>}
            {cases.map(c => (
              <div key={c.id} className="activity-item" style={{ marginBottom: '0.5rem' }}>
                <div className="activity-details">
                  <h4 className="activity-name">{c.case_id}</h4>
                  <span className="activity-desc">{c.title} — {c.status}</span>
                </div>
                <Badge variant={c.archived ? 'warning' : 'success'}>{c.archived ? 'Archived' : 'Active'}</Badge>
              </div>
            ))}
          </div>
        </Card>

        <div className="recent-activity-wrapper">
          <h3 className="section-title">Quick Actions</h3>
          <Card className="activity-card">
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              <a href="/cases" className="btn-primary" style={{ textAlign: 'center', textDecoration: 'none' }}>Manage Cases</a>
              <a href="/demo" className="btn-outline" style={{ textAlign: 'center', textDecoration: 'none' }}>Guided Demo</a>
              <a href="/audit" className="btn-outline" style={{ textAlign: 'center', textDecoration: 'none' }}>Audit Trail</a>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
