export type Role = "clinician" | "care_coordinator";
export type Mode = "ask" | "surface" | "audit";
export type ConfidenceTier = "verified" | "partial" | "insufficient";
export type VizType = "bar" | "line" | "progress" | "scorecard" | "table" | "text" | "vitals_trend";

export interface Citation {
  source_name: string;
  doc_id: string;
  last_updated: string;
}

export interface Medication {
  name: string;
  dose: string;
  frequency: string;
}

export interface SourcePassage {
  source_name: string;
  doc_id: string;
  cited_text: string;
}

export interface Calculation {
  name: string;
  inputs: Record<string, any>;
  result: string;
  detail?: string | null;
  source?: string | null;
}

export type NoteType = "soap" | "visit_summary" | "patient_summary" | "prior_auth_letter";

export interface NoteResponse {
  note_type: string;
  title: string;
  content: string;
  patient_id?: string | null;
  generated_at: string;
  generation_provider: string;
}

export interface Patient {
  patient_id: string;
  age: number;
  gender: string;
  conditions: string[];
  current_medications: Medication[];
  recent_labs: Record<string, string | number>;
  last_visit_date: string;
  insurance_type: string;
  risk_score: "low" | "medium" | "high" | "critical";
}

export interface CareGap {
  gap_id: string;
  patient_id: string;
  patient_age: number;
  conditions: string[];
  gap_type: string;
  risk_score: "low" | "medium" | "high" | "critical";
  assigned_coordinator: string;
  priority: "routine" | "urgent" | "critical";
  suggested_action: string;
  days_overdue: number;
  medication?: string | null;
  days_since_last_fill?: number | null;
  days_since_discharge?: number | null;
  lab_flagged?: string | null;
}

export interface AgentResponse {
  query_id: string;
  mode: "ask" | "surface" | "dashboard";
  final_response: string;
  clinical_answer?: string | null;
  payer_guidance?: string | null;
  care_gaps?: CareGap[] | null;
  insights: string[];
  viz_type: VizType;
  viz_config?: Record<string, any> | null;
  confidence_tier: ConfidenceTier;
  confidence_reason: string;
  citations: Citation[];
  suggested_queries: string[];
  action_required: boolean;
  pending_action?: Record<string, any> | null;
  tools_called: string[];
  phi_detected: boolean;
  response_time_ms: number;
  safety_notice?: string | null;
  guardrails_applied: string[];
  blocked: boolean;
  source_passages: SourcePassage[];
  calculations: Calculation[];
  grounding_score?: number | null;
  unsupported_claims: string[];
  memory?: MemorySnapshot | null;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  response?: AgentResponse;
}

export interface DashboardSummary {
  total_flagged: number;
  critical: number;
  urgent: number;
  routine: number;
  by_gap_type: Record<string, number>;
  by_priority: Record<string, number>;
  care_gaps: CareGap[];
  updated_at: string;
  role: Role;
  restricted: boolean;
}

export interface MemoryTurn {
  role: "user" | "assistant";
  content: string;
  patient_id?: string | null;
  query_id?: string | null;
  timestamp: string;
}

export interface MemorySnapshot {
  session_id: string;
  active_patient_id?: string | null;
  turn_count: number;
  turns: MemoryTurn[];
}

export interface AuditRecord {
  query_id: string;
  timestamp: string;
  user_id: string;
  user_role: string;
  query_text: string;
  mode: string;
  patient_id?: string | null;
  namespaces_queried: string[];
  chunks_retrieved: number;
  patient_context_used: boolean;
  confidence_tier: ConfidenceTier;
  phi_detected_in_query: boolean;
  tools_called: string[];
  response_time_ms: number;
  session_id: string;
}

export interface AuditSummary {
  total_queries: number;
  phi_events: number;
  verified: number;
  partial: number;
  insufficient: number;
  average_response_time_ms: number;
  records: AuditRecord[];
}
