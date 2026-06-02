import axios from "axios";
import type { AgentResponse, AuditSummary, DashboardSummary, MemorySnapshot, NoteResponse, NoteType, Patient, Role } from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

export async function generateNote(input: {
  session_id: string;
  patient_id?: string | null;
  note_type: NoteType;
  user_role: Role;
}): Promise<NoteResponse> {
  const { data } = await axios.post<NoteResponse>(`${API_BASE}/notes/generate`, {
    session_id: input.session_id,
    patient_id: input.patient_id || null,
    note_type: input.note_type,
    user_role: input.user_role
  });
  return data;
}

export async function fetchPatients(): Promise<Patient[]> {
  const { data } = await axios.get<Patient[]>(`${API_BASE}/patients`);
  return data;
}

export async function fetchPatient(patientId: string): Promise<Patient> {
  const { data } = await axios.get<Patient>(`${API_BASE}/patients/${patientId}`);
  return data;
}

export async function submitQuery(input: {
  query: string;
  user_role: Role;
  patient_id?: string | null;
  session_id: string;
  user_id: string;
}): Promise<AgentResponse> {
  const { data } = await axios.post<AgentResponse>(`${API_BASE}/query`, {
    query: input.query,
    user_role: input.user_role,
    patient_id: input.patient_id || null,
    session_id: input.session_id,
    user_id: input.user_id,
    mode: "ask"
  });
  return data;
}

export interface StreamHandlers {
  onDelta: (text: string) => void;
  onDone: (response: AgentResponse) => void;
  onError?: (error: unknown) => void;
}

// Streams /query/stream as Server-Sent Events. POST bodies can't use EventSource,
// so we read the response stream and parse `event:`/`data:` frames by hand.
export async function submitQueryStream(
  input: { query: string; user_role: Role; patient_id?: string | null; session_id: string; user_id: string },
  handlers: StreamHandlers
): Promise<void> {
  const response = await fetch(`${API_BASE}/query/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query: input.query,
      user_role: input.user_role,
      patient_id: input.patient_id || null,
      session_id: input.session_id,
      user_id: input.user_id,
      mode: "ask"
    })
  });

  if (!response.ok || !response.body) {
    const error = new Error(`Stream failed: ${response.status}`);
    handlers.onError?.(error);
    throw error;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? ""; // keep the trailing partial frame
      for (const frame of frames) dispatchFrame(frame, handlers);
    }
    if (buffer.trim()) dispatchFrame(buffer, handlers);
  } catch (error) {
    handlers.onError?.(error);
    throw error;
  }
}

function dispatchFrame(frame: string, handlers: StreamHandlers) {
  let event = "message";
  const dataLines: string[] = [];
  for (const line of frame.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
  }
  if (dataLines.length === 0) return;
  const parsed = JSON.parse(dataLines.join("\n"));
  if (event === "delta") handlers.onDelta(parsed.text ?? "");
  else if (event === "done") handlers.onDone(parsed as AgentResponse);
}

export async function fetchDashboard(role: Role): Promise<DashboardSummary> {
  const { data } = await axios.get<DashboardSummary>(`${API_BASE}/dashboard`, {
    params: { user_role: role }
  });
  return data;
}

export async function fetchAudit(): Promise<AuditSummary> {
  const { data } = await axios.get<AuditSummary>(`${API_BASE}/audit`);
  return data;
}

export async function fetchMemory(sessionId: string): Promise<MemorySnapshot> {
  const { data } = await axios.get<MemorySnapshot>(`${API_BASE}/memory/${sessionId}`);
  return data;
}

export async function clearMemory(sessionId: string): Promise<MemorySnapshot> {
  const { data } = await axios.delete<MemorySnapshot>(`${API_BASE}/memory/${sessionId}`);
  return data;
}
