import React, { useState, useRef, useEffect } from 'react';
import { Bell, Moon, Sun, LogOut, MessageSquare, X, Send, ShieldAlert } from 'lucide-react';
import { useLocation, Link } from 'react-router-dom';
import { api } from '../api';
import type { AssistantAnswer, AuditEventRow, CaseRow, Me } from '../types';
interface DemoStatus { demo_mode: boolean; ai_mode: string; lightweight_mode: boolean; note?: string }
import './Header.css';

interface HeaderProps {
  theme: 'light' | 'dark';
  toggleTheme: () => void;
  onLogout: () => void;
}

interface ChatEntry {
  id: number;
  sender: 'user' | 'ai';
  text: string;
  result?: AssistantAnswer;
}

const TITLES: Record<string, string> = {
  '/dashboard': 'Dashboard',
  '/cases': 'Cases',
  '/upload': 'Upload Evidence',
  '/vault': 'Evidence Vault',
  '/explorer': 'Evidence Explorer',
  '/query': 'Query Analyzer',
  '/analysis': 'Analysis Results',
  '/timeline': 'Timeline',
  '/entities': 'Entity Intelligence',
  '/graph': 'Relationship Graph',
  '/anomalies': 'Anomaly Analysis',
  '/locations': 'Location Intelligence',
  '/reports': 'Reports',
  '/audit': 'Audit Trail',
  '/users': 'User Management',
  '/settings': 'Settings',
  '/demo': 'Guided Demo',
};

const Header: React.FC<HeaderProps> = ({ theme, toggleTheme, onLogout }) => {
  const location = useLocation();
  const [isMessageOpen, setIsMessageOpen] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const notificationRef = useRef<HTMLDivElement>(null);

  const [me, setMe] = useState<Me | null>(null);
  const [cases, setCases] = useState<CaseRow[]>([]);
  const [caseId, setCaseId] = useState('');
  const [chatMessage, setChatMessage] = useState('');
  const [asking, setAsking] = useState(false);
  const [chatHistory, setChatHistory] = useState<ChatEntry[]>([
    { id: 1, sender: 'ai', text: 'Ask a question about a case. Answers cite evidence records. If the case has no supporting records, the assistant says so.' },
  ]);
  const [recent, setRecent] = useState<AuditEventRow[]>([]);
  const [notifError, setNotifError] = useState('');
  const [demo, setDemo] = useState<DemoStatus | null>(null);

  useEffect(() => {
    api.me().then(setMe).catch(() => setMe(null));
    api.cases.list().then(c => { setCases(c); if (c.length) setCaseId(c[0].case_id); }).catch(() => setCases([]));
    api.demo.status().then(setDemo).catch(() => setDemo(null));
  }, []);

  // Refresh the case list when the assistant opens so newly created cases appear.
  useEffect(() => {
    if (!isMessageOpen) return;
    api.cases.list()
      .then(c => {
        setCases(c);
        setCaseId(prev => (prev && c.some(x => x.case_id === prev)) ? prev : (c[0]?.case_id || ''));
      })
      .catch(() => setCases([]));
  }, [isMessageOpen]);

  useEffect(() => {
    if (!showNotifications) return;
    setNotifError('');
    api.audit.recent().then(setRecent).catch(e => setNotifError(e.message));
  }, [showNotifications]);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (notificationRef.current && !notificationRef.current.contains(event.target as Node)) {
        setShowNotifications(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const title = location.pathname.startsWith('/cases/')
    ? 'Case Detail'
    : (TITLES[location.pathname] || 'Overview');

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    const question = chatMessage.trim();
    if (!question || asking) return;
    if (!caseId) {
      setChatHistory(prev => [...prev, { id: Date.now(), sender: 'user', text: question }, { id: Date.now() + 1, sender: 'ai', text: 'Select a case first. The assistant only answers from the selected case.' }]);
      setChatMessage('');
      return;
    }
    setChatHistory(prev => [...prev, { id: Date.now(), sender: 'user', text: question }]);
    setChatMessage('');
    setAsking(true);
    try {
      const res = await api.assistant.ask(caseId, question);
      setChatHistory(prev => [...prev, { id: Date.now() + 1, sender: 'ai', text: res.answer, result: res }]);
    } catch (err: any) {
      setChatHistory(prev => [...prev, { id: Date.now() + 1, sender: 'ai', text: `Error: ${err.message}` }]);
    } finally {
      setAsking(false);
    }
  };

  return (
    <>
      <header className="header">
        <div className="header-title">
          <h2>{title}</h2>
        </div>

        <div className="header-actions">
          {demo?.demo_mode && (
            <span
              title="Synthetic data only. Read-only visitor access. Active AI mode shown here."
              style={{ fontSize: '0.7rem', fontWeight: 600, padding: '0.25rem 0.5rem', borderRadius: 999, border: '1px solid var(--warning-color)', color: 'var(--warning-color)', whiteSpace: 'nowrap' }}
            >
              PUBLIC DEMO • synthetic data • {demo.ai_mode}
            </span>
          )}
          <button className="action-btn" onClick={toggleTheme} aria-label="Toggle theme" title="Toggle theme">
            {theme === 'dark' ? <Sun size={20} /> : <Moon size={20} />}
          </button>

          <button
            className={`action-btn ${isMessageOpen ? 'active' : ''}`}
            onClick={() => setIsMessageOpen(true)}
            aria-label="Open assistant"
            title="Assistant"
          >
            <MessageSquare size={20} />
          </button>

          <div className="notification-wrapper" ref={notificationRef}>
            <button
              className={`action-btn ${showNotifications ? 'active' : ''}`}
              aria-label="Recent activity"
              title="Recent activity"
              onClick={() => setShowNotifications(!showNotifications)}
            >
              <Bell size={20} />
            </button>

            {showNotifications && (
              <div className="notifications-dropdown">
                <div className="notifications-header">
                  <h3>Recent audit events</h3>
                </div>
                <div className="notifications-list">
                  {notifError && <div className="notification-item">{notifError}</div>}
                  {!notifError && recent.length === 0 && (
                    <div className="notification-item" style={{ color: 'var(--text-secondary)' }}>No recent events.</div>
                  )}
                  {recent.map(ev => (
                    <div key={ev.id} className="notification-item">
                      <div className="notification-text">{ev.event_type}</div>
                      <div className="notification-time">{ev.timestamp}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="user-profile">
            <Link to="/settings" className="profile-btn" aria-label="Account settings" title={me ? `${me.email} (${me.role})` : 'Settings'}>
              <span style={{ fontSize: '0.75rem', fontWeight: 600 }}>{me ? me.role.slice(0, 3).toUpperCase() : '··'}</span>
            </Link>
            <button className="logout-btn" onClick={onLogout} aria-label="Logout" title="Logout">
              <LogOut size={18} />
            </button>
          </div>
        </div>
      </header>

      {/* Slide-out Assistant Drawer */}
      <div className={`ai-drawer-overlay ${isMessageOpen ? 'open' : ''}`} onClick={() => setIsMessageOpen(false)}></div>
      <div className={`ai-drawer ${isMessageOpen ? 'open' : ''}`} role="dialog" aria-label="UFDR Assistant">
        <div className="ai-drawer-header">
          <div className="ai-drawer-title">
            <div className="ai-avatar">AI</div>
            <h3>UFDR Assistant</h3>
          </div>
          <button className="close-btn" onClick={() => setIsMessageOpen(false)} aria-label="Close assistant">
            <X size={20} />
          </button>
        </div>

        <div style={{ padding: '0.5rem 1rem' }}>
          <label htmlFor="assistant-case" style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Case</label>
          <select id="assistant-case" className="ui-select" value={caseId} onChange={e => setCaseId(e.target.value)} style={{ width: '100%' }}>
            {cases.length === 0 && <option value="">No cases available</option>}
            {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id} — {c.title}</option>)}
          </select>
        </div>

        <div className="ai-drawer-messages">
          {chatHistory.map(msg => (
            <div key={msg.id} className={`chat-message ${msg.sender}`}>
              <div className="chat-bubble">
                <div style={{ whiteSpace: 'pre-wrap' }}>{msg.text}</div>
                {msg.result && (
                  <div style={{ marginTop: '0.5rem', fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                    <div>Mode: {msg.result.mode} • Retrieval: {msg.result.ai_mode} • {msg.result.retrieval.execution_time_ms} ms</div>
                    <div>{msg.result.uncertainty}</div>
                    {msg.result.prompt_injection_flagged > 0 && (
                      <div style={{ display: 'flex', gap: '0.25rem', alignItems: 'center', color: 'var(--warning-color)' }}>
                        <ShieldAlert size={12} /> {msg.result.prompt_injection_flagged} record(s) contain instruction-like text; it was removed.
                      </div>
                    )}
                    {msg.result.citations.length > 0 && (
                      <details style={{ marginTop: '0.25rem' }}>
                        <summary style={{ cursor: 'pointer' }}>Citations ({msg.result.citations.length})</summary>
                        {msg.result.citations.map(c => (
                          <div key={c.record_id} style={{ borderTop: '1px solid var(--border-color)', padding: '0.25rem 0' }}>
                            <div>Record #{c.record_id} • Evidence #{c.evidence_id} • {c.source} • {c.source_locator}</div>
                            <div>{c.snippet}</div>
                          </div>
                        ))}
                      </details>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}
          {asking && <div className="chat-message ai"><div className="chat-bubble">Searching case records...</div></div>}
        </div>

        <div className="ai-drawer-footer">
          <form className="ai-chat-form" onSubmit={handleSendMessage}>
            <input
              type="text"
              placeholder="Ask about the selected case..."
              aria-label="Assistant question"
              value={chatMessage}
              onChange={(e) => setChatMessage(e.target.value)}
              disabled={asking}
            />
            <button type="submit" disabled={!chatMessage.trim() || asking} aria-label="Send question">
              <Send size={18} />
            </button>
          </form>
        </div>
      </div>
    </>
  );
};

export default Header;
