import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { api } from '../api';

const AnalysisResults = () => {
  const [params] = useSearchParams();
  const q = params.get('q') || '';
  const caseId = params.get('case') || '';
  const [data, setData] = useState<any>(null);
  const [assistant, setAssistant] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!q || !caseId) return;
    setLoading(true);
    Promise.all([
      api.search(caseId, { q, limit: '20' }),
      api.assistant.ask(caseId, q),
    ]).then(([s, a]) => { setData(s); setAssistant(a); }).catch(e => setError(e.message)).finally(() => setLoading(false));
  }, [q, caseId]);

  if (!q || !caseId) return <div style={{ padding: '2rem' }}>No query. Use Query Analyzer.</div>;
  if (loading) return <div style={{ padding: '2rem' }}>Analyzing...</div>;
  if (error) return <div style={{ padding: '2rem', color: 'var(--danger-color)' }}>{error}</div>;

  return (
    <div style={{ padding: '1rem' }}>
      <h2>Analysis Results</h2>
      <p style={{ color: 'var(--text-secondary)' }}>Query: "{q}" • Case: {caseId} • Mode: {data?.ai_mode} • {data?.execution_time_ms} ms</p>

      {assistant && (
        <Card style={{ marginBottom: '1rem' }}>
          <h3>AI Assistant ({assistant.mode})</h3>
          <p style={{ whiteSpace: 'pre-wrap' }}>{assistant.answer}</p>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>{assistant.uncertainty}</p>
          {assistant.insufficient_evidence && <p style={{ color: 'var(--danger-color)' }}>Insufficient supporting evidence was found for this conclusion.</p>}
        </Card>
      )}

      <h3>Matching Evidence ({data?.returned}/{data?.total})</h3>
      <div style={{ display: 'grid', gap: '0.5rem' }}>
        {data?.results?.map((r: any) => (
          <Card key={r.id}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <div style={{ flex: 1 }}>
                <Badge variant="info">{r.record_type}</Badge> <span style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>{r.timestamp_utc || 'no timestamp'} • {r.source} • score {r.relevance_score} • {r.match_type}</span>
                <p style={{ margin: '0.25rem 0' }}>{r.content}</p>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{r.sender} → {r.recipient}</div>
              </div>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>#{r.id}</span>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
};

export default AnalysisResults;
