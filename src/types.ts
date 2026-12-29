export interface Me {
  id: number;
  email: string;
  full_name: string;
  role: 'admin' | 'investigator' | 'analyst' | 'visitor' | string;
}

export interface AuthConfig {
  allow_self_registration: boolean;
  demo_mode: boolean;
  environment: string;
}

export interface CaseRow {
  id: number;
  case_id: string;
  title: string;
  description: string;
  status: string;
  priority: string;
  owner_id: number;
  archived: boolean;
  created_at: string;
  updated_at: string;
  device_count: number;
  evidence_count: number;
  record_count: number;
}

export interface DashboardStats {
  case_count: number;
  active_case_count: number;
  evidence_count: number;
  record_count: number;
  pending_anomalies: number;
  confirmed_anomalies: number;
}

export interface EvidenceRow {
  id: number;
  filename: string;
  file_type: string;
  file_size: number;
  sha256: string;
  upload_timestamp: string;
  uploader_id: number;
  case_id: string;
  device_id: number | null;
  integrity_status: string;
  processing_status: string;
  processing_error: string | null;
  record_count: number;
  source_format: string;
  duplicate_of: number | null;
}

export interface VerifyResult {
  evidence_id: number;
  stored_hash: string;
  current_hash: string | null;
  intact: boolean;
}

export interface RecordRow {
  id: number;
  evidence_id: number;
  record_type: string;
  source: string;
  sender: string | null;
  recipient: string | null;
  content: string | null;
  timestamp_original: string | null;
  timestamp_utc: string | null;
  timezone: string | null;
  location: Record<string, unknown>;
  source_locator: string | null;
  entities: Array<{ type?: string; value?: string }>;
}

export interface SearchResult {
  id: number;
  evidence_id: number;
  record_type: string;
  source: string;
  sender: string | null;
  recipient: string | null;
  content: string | null;
  timestamp_utc: string | null;
  timestamp_original: string | null;
  timezone: string | null;
  timezone_assumed: boolean;
  source_locator: string;
  relevance_score: number;
  keyword_score: number | null;
  semantic_score: number | null;
  match_type: string;
  match_explanation: string;
}

export interface SearchResponse {
  query: string | null;
  total: number;
  returned: number;
  results: SearchResult[];
  execution_time_ms: number;
  ai_mode: string;
  semantic_used: boolean;
  ranking: string;
}

export interface Citation {
  record_id: number;
  evidence_id: number;
  timestamp: string | null;
  timestamp_original?: string | null;
  timezone?: string | null;
  source: string;
  source_locator: string;
  record_type: string;
  snippet: string;
  relevance_score: number;
  prompt_injection_flagged: boolean;
}

export interface AssistantAnswer {
  question: string;
  mode: string;
  ai_mode: string;
  answer: string;
  insufficient_evidence: boolean;
  citations: Citation[];
  prompt_injection_flagged: number;
  uncertainty: string;
  notice: string;
  retrieval: { total_results: number; returned: number; execution_time_ms: number };
}

export interface AuditEventRow {
  id: number;
  case_id?: number | null;
  event_type: string;
  actor_id: number | null;
  target_type: string | null;
  target_id: string | number | null;
  timestamp: string;
  details: Record<string, unknown>;
  prev_hash?: string;
  event_hash?: string;
}

export interface LocationEvent {
  record_id: number;
  evidence_id: number;
  evidence_sha256: string | null;
  evidence_filename: string | null;
  device_id: number | null;
  timestamp_utc: string;
  timestamp_original: string | null;
  timezone_assumed: boolean;
  latitude: number;
  longitude: number;
  location_name: string;
  source: string;
  record_type: string;
  content: string;
  source_locator: string;
}

export interface LocationTransition {
  from_record_id: number;
  to_record_id: number;
  from?: [number, number];
  to?: [number, number];
  distance_km: number;
  hours: number;
  speed_kmh: number | null;
  impossible_travel_flag?: boolean;
  same_timestamp?: boolean;
  timezone_assumed?: boolean;
  note?: string;
}

export interface LocationFlag {
  from_record_id: number;
  to_record_id: number;
  from_evidence_id: number;
  to_evidence_id: number;
  from_source_locator: string;
  to_source_locator: string;
  distance_km: number;
  hours: number;
  speed_kmh: number;
  threshold_kmh: number;
  note: string;
}

export interface LocationData {
  total: number;
  events: LocationEvent[];
  transitions: LocationTransition[];
  impossible_travel_flags: LocationFlag[];
  invalid_coordinates: number;
  missing_coordinates: number;
  missing_timestamps: number;
  methodology: Record<string, string>;
  coordinates_note: string;
}

export interface ReportRow {
  id: number;
  filename: string;
  format: string;
  report_type?: string;
  file_hash: string;
  size_bytes: number;
  created_at: string;
}

export interface UserRow {
  id: number;
  email: string;
  full_name: string;
  role: string;
  is_active?: boolean;
  created_at?: string;
}

export interface SystemStatus {
  app: string;
  version: string;
  environment: string;
  ai_mode: string;
  lightweight_mode: boolean;
  demo_mode: boolean;
  allow_self_registration: boolean;
  encryption_at_rest: boolean;
  database_kind: string;
  counts: Record<string, number>;
  storage_bytes: { data: number; uploads: number; vector_index: number };
  limits: Record<string, number>;
  audit_chain: { valid: boolean; event_count: number; broken_event_ids: number[] };
  security_notes: string[];
}
