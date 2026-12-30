import React, { useEffect, useState } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { ShieldAlert } from 'lucide-react';
import { api } from '../api';
import type { AssistantAnswer, SearchResponse } from '../types';

const AnalysisResults = () => {
  const [params] = useSearchParams();
  const q = params.get('q') || '';
  const caseId = params.get('case') || '';
  const [data, setData] = useState<SearchResponse | null>(null);
  const [assistant, setAssistant] = useState<AssistantAnswer | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!q || !caseId) return;
    setLoading(true); setError('');
    Promise.all([
      api.search(caseId, { q, limit: '20' }),
      api.assistant.ask(caseId, q),
    ]).then(([s, a]) => { setData(s); setAssistant(a); })
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, [q, caseId]);

  if (!q || !caseId) return <div style={{ padding: '2rem' }}>No query. <Link to="/query" style={{ color: 'var(--accent-color)' }}>Use Query Analyzer</Link>.</div>;
  if (loading) return <div style={{ padding: '2rem' }}>Analyzing...</div>;
  if (error) return <div style={{ padding: '2rem', color: 'var(--danger-color)' }}>{error}</div>;

  return (
    <div style={{ display: 'grid', gap: '1rem' }}>
      <div>
        <h2 style={{ margin: '0 0 0.25rem' }}>Analysis Results</h2>
        <p style={{ color: 'var(--text-secondary)', margin: 0 }}>
          Query: "{q}" • Case: {caseId} • Retrieval: {data?.ai_mode} • {data?.execution_time_ms} ms • {data?.ranking}
        </p>
      </div>

      {assistant && (
        <Card>
          <h3 style={{ marginTop: 0 }}>Assistant ({assistant.mode})</h3>
          <div style={{ whiteSpace: 'pre-wrap' }}>{assistant.answer}</div>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{assistant.uncertainty}</p>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>{assistant.notice}</p>
          {assistant.insufficient_evidence && <p style={{ color: 'var(--warning-color)' }}>Insufficient supporting evidence was found for this conclusion.</p>}
          {assistant.prompt_injection_flagged > 0 && (
            <p style={{ color: 'var(--warning-color)', display: 'flex', gap: '0.25rem', alignItems: 'center' }}>
              <ShieldAlert size={14} /> {assistant.prompt_injection_flagged} record(s) contained instruction-like text. It was removed and not followed.
            </p>
          )}
        </Card>
      )}

      {assistant && assistant.citations.length > 0 && (
        <Card>
          <h3 style={{ marginTop: 0 }}>Citations ({assistant.citations.length})</h3>
          <div style={{ display: 'grid', gap: '0.5rem' }}>
            {assistant.citations.map(c => (
              <div key={c.record_id} style={{ borderTop: '1px solid var(--border-color)', paddingTop: '0.4rem', fontSize: '0.85rem' }}>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                  Record #{c.record_id} • Evidence #{c.evidence_id} • {c.source} • {c.source_locator} • score {c.relevance_score}
                  {c.prompt_injection_flagged ? ' • instruction-like text removed' : ''}
                </div>
                <div>{c.snippet}</div>
              </div>
            ))}
          </div>
        </Card>
      )}

      <div>
        <h3>Matching Evidence ({data?.returned}/{data?.total})</h3>
        <div style={{ display: 'grid', gap: '0.5rem' }}>
          {data?.results?.map(r => (
            <Card key={r.id}>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.5rem' }}>
                <div style={{ minWidth: 0 }}>
                  <Badge variant="info">{r.record_type}</Badge>{' '}
                  <span style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>
                    {r.timestamp_utc || 'no timestamp'} • {r.source} • score {r.relevance_score} • {r.match_type} • evidence #{r.evidence_id}
                  </span>
                  <p style={{ margin: '0.25rem 0' }}>{r.content}</p>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                    {r.sender || '—'} → {r.recipient || '—'}
                    {r.timezone_assumed ? ' • timezone assumed UTC' : ''}
                  </div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>{r.match_explanation}</div>
                </div>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)', flexShrink: 0 }}>#{r.id}</span>
              </div>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
};

export default AnalysisResults;
