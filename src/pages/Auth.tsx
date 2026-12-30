import React, { useEffect, useState } from 'react';
import { Shield, Mail, Lock, User, Info } from 'lucide-react';
import { api, setToken } from '../api';
import type { AuthConfig } from '../types';
import './Auth.css';

interface AuthProps { onLogin: () => void; }

const Auth: React.FC<AuthProps> = ({ onLogin }) => {
  const [isLogin, setIsLogin] = useState(true);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [configError, setConfigError] = useState('');

  useEffect(() => {
    api.authConfig().then(setConfig).catch(() => setConfigError('Cannot reach the backend. Start the API server and try again.'));
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      if (isLogin) {
        const res = await api.login(email, password);
        setToken(res.access_token);
        onLogin();
      } else {
        const res = await api.register(email, password, name);
        setToken(res.access_token);
        onLogin();
      }
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  const canRegister = !!config?.allow_self_registration;

  return (
    <div className="auth-container">
      <div className="auth-card card-glass">
        <div className="auth-header">
          <div className="auth-logo"><Shield size={32} color="#fff" /></div>
          <h2>{isLogin ? 'Welcome Back' : 'Create Account'}</h2>
          <p>{isLogin ? 'Sign in to UFDR Sentinel' : 'Create your investigator account'}</p>
        </div>
        {config?.demo_mode && (
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-start', padding: '0.75rem', marginBottom: '1rem', borderRadius: '8px', background: 'rgba(59,130,246,0.1)', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            <Info size={16} style={{ flexShrink: 0, marginTop: 2 }} />
            <span>Public demo mode. Use the read-only visitor account shared by the demo operator. All demo data is synthetic.</span>
          </div>
        )}
        {configError && (
          <div className="auth-error-message" style={{ color: 'var(--warning-color)', marginBottom: '1rem', fontSize: '0.8rem', textAlign: 'center' }}>{configError}</div>
        )}
        <form className="auth-form" onSubmit={handleSubmit}>
          {error && <div className="auth-error-message" style={{ color: 'var(--danger-color)', marginBottom: '1rem', fontSize: '0.875rem', textAlign: 'center', backgroundColor: 'rgba(239, 68, 68, 0.1)', padding: '0.75rem', borderRadius: '8px' }}>{error}</div>}
          {!isLogin && (
            <div className="input-group">
              <label htmlFor="auth-name">Full Name</label>
              <div className="input-with-icon">
                <User size={18} className="input-icon" />
                <input id="auth-name" type="text" placeholder="Full name" value={name} onChange={(e) => setName(e.target.value)} required={!isLogin} />
              </div>
            </div>
          )}
          <div className="input-group">
            <label htmlFor="auth-email">Email Address</label>
            <div className="input-with-icon">
              <Mail size={18} className="input-icon" />
              <input id="auth-email" type="email" autoComplete="username" placeholder="name@example.com" value={email} onChange={(e) => setEmail(e.target.value)} required />
            </div>
          </div>
          <div className="input-group">
            <label htmlFor="auth-password">Password</label>
            <div className="input-with-icon">
              <Lock size={18} className="input-icon" />
              <input id="auth-password" type="password" autoComplete={isLogin ? 'current-password' : 'new-password'} placeholder="••••••••" value={password} onChange={(e) => setPassword(e.target.value)} required />
            </div>
          </div>
          {!isLogin && (
            <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
              Password must have at least 10 characters, with upper case, lower case, and a digit.
            </p>
          )}
          <button type="submit" className="btn-primary auth-submit-btn" disabled={loading}>
            {loading ? 'Processing...' : (isLogin ? 'Sign In' : 'Sign Up')}
          </button>
        </form>
        <div className="auth-footer">
          {canRegister && (
            <p>
              {isLogin ? "Don't have an account?" : "Already have an account?"}
              <button className="text-link" onClick={() => setIsLogin(!isLogin)}>
                {isLogin ? 'Sign up' : 'Sign in'}
              </button>
            </p>
          )}
          {isLogin && (
            <p style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)', marginTop: '0.5rem' }}>
              First local admin credentials are written to <code>backend/data/initial_admin_credentials.txt</code> on first start. They are not shown here.
            </p>
          )}
        </div>
      </div>
    </div>
  );
};

export default Auth;
