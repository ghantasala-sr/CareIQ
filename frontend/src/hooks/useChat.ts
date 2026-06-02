import { useEffect, useMemo, useState } from "react";
import { clearMemory, fetchMemory, generateNote, submitQueryStream } from "../api/client";
import type { ChatMessage, MemorySnapshot, NoteResponse, NoteType, Role } from "../types";

export function useChat(role: Role, sessionId: string, userId: string) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [patientId, setPatientId] = useState("PT-001");
  const [loading, setLoading] = useState(false);
  const [lastTools, setLastTools] = useState<string[]>([]);
  const [memory, setMemory] = useState<MemorySnapshot | null>(null);
  const [note, setNote] = useState<NoteResponse | null>(null);
  const [noteLoading, setNoteLoading] = useState(false);

  // Rehydrate the transcript from persisted memory on load, so a page reload
  // (with the stable session_id) restores the conversation and active patient.
  useEffect(() => {
    let active = true;
    fetchMemory(sessionId)
      .then((snapshot) => {
        if (!active) return;
        setMemory(snapshot);
        if (snapshot.active_patient_id) setPatientId(snapshot.active_patient_id);
        if (snapshot.turns?.length) {
          setMessages(
            snapshot.turns.map((turn) => ({
              id: turn.query_id ?? crypto.randomUUID(),
              role: turn.role,
              content: turn.content
            }))
          );
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [sessionId]);

  async function send(query: string, overridePatientId?: string) {
    if (!query.trim()) return;
    const activePatient = overridePatientId ?? patientId;
    const userMessage: ChatMessage = { id: crypto.randomUUID(), role: "user", content: query };
    // Placeholder assistant message; deltas append to its content as they stream in.
    const assistantId = crypto.randomUUID();
    setMessages((current) => [
      ...current,
      userMessage,
      { id: assistantId, role: "assistant", content: "" }
    ]);
    setLoading(true);
    setLastTools(["clinical_knowledge", "payer_guidelines", ...(activePatient ? ["patient_context"] : [])]);
    try {
      await submitQueryStream(
        { query, user_role: role, patient_id: activePatient || null, session_id: sessionId, user_id: userId },
        {
          onDelta: (text) =>
            setMessages((current) =>
              current.map((m) => (m.id === assistantId ? { ...m, content: m.content + text } : m))
            ),
          onDone: (response) => {
            setLastTools(response.tools_called);
            if (response.memory) setMemory(response.memory);
            setMessages((current) =>
              current.map((m) =>
                m.id === assistantId ? { ...m, content: response.final_response, response } : m
              )
            );
          }
        }
      );
    } catch {
      setMessages((current) =>
        current.map((m) =>
          m.id === assistantId && !m.content
            ? { ...m, content: "Sorry — the response stream was interrupted. Please try again." }
            : m
        )
      );
    } finally {
      setLoading(false);
    }
  }

  async function refreshMemory() {
    setMemory(await fetchMemory(sessionId));
  }

  async function resetMemory() {
    const snapshot = await clearMemory(sessionId);
    setMemory(snapshot);
    setMessages([]);
  }

  // Switching patients starts a fresh context: clear the transcript and the
  // server-side session memory so the previous patient never leaks into answers.
  async function changePatient(nextPatientId: string) {
    if (nextPatientId === patientId) return;
    setPatientId(nextPatientId);
    setMessages([]);
    setLastTools([]);
    try {
      setMemory(await clearMemory(sessionId));
    } catch {
      setMemory(null);
    }
  }

  async function makeNote(noteType: NoteType) {
    setNoteLoading(true);
    try {
      setNote(await generateNote({ session_id: sessionId, patient_id: patientId || null, note_type: noteType, user_role: role }));
    } finally {
      setNoteLoading(false);
    }
  }

  function clearNote() {
    setNote(null);
  }

  return useMemo(
    () => ({ messages, setMessages, patientId, setPatientId, changePatient, loading, lastTools, memory, send, refreshMemory, resetMemory, note, noteLoading, makeNote, clearNote }),
    [messages, patientId, loading, lastTools, memory, note, noteLoading, role]
  );
}
