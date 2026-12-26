import React, { useState, useEffect } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { api } from '../api';

const UserManagement = () => {
  const [users, setUsers] = useState<any[]>([]);
  const [error, setError] = useState('');
  useEffect(() => { api.users.list().then(setUsers).catch(e => setError(e.message)); }, []);
  return (
    <div style={{ padding: '1rem' }}>
      <h2>User Management</h2>
      {error && <div style={{ color: 'var(--danger-color)' }}>{error}</div>}
      <div style={{ display: 'grid', gap: '0.5rem' }}>
        {users.map(u => (
          <Card key={u.id}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <div>
                <strong>{u.full_name || u.email}</strong> <span style={{ color: 'var(--text-secondary)' }}>({u.email})</span>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>Role: {u.role} • Active: {String(u.is_active)}</div>
              </div>
              <Badge variant={u.role === 'admin' ? 'success' : 'info'}>{u.role}</Badge>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
};

export default UserManagement;
