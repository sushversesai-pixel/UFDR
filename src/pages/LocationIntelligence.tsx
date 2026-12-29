import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { MapPin, AlertTriangle, Info } from 'lucide-react';
import { api } from '../api';
import type { CaseRow, LocationData, LocationEvent } from '../types';

// Offline equirectangular projection: no external map tiles or requests.
const project = (lat: number, lon: number) => ({
  x: ((lon + 180) / 360) * 1000,
  y: ((90 - lat) / 180) * 500,
});

const LocationIntelligence = () => {
  const [cases, setCases] = useState<CaseRow[]>([]);
  const [caseId, setCaseId] = useState('');
  const [data, setData] = useState<LocationData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const [source, setSource] = useState('');
  const [deviceId, setDeviceId] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [devices, setDevices] = useState<Array<{ id: number; name: string }>>([]);

  const [selected, setSelected] = useState<LocationEvent | null>(null);
  const [view, setView] = useState({ x: 0, y: 0, w: 1000, h: 500 });
  const dragRef = useRef<{ x: number; y: number; vx: number; vy: number } | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    api.cases.list().then(c => { setCases(c); if (c.length) setCaseId(c[0].case_id); }).catch(e => setError(e.message));
  }, []);

  useEffect(() => {
    if (!caseId) return;
    setDeviceId('');
    api.cases.devices(caseId).then(setDevices).catch(() => setDevices([]));
  }, [caseId]);

  useEffect(() => {
    if (!caseId) return;
    setLoading(true); setError(''); setSelected(null);
    api.locations(caseId, {
      source: source || undefined,
      device_id: deviceId || undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
    }).then(setData).catch(e => setError(e.message)).finally(() => setLoading(false));
  }, [caseId, source, deviceId, dateFrom, dateTo]);

  const points = useMemo(() => {
    if (!data) return [];
    return data.events.map(e => ({ ...e, ...project(e.latitude, e.longitude) }));
  }, [data]);

  const flagsByPair = useMemo(() => {
    const m = new Map<string, string>();
    data?.impossible_travel_flags.forEach(f => {
      m.set(`${f.from_record_id}-${f.to_record_id}`, f.note);
    });
    return m;
  }, [data]);

  const zoomBy = (factor: number, cx = view.x + view.w / 2, cy = view.y + view.h / 2) => {
    const nw = Math.min(1000, Math.max(50, view.w * factor));
    const nh = nw / 2;
    const nx = Math.max(0, Math.min(1000 - nw, cx - nw / 2));
    const ny = Math.max(0, Math.min(500 - nh, cy - nh / 2));
    setView({ x: nx, y: ny, w: nw, h: nh });
  };

  const onWheel = (e: React.WheelEvent<SVGSVGElement>) => {
    e.preventDefault();
    zoomBy(e.deltaY > 0 ? 1.15 : 0.87);
  };

  const svgPoint = (clientX: number, clientY: number) => {
    const svg = svgRef.current;
    if (!svg) return { x: 0, y: 0 };
    const rect = svg.getBoundingClientRect();
    return {
      x: view.x + ((clientX - rect.left) / rect.width) * view.w,
      y: view.y + ((clientY - rect.top) / rect.height) * view.h,
    };
  };

  const onMouseDown = (e: React.MouseEvent<SVGSVGElement>) => {
    const p = svgPoint(e.clientX, e.clientY);
    dragRef.current = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y };
    void p;
  };
  const onMouseMove = (e: React.MouseEvent<SVGSVGElement>) => {
    const d = dragRef.current;
    const svg = svgRef.current;
    if (!d || !svg) return;
    const rect = svg.getBoundingClientRect();
    const dx = ((e.clientX - d.x) / rect.width) * view.w;
    const dy = ((e.clientY - d.y) / rect.height) * view.h;
    setView(v => ({
      ...v,
      x: Math.max(0, Math.min(1000 - v.w, d.vx - dx)),
      y: Math.max(0, Math.min(500 - v.h, d.vy - dy)),
    }));
  };
  const onMouseUp = () => { dragRef.current = null; };

  return (
    <div style={{ display: 'grid', gap: '1rem' }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'end' }}>
        <div>
          <label htmlFor="loc-case" style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Case</label>
          <select id="loc-case" className="ui-select" value={caseId} onChange={e => setCaseId(e.target.value)}>
            {cases.map(c => <option key={c.id} value={c.case_id}>{c.case_id}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="loc-device" style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Device</label>
          <select id="loc-device" className="ui-select" value={deviceId} onChange={e => setDeviceId(e.target.value)}>
            <option value="">All devices</option>
            {devices.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="loc-source" style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Source</label>
          <input id="loc-source" className="ui-input" placeholder="e.g. GPS" value={source} onChange={e => setSource(e.target.value)} style={{ width: 120 }} />
        </div>
        <div>
          <label htmlFor="loc-from" style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>From (UTC)</label>
          <input id="loc-from" className="ui-input" placeholder="YYYY-MM-DD" value={dateFrom} onChange={e => setDateFrom(e.target.value)} style={{ width: 130 }} />
        </div>
        <div>
          <label htmlFor="loc-to" style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>To (UTC)</label>
          <input id="loc-to" className="ui-input" placeholder="YYYY-MM-DD" value={dateTo} onChange={e => setDateTo(e.target.value)} style={{ width: 130 }} />
        </div>
      </div>

      {error && <div style={{ color: 'var(--danger-color)' }}>{error}</div>}
      {loading && <p>Loading location events...</p>}

      {data && (
        <>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', alignItems: 'center' }}>
            <Badge variant="info">{data.total} mapped events</Badge>
            <Badge variant={data.impossible_travel_flags.length > 0 ? 'danger' : 'success'}>{data.impossible_travel_flags.length} impossible-travel flags</Badge>
            {data.invalid_coordinates > 0 && <Badge variant="warning">{data.invalid_coordinates} invalid coordinates skipped</Badge>}
            {data.missing_coordinates > 0 && <Badge variant="warning">{data.missing_coordinates} location records without coordinates</Badge>}
            {data.missing_timestamps > 0 && <Badge variant="warning">{data.missing_timestamps} events without timestamp skipped</Badge>}
          </div>

          <Card>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem', flexWrap: 'wrap', gap: '0.5rem' }}>
              <h3 style={{ margin: 0 }}>Offline Map Workspace</h3>
              <div style={{ display: 'flex', gap: '0.25rem' }}>
                <button className="btn-outline" onClick={() => zoomBy(0.7)} aria-label="Zoom in">+</button>
                <button className="btn-outline" onClick={() => zoomBy(1.4)} aria-label="Zoom out">−</button>
                <button className="btn-outline" onClick={() => setView({ x: 0, y: 0, w: 1000, h: 500 })}>Reset view</button>
              </div>
            </div>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: '0.5rem' }}>
              Simple equirectangular projection. Scroll to zoom, drag to pan, click a point to inspect. No coordinates are sent to any external map service.
            </p>
            <svg
              ref={svgRef}
              viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`}
              style={{ width: '100%', height: 420, background: 'var(--bg-primary)', border: '1px solid var(--border-color)', borderRadius: 8, cursor: 'grab', userSelect: 'none' }}
              onWheel={onWheel}
              onMouseDown={onMouseDown}
              onMouseMove={onMouseMove}
              onMouseUp={onMouseUp}
              onMouseLeave={onMouseUp}
              role="img"
              aria-label="Offline map of location events"
            >
              {/* Graticule */}
              {[-150, -100, -50, 0, 50, 100, 150].map(lon => (
                <line key={`lon${lon}`} x1={((lon + 180) / 360) * 1000} y1={0} x2={((lon + 180) / 360) * 1000} y2={500} stroke="var(--border-color)" strokeWidth={0.6} />
              ))}
              {[-60, -30, 0, 30, 60].map(lat => (
                <line key={`lat${lat}`} x1={0} y1={((90 - lat) / 180) * 500} x2={1000} y2={((90 - lat) / 180) * 500} stroke="var(--border-color)" strokeWidth={0.6} />
              ))}
              <line x1={0} y1={250} x2={1000} y2={250} stroke="var(--text-secondary)" strokeWidth={0.8} strokeDasharray="4 4" />

              {/* Transitions */}
              {data.transitions.map((t, i) => {
                const a = t.from ? project(t.from[0], t.from[1]) : null;
                const b = t.to ? project(t.to[0], t.to[1]) : null;
                if (!a || !b) return null;
                const flagged = !!t.impossible_travel_flag;
                return (
                  <line
                    key={`tr${i}`}
                    x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                    stroke={flagged ? 'var(--danger-color)' : 'var(--accent-color)'}
                    strokeWidth={flagged ? 2.2 : 1.2}
                    strokeDasharray={flagged ? '6 3' : undefined}
                    opacity={flagged ? 1 : 0.5}
                  />
                );
              })}

              {/* Points */}
              {points.map((p) => {
                const isSel = selected?.record_id === p.record_id;
                return (
                  <g key={p.record_id} onClick={() => setSelected(p)} style={{ cursor: 'pointer' }}>
                    <circle
                      cx={p.x} cy={p.y}
                      r={isSel ? 9 : 5.5}
                      fill={isSel ? 'var(--warning-color)' : p.timezone_assumed ? 'var(--warning-color)' : 'var(--accent-color)'}
                      stroke="#fff"
                      strokeWidth={1.2}
                    >
                      <title>{`Record #${p.record_id} • ${p.location_name || 'Unknown place'} • ${p.timestamp_utc}`}</title>
                    </circle>
                  </g>
                );
              })}
            </svg>
            <div style={{ display: 'flex', gap: '1rem', marginTop: '0.5rem', fontSize: '0.75rem', color: 'var(--text-secondary)', flexWrap: 'wrap' }}>
              <span><span style={{ color: 'var(--accent-color)' }}>●</span> Verified timezone</span>
              <span><span style={{ color: 'var(--warning-color)' }}>●</span> Timezone assumed UTC</span>
              <span><span style={{ color: 'var(--danger-color)' }}>— —</span> Impossible-travel transition</span>
            </div>
          </Card>

          <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr)', gap: '1rem' }}>
            <Card>
              <h3 style={{ marginTop: 0 }}>Selected Event</h3>
              {!selected && <p style={{ color: 'var(--text-secondary)' }}>Click a point on the map or a row below to inspect it.</p>}
              {selected && (
                <div style={{ fontSize: '0.85rem', display: 'grid', gap: '0.3rem' }}>
                  <div><strong>Record</strong> #{selected.record_id} • Evidence #{selected.evidence_id}</div>
                  <div><strong>File</strong> {selected.evidence_filename || '—'} • {selected.evidence_sha256?.slice(0, 16) || '—'}...</div>
                  <div><strong>Time (UTC)</strong> {selected.timestamp_utc}{selected.timezone_assumed ? ' (assumed UTC; source had no timezone)' : ''}</div>
                  <div><strong>Original time</strong> {selected.timestamp_original || '—'}</div>
                  <div><strong>Coordinates</strong> {selected.latitude}, {selected.longitude}</div>
                  <div><strong>Place</strong> {selected.location_name || '—'}</div>
                  <div><strong>Source</strong> {selected.source} • {selected.source_locator}</div>
                  <div><strong>Content</strong> {selected.content}</div>
                </div>
              )}
            </Card>

            <Card>
              <h3 style={{ marginTop: 0, display: 'flex', alignItems: 'center', gap: '0.4rem' }}><AlertTriangle size={16} /> Impossible Travel Flags</h3>
              {data.impossible_travel_flags.length === 0 && <p style={{ color: 'var(--text-secondary)' }}>No transitions exceed the plausibility threshold.</p>}
              {data.impossible_travel_flags.map(f => (
                <div key={`${f.from_record_id}-${f.to_record_id}`} style={{ padding: '0.5rem 0', borderBottom: '1px solid var(--border-color)', fontSize: '0.85rem' }}>
                  <div><strong>Records #{f.from_record_id} → #{f.to_record_id}</strong>: {f.distance_km} km in {f.hours} h ({f.speed_kmh} km/h, threshold {f.threshold_kmh} km/h)</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                    Evidence #{f.from_evidence_id} ({f.from_source_locator}) → #{f.to_evidence_id} ({f.to_source_locator})
                  </div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>{f.note}</div>
                </div>
              ))}
              {flagsByPair.size > 0 && <p style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)', marginTop: '0.5rem' }}>Flags are leads, not proof. Check original timestamps, timezone data, and device attribution before conclusions.</p>}
            </Card>
          </div>

          <Card>
            <h3 style={{ marginTop: 0 }}>Transitions ({data.transitions.length})</h3>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.8rem' }}>
                <thead>
                  <tr style={{ textAlign: 'left', color: 'var(--text-secondary)' }}>
                    <th style={{ padding: '0.25rem' }}>From</th><th style={{ padding: '0.25rem' }}>To</th>
                    <th style={{ padding: '0.25rem' }}>Distance (km)</th><th style={{ padding: '0.25rem' }}>Hours</th>
                    <th style={{ padding: '0.25rem' }}>Speed (km/h)</th><th style={{ padding: '0.25rem' }}>Flag</th>
                  </tr>
                </thead>
                <tbody>
                  {data.transitions.map((t, i) => (
                    <tr key={i} style={{ borderTop: '1px solid var(--border-color)' }}>
                      <td style={{ padding: '0.25rem' }}>#{t.from_record_id}</td>
                      <td style={{ padding: '0.25rem' }}>#{t.to_record_id}</td>
                      <td style={{ padding: '0.25rem' }}>{t.distance_km}</td>
                      <td style={{ padding: '0.25rem' }}>{t.hours}</td>
                      <td style={{ padding: '0.25rem' }}>{t.speed_kmh ?? '—'}</td>
                      <td style={{ padding: '0.25rem' }}>
                        {t.same_timestamp ? <Badge variant="info">same timestamp</Badge> : t.impossible_travel_flag ? <Badge variant="danger">impossible travel</Badge> : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card>
            <h3 style={{ marginTop: 0, display: 'flex', alignItems: 'center', gap: '0.4rem' }}><MapPin size={16} /> Mapped Events ({data.events.length})</h3>
            <div style={{ display: 'grid', gap: '0.4rem', maxHeight: 320, overflowY: 'auto' }}>
              {data.events.map(ev => (
                <button
                  key={ev.record_id}
                  onClick={() => setSelected(ev)}
                  style={{ textAlign: 'left', padding: '0.5rem', border: '1px solid var(--border-color)', borderRadius: 6, background: selected?.record_id === ev.record_id ? 'var(--bg-tertiary)' : 'transparent', color: 'var(--text-primary)' }}
                >
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{ev.timestamp_utc} • {ev.source} • record #{ev.record_id}</div>
                  <div>{ev.location_name || ev.content}</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>{ev.latitude}, {ev.longitude}</div>
                </button>
              ))}
            </div>
          </Card>

          <Card>
            <h3 style={{ marginTop: 0, display: 'flex', alignItems: 'center', gap: '0.4rem' }}><Info size={16} /> Methodology & Limits</h3>
            <ul style={{ paddingLeft: '1.25rem', fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
              {Object.entries(data.methodology).map(([k, v]) => <li key={k}><strong>{k}:</strong> {v}</li>)}
            </ul>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>{data.coordinates_note}</p>
          </Card>
        </>
      )}
    </div>
  );
};

export default LocationIntelligence;
