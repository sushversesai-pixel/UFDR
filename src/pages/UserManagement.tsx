import React, { useEffect, useState } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { api } from '../api';
import type { Me, UserRow } from '../types';

const ROLES = ['admin', 'investigator', 'analyst', 'visitor'];

const UserManagement = () => {
  const [me, setMe] = useState<Me | null>(null);
  const [users, setUsers] = useState<UserRow[]>([]);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [loading, setLoading] = useState(true);

  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState('investigator');

  const load = async () => {
    try {
      setUsers(await api.users.list());
      setError('');
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    api.me().then(setMe).catch(() => setMe(null));
    load();
  }, []);

  if (me && me.role !== 'admin') {
    return (
      <Card>
        <h3 style={{ marginTop: 0 }}>User Management</h3>
        <p style={{ color: 'var(--text-secondary)' }}>Only administrators can view and manage users. Your role is <strong>{me.role}</strong>.</p>
      </Card>
    );
  }

  const createUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(''); setNotice('');
    try {
      const u = await api.users.create({ email, password, full_name: fullName, role });
      setEmail(''); setFullName(''); setPassword(''); setRole('investigator');
      setNotice(`Created user ${u.email}.`);
      await load();
    } catch (err: any) { setError(err.message); }
  };

  const updateUser = async (u: UserRow, data: { role?: string; is_active?: boolean }) => {
    setError(''); setNotice('');
    try {
      await api.users.update(u.id, data);
      await load();
    } catch (err: any) { setError(err.message); }
  };

  return (
    <div style={{ display: 'grid', gap: '1rem' }}>
      <h2 style={{ margin: 0 }}>User Management</h2>
      {error && <div style={{ color: 'var(--danger-color)' }} role="alert">{error}</div>}
      {notice && <div style={{ color: 'var(--success-color)' }}>{notice}</div>}

      <Card>
        <h3 style={{ marginTop: 0 }}>Create User</h3>
        <form onSubmit={createUser} style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'end' }}>
          <div>
            <label htmlFor="nu-email" style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Email</label>
            <input id="nu-email" className="ui-input" type="email" value={email} onChange={e => setEmail(e.target.value)} required />
          </div>
          <div>
            <label htmlFor="nu-name" style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Full name</label>
            <input id="nu-name" className="ui-input" value={fullName} onChange={e => setFullName(e.target.value)} />
          </div>
          <div>
            <label htmlFor="nu-pw" style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Password (10+ chars, upper, lower, digit)</label>
            <input id="nu-pw" className="ui-input" type="password" autoComplete="new-password" value={password} onChange={e => setPassword(e.target.value)} required />
          </div>
          <div>
            <label htmlFor="nu-role" style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Role</label>
            <select id="nu-role" className="ui-select" value={role} onChange={e => setRole(e.target.value)}>
              {ROLES.map(r => <option key={r} value={r}>{r}</option>)}
            </select>
          </div>
          <button className="btn-primary" type="submit">Create</button>
        </form>
      </Card>

      {loading ? <p>Loading...</p> : (
        <div style={{ display: 'grid', gap: '0.5rem' }}>
          {users.map(u => (
            <Card key={u.id}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                <div>
                  <strong>{u.full_name || u.email}</strong> <span style={{ color: 'var(--text-secondary)' }}>({u.email})</span>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>Active: {String(u.is_active)} {u.created_at ? `• created ${u.created_at}` : ''}</div>
                </div>
                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                  <Badge variant={u.role === 'admin' ? 'success' : 'info'}>{u.role}</Badge>
                  <select
                    className="ui-select"
                    aria-label={`Role for ${u.email}`}
                    value={u.role}
                    onChange={e => updateUser(u, { role: e.target.value })}
                    disabled={u.id === me?.id}
                    title={u.id === me?.id ? 'You cannot change your own role' : 'Change role'}
                  >
                    {ROLES.map(r => <option key={r} value={r}>{r}</option>)}
                  </select>
                  <button
                    className="btn-outline"
                    disabled={u.id === me?.id}
                    onClick={() => updateUser(u, { is_active: !u.is_active })}
                  >
                    {u.is_active ? 'Disable' : 'Enable'}
                  </button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
      <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
        User deletion is not implemented. Disable accounts instead; at least one active administrator must remain.
      </p>
    </div>
  );
};

export default UserManagement;
