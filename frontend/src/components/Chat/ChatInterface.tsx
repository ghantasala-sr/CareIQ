import { FileText, Globe, Loader2, Send, UserRound } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { ChatMessage, NoteResponse, NoteType, Role } from "../../types";
import type { MemorySnapshot } from "../../types";
import PatientSelector from "../Patient/PatientSelector";
import MemoryPanel from "./MemoryPanel";
import MessageRenderer from "./MessageRenderer";
import NotePanel from "./NotePanel";

const NOTE_OPTIONS: Array<{ value: NoteType; label: string }> = [
  { value: "soap", label: "SOAP note" },
  { value: "visit_summary", label: "Visit summary" },
  { value: "patient_summary", label: "Patient summary" },
  { value: "prior_auth_letter", label: "Prior-auth letter" }
];

const ROLE_CAPABILITY: Record<Role, string> = {
  clinician: "Clinician workspace · patient-level clinical decision support, dosing, and payer documentation.",
  care_coordinator: "Care Coordinator workspace · outreach priorities, call prep, scheduling, and escalation."
};

interface ChatInterfaceProps {
  role: Role;
  messages: ChatMessage[];
  patientId: string;
  setPatientId: (patientId: string) => void;
  loading: boolean;
  send: (query: string, overridePatientId?: string) => Promise<void>;
  preloadedQuery?: string;
  memory: MemorySnapshot | null;
  refreshMemory: () => void;
  resetMemory: () => void;
  note: NoteResponse | null;
  noteLoading: boolean;
  makeNote: (noteType: NoteType) => void;
  clearNote: () => void;
}

export default function ChatInterface({ role, messages, patientId, setPatientId, loading, send, preloadedQuery, memory, refreshMemory, resetMemory, note, noteLoading, makeNote, clearNote }: ChatInterfaceProps) {
  const [query, setQuery] = useState(preloadedQuery ?? "What should I consider when adjusting this patient's diabetes management?");
  const [noteType, setNoteType] = useState<NoteType>("soap");
  // Empty patientId == general (non-patient) scope. Remember the last patient so the
  // user can toggle back without re-searching.
  const [lastPatient, setLastPatient] = useState(patientId || "PT-001");
  const isGeneral = !patientId;

  useEffect(() => {
    if (preloadedQuery) setQuery(preloadedQuery);
  }, [preloadedQuery]);

  useEffect(() => {
    if (patientId) setLastPatient(patientId);
  }, [patientId]);

  // Switching scope clears the conversation/context (setPatientId == changePatient).
  function selectScope(general: boolean) {
    if (general === isGeneral) return;
    setPatientId(general ? "" : lastPatient || "PT-001");
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const submitted = query;
    setQuery("");
    await send(submitted);
  }

  // Selecting a suggested follow-up submits it directly.
  async function handleFollowUp(followUp: string) {
    if (loading) return;
    setQuery("");
    await send(followUp);
  }

  return (
    <section className="soft-panel grid min-h-[680px] rounded-lg">
      <div className="border-b border-line p-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-lg font-semibold text-ink">Ask</h2>
            <p className="text-sm text-slate-600">{ROLE_CAPABILITY[role]}</p>
          </div>
          <div className="flex rounded-md border border-line bg-white p-1" aria-label="Query scope">
            <button
              type="button"
              onClick={() => selectScope(false)}
              className={`flex h-9 items-center gap-2 rounded px-3 text-sm font-medium transition ${
                !isGeneral ? "bg-blue-50 text-blue-700" : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              <UserRound size={16} aria-hidden />
              Patient
            </button>
            <button
              type="button"
              onClick={() => selectScope(true)}
              className={`flex h-9 items-center gap-2 rounded px-3 text-sm font-medium transition ${
                isGeneral ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              <Globe size={16} aria-hidden />
              General
            </button>
          </div>
        </div>
      </div>

      <div className="grid gap-4 p-4 xl:grid-cols-[minmax(0,1fr)_300px]">
        <div className="grid content-start gap-4">
        {messages.length === 0 ? (
          <div className="rounded-lg border border-dashed border-line bg-slate-50 p-6 text-sm text-slate-600">
            {isGeneral
              ? "General clinical & payer Q&A — no patient context. Ask about guidelines, coverage rules, or documentation requirements."
              : "Select a patient, then run the diabetes query, the MRI prior-auth query, or the metformin uncertainty query."}
          </div>
        ) : null}
        {messages.map((message) => (
          <article key={message.id} className={`fade-in rounded-lg ${message.role === "user" ? "ml-auto max-w-2xl bg-ink p-4 text-white" : "mr-auto w-full bg-white p-4 text-ink"}`}>
            {message.role === "user" ? (
              <p>{message.content}</p>
            ) : message.response ? (
              <MessageRenderer response={message.response} onFollowUp={handleFollowUp} />
            ) : message.content ? (
              <div className="prose-careiq leading-7 text-slate-800">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
                <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse bg-ocean align-middle" aria-hidden />
              </div>
            ) : (
              <p className="text-sm text-slate-500">Synthesizing response…</p>
            )}
          </article>
        ))}
        </div>
        <div className="grid content-start gap-4">
          {isGeneral ? <GeneralScopeCard /> : <PatientSelector value={patientId} onChange={setPatientId} />}
          <MemoryPanel memory={memory} onRefresh={refreshMemory} onClear={resetMemory} />
        </div>
      </div>

      {messages.length > 0 ? (
        <div className="flex flex-wrap items-center gap-2 border-t border-line px-4 pt-3 text-sm">
          <FileText size={15} className="text-slate-400" aria-hidden />
          <span className="text-slate-500">Generate a note:</span>
          <select
            value={noteType}
            onChange={(event) => setNoteType(event.target.value as NoteType)}
            className="h-8 rounded-md border border-line bg-white px-2 text-sm text-ink outline-none focus:border-ocean"
          >
            {NOTE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => makeNote(noteType)}
            disabled={noteLoading}
            className="inline-flex items-center gap-2 rounded-md border border-line bg-white px-3 py-1.5 font-medium text-slate-700 transition hover:border-ocean hover:text-ocean disabled:opacity-50"
          >
            {noteLoading ? <Loader2 size={14} className="animate-spin" /> : <FileText size={14} />}
            {noteLoading ? "Drafting…" : "Generate"}
          </button>
        </div>
      ) : null}

      <form onSubmit={handleSubmit} className="mt-auto flex gap-3 border-t border-line p-4">
        <textarea
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          rows={2}
          className="min-h-12 flex-1 resize-none rounded-md border border-line bg-white px-3 py-2 text-sm outline-none focus:border-ocean"
          placeholder={isGeneral ? "Ask a general clinical or payer question..." : "Ask a clinical question..."}
        />
        <button type="submit" disabled={loading} className="grid h-12 w-12 place-items-center rounded-md bg-ocean text-white transition hover:bg-blue-700 disabled:opacity-50" title="Send">
          <Send size={18} aria-hidden />
        </button>
      </form>

      {note ? <NotePanel note={note} onClose={clearNote} /> : null}
    </section>
  );
}

function GeneralScopeCard() {
  return (
    <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-4">
      <div className="flex items-center gap-2 text-sm font-semibold text-indigo-800">
        <Globe size={16} aria-hidden />
        General query
      </div>
      <p className="mt-2 text-xs leading-5 text-indigo-900/80">
        Not tied to a patient. Answers draw on clinical guidelines and payer-policy sources only —
        no PHI or patient record is used. Switch to <strong>Patient</strong> for record-specific guidance.
      </p>
    </div>
  );
}
