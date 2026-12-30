import React, { useEffect, useState } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Upload, Database, FolderOpen, AlertTriangle, Activity } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import type { CaseRow, DashboardStats } from '../types';
import './Dashboard.css';

const Dashboard = () => {
  const [cases, setCases] = useState<CaseRow[]>([]);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([api.cases.list(), api.dashboardStats()])
      .then(([c, s]) => { setCases(c); setStats(s); })
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div style={{ padding: '2rem' }}>Loading dashboard...</div>;
  if (error) return <div style={{ padding: '2rem', color: 'var(--danger-color)' }}>{error}</div>;

  const metrics = [
    { title: 'Active Cases', value: String(stats?.active_case_count ?? 0), icon: FolderOpen },
    { title: 'Evidence Files', value: String(stats?.evidence_count ?? 0), icon: Upload },
    { title: 'Processed Records', value: String(stats?.record_count ?? 0), icon: Database },
    { title: 'Pending Anomalies', value: String(stats?.pending_anomalies ?? 0), icon: AlertTriangle },
  ];

  return (
    <div className="dashboard">
      <div className="metrics-grid">
        {metrics.map((m) => (
          <Card key={m.title} className="metric-card" hoverable>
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
            <Badge variant="info" icon><Activity size={14} /> From database</Badge>
          </div>
          <div style={{ marginTop: '1rem' }}>
            {cases.length === 0 && <p style={{ color: 'var(--text-secondary)' }}>No cases yet. Create one or generate a demo case.</p>}
            {cases.slice(0, 6).map(c => (
              <div key={c.id} className="activity-item" style={{ marginBottom: '0.5rem' }}>
                <div className="activity-details">
                  <h4 className="activity-name">{c.case_id}</h4>
                  <span className="activity-desc">{c.title} — {c.record_count} records</span>
                </div>
                <Badge variant={c.archived ? 'warning' : 'success'}>{c.archived ? 'Archived' : c.status}</Badge>
              </div>
            ))}
          </div>
        </Card>

        <div className="recent-activity-wrapper">
          <h3 className="section-title">Quick Actions</h3>
          <Card className="activity-card">
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              <Link to="/cases" className="btn-primary" style={{ textAlign: 'center', textDecoration: 'none' }}>Manage Cases</Link>
              <Link to="/demo" className="btn-outline" style={{ textAlign: 'center', textDecoration: 'none' }}>Guided Demo</Link>
              <Link to="/audit" className="btn-outline" style={{ textAlign: 'center', textDecoration: 'none' }}>Audit Trail</Link>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
