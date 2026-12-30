import React, { useEffect, useState } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { User, Shield, Server, Lock } from 'lucide-react';
import { api } from '../api';
import type { Me, SystemStatus } from '../types';
import './Settings.css';

const bytes = (n: number) => {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MB`;
};

const Settings = () => {
  const [activeTab, setActiveTab] = useState('profile');
  const [me, setMe] = useState<Me | null>(null);
  const [meError, setMeError] = useState('');
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [statusError, setStatusError] = useState('');

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [pwMessage, setPwMessage] = useState('');
  const [pwError, setPwError] = useState('');
  const [pwLoading, setPwLoading] = useState(false);

  useEffect(() => {
    api.me().then(setMe).catch(e => setMeError(e.message));
  }, []);

  useEffect(() => {
    if (activeTab !== 'system' || !me) return;
    if (me.role !== 'admin') {
      setStatus(null);
      setStatusError('Only administrators can view system status.');
      return;
    }
    setStatusError('');
    api.systemStatus().then(setStatus).catch(e => setStatusError(e.message));
  }, [activeTab, me]);

  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwError(''); setPwMessage('');
    if (newPassword !== confirmPassword) { setPwError('New password and confirmation do not match.'); return; }
    setPwLoading(true);
    try {
      await api.changePassword(currentPassword, newPassword);
      setPwMessage('Password changed. Sign in again with the new password.');
      setCurrentPassword(''); setNewPassword(''); setConfirmPassword('');
    } catch (err: any) {
      setPwError(err.message);
    } finally {
      setPwLoading(false);
    }
  };

  const tabs = [
    { id: 'profile', label: 'Profile', icon: User },
    { id: 'security', label: 'Security', icon: Shield },
    { id: 'system', label: 'System Status', icon: Server },
  ];

  return (
    <div className="settings-page">
      <div className="settings-tabs">
        {tabs.map(tab => (
          <button
            key={tab.id}
            className={`settings-tab ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            <tab.icon size={16} />
            {tab.label}
          </button>
        ))}
      </div>

      <Card className="settings-content-card">
        {activeTab === 'profile' && (
          <div className="settings-section fade-in">
            <div className="settings-header">
              <h3>Account</h3>
              <p>Account details from the server. Profile editing is not available in this version; ask an administrator to change your name or role.</p>
            </div>
            {meError && <div style={{ color: 'var(--danger-color)' }}>{meError}</div>}
            {me && (
              <div className="settings-form">
                <div className="form-row">
                  <div className="form-group">
                    <label>Full Name</label>
                    <div>{me.full_name || '—'}</div>
                  </div>
                  <div className="form-group">
                    <label>Email</label>
                    <div>{me.email}</div>
                  </div>
                </div>
                <div className="form-row">
                  <div className="form-group">
                    <label>Role</label>
                    <div><Badge variant={me.role === 'admin' ? 'success' : 'info'}>{me.role}</Badge></div>
                  </div>
                  <div className="form-group">
                    <label>User ID</label>
                    <div>#{me.id}</div>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === 'security' && (
          <div className="settings-section fade-in">
            <div className="settings-header">
              <h3>Change Password</h3>
              <p>New password needs at least 10 characters, with upper case, lower case, and a digit.</p>
            </div>
            {me?.role === 'visitor' && (
              <p style={{ color: 'var(--warning-color)', marginBottom: '1rem' }}>
                The visitor account is read-only in the public demo. Password change is not available for this role.
              </p>
            )}
            <form className="settings-form" onSubmit={changePassword}>
              <div className="form-row">
                <div className="form-group">
                  <label htmlFor="cur-pw">Current Password</label>
                  <input id="cur-pw" type="password" autoComplete="current-password" className="ui-input" value={currentPassword} onChange={e => setCurrentPassword(e.target.value)} required />
                </div>
                <div className="form-group">
                  <label htmlFor="new-pw">New Password</label>
                  <input id="new-pw" type="password" autoComplete="new-password" className="ui-input" value={newPassword} onChange={e => setNewPassword(e.target.value)} required />
                </div>
                <div className="form-group">
                  <label htmlFor="conf-pw">Confirm New Password</label>
                  <input id="conf-pw" type="password" autoComplete="new-password" className="ui-input" value={confirmPassword} onChange={e => setConfirmPassword(e.target.value)} required />
                </div>
              </div>
              {pwError && <div style={{ color: 'var(--danger-color)', marginBottom: '0.5rem' }}>{pwError}</div>}
              {pwMessage && <div style={{ color: 'var(--success-color)', marginBottom: '0.5rem' }}>{pwMessage}</div>}
              <div className="form-actions border-t pt-4">
                <button className="btn-primary" type="submit" disabled={pwLoading || me?.role === 'visitor'}>
                  <Lock size={18} /> {pwLoading ? 'Updating...' : 'Change Password'}
                </button>
              </div>
            </form>
            <div className="divider" />
            <div className="setting-block">
              <h4>Not available in this version</h4>
              <p className="text-sm color-secondary mt-1">Two-factor authentication, session management, API keys, and notification preferences are not implemented. This page does not show placeholder settings for them.</p>
            </div>
          </div>
        )}

        {activeTab === 'system' && (
          <div className="settings-section fade-in">
            <div className="settings-header">
              <h3>System Status</h3>
              <p>Runtime configuration and counts. Admin only.</p>
            </div>
            {statusError && (
              <p style={{ color: 'var(--warning-color)' }}>
                {statusError.includes('403') || statusError.toLowerCase().includes('permission') || statusError.toLowerCase().includes('insufficient')
                  ? 'Only administrators can view system status.'
                  : statusError}
              </p>
            )}
            {status && (
              <div className="settings-form">
                <div className="form-row">
                  <div className="form-group"><label>App</label><div>{status.app} v{status.version}</div></div>
                  <div className="form-group"><label>Environment</label><div>{status.environment}</div></div>
                </div>
                <div className="form-row">
                  <div className="form-group"><label>AI mode</label><div>{status.ai_mode}</div></div>
                  <div className="form-group"><label>Lightweight mode</label><div>{String(status.lightweight_mode)}</div></div>
                </div>
                <div className="form-row">
                  <div className="form-group"><label>Demo mode</label><div>{String(status.demo_mode)}</div></div>
                  <div className="form-group"><label>Encryption at rest</label><div>{String(status.encryption_at_rest)}</div></div>
                </div>
                <div className="form-row">
                  <div className="form-group"><label>Database</label><div>{status.database_kind}</div></div>
                  <div className="form-group"><label>Audit chain</label><div><Badge variant={status.audit_chain.valid ? 'success' : 'danger'}>{status.audit_chain.valid ? 'Valid' : 'Broken'} • {status.audit_chain.event_count} events</Badge></div></div>
                </div>
                <div className="divider" />
                <div><h4>Counts</h4>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1rem', marginTop: '0.5rem' }}>
                    {Object.entries(status.counts).map(([k, v]) => <div key={k}><span style={{ color: 'var(--text-secondary)' }}>{k}:</span> {v}</div>)}
                  </div>
                </div>
                <div className="divider" />
                <div><h4>Storage on disk</h4>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1rem', marginTop: '0.5rem' }}>
                    {Object.entries(status.storage_bytes).map(([k, v]) => <div key={k}><span style={{ color: 'var(--text-secondary)' }}>{k}:</span> {bytes(v)}</div>)}
                  </div>
                </div>
                <div className="divider" />
                <div><h4>Security notes</h4>
                  <ul style={{ marginTop: '0.5rem', paddingLeft: '1.25rem', color: 'var(--text-secondary)', fontSize: '0.85rem' }}>
                    {status.security_notes.map((n, i) => <li key={i}>{n}</li>)}
                  </ul>
                </div>
              </div>
            )}
          </div>
        )}
      </Card>
    </div>
  );
};

export default Settings;
