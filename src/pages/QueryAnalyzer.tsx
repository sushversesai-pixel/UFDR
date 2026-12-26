import React, { useState, useEffect } from 'react';
import { Card } from '../components/ui/Card';
import { Sparkles, Search, Loader } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api';
import './QueryAnalyzer.css';

const QueryAnalyzer = () => {
  const [query, setQuery] = useState('');
  const [cases, setCases] = useState<any[]>([]);
  const [caseId, setCaseId] = useState('');
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const navigate = useNavigate();

  useEffect(() => { api.cases.list().then(c => { setCases(c); if (c.length) setCaseId(c[0].case_id); }); }, []);

  const handleAnalyze = () => {
    if (!query.trim() || !caseId) return;
    setIsAnalyzing(true);
    navigate(`/analysis?q=${encodeURIComponent(query)}&case=${encodeURIComponent(caseId)}`);
  };

  return (
    <div className="query-page">
      <Card className="query-card">
        <div className="query-header">
          <Sparkles className="sparkle-icon" size={20} />
          <h3 className="section-title" style={{ margin: 0 }}>Natural Language Query</h3>
        </div>
        <div className="query-input-container">
          <div className="query-device-selector" style={{ marginBottom: '1rem' }}>
            <label style={{ marginRight: '0.75rem', fontWeight: 500, color: 'var(--text-secondary)' }}>Target Case:</label>
            <select value={caseId} onChange={e => setCaseId(e.target.value)} disabled={isAnalyzing}
              style={{ padding: '0.5rem', borderRadius: '6px', background: 'var(--bg-primary)', color: 'var(--text-primary)', border: '1px solid var(--border-color)', minWidth: '250px' }}>
              {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
            </select>
          </div>
          <textarea className="query-textarea" placeholder="Type your query here..." value={query} onChange={e => setQuery(e.target.value)} disabled={isAnalyzing} />
          <div className="query-footer">
            <div className="query-suggestions">
              {['Find communications about financial transfers.', 'Show unusual communication times.', 'Find messages involving a contact.'].map((s, i) => (
                <button key={i} className="suggestion-chip" onClick={() => setQuery(s)} disabled={isAnalyzing}><span className="truncate-text">{s}</span></button>
              ))}
            </div>
            <button className="btn-primary analyze-btn" onClick={handleAnalyze} disabled={isAnalyzing || !query.trim()}>
              {isAnalyzing ? <><Loader size={18} className="spin" style={{ animation: 'spin 2s linear infinite' }} /> Analyzing...</> : <><Search size={18} /> Analyze</>}
            </button>
          </div>
        </div>
      </Card>
    </div>
  );
};

export default QueryAnalyzer;
