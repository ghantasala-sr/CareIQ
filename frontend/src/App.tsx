import { useMemo, useState } from "react";
import ChatInterface from "./components/Chat/ChatInterface";
import AuditDashboard from "./components/Audit/AuditDashboard";
import AlertFeed from "./components/Dashboard/AlertFeed";
import CareGapDashboard from "./components/Dashboard/CareGapDashboard";
import Header from "./components/Layout/Header";
import ToolTransparency from "./components/ToolPanel/ToolTransparency";
import { useChat } from "./hooks/useChat";
import { useDashboard } from "./hooks/useDashboard";
import { useAudit } from "./hooks/useAudit";
import type { CareGap, Mode, Role } from "./types";

const USER_ID = "demo-user-001";

export default function App() {
  const [role, setRole] = useState<Role>("clinician");
  const [mode, setMode] = useState<Mode>("ask");
  const [preloadedQuery, setPreloadedQuery] = useState<string | undefined>();
  const sessionId = useMemo(() => {
    const KEY = "careiq_session_id";
    let id = localStorage.getItem(KEY);
    if (!id) {
      id = crypto.randomUUID();
      localStorage.setItem(KEY, id);
    }
    return id;
  }, []);
  const chat = useChat(role, sessionId, USER_ID);
  const dashboard = useDashboard(role);
  const audit = useAudit(mode === "audit");

  function handleRoleChange(nextRole: Role) {
    setRole(nextRole);
    chat.setMessages([]);
  }

  function handleSelectGap(gap: CareGap) {
    setMode("ask");
    chat.changePatient(gap.patient_id);
    setPreloadedQuery("What do I need to know before calling this patient?");
  }

  return (
    <div className="min-h-screen bg-mist text-ink">
      <Header role={role} mode={mode} onRoleChange={handleRoleChange} onModeChange={setMode} />
      <main className="mx-auto grid max-w-7xl gap-5 px-5 py-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div>
          {mode === "ask" ? (
            <ChatInterface
              role={role}
              messages={chat.messages}
              patientId={chat.patientId}
              setPatientId={chat.changePatient}
              loading={chat.loading}
              send={chat.send}
              preloadedQuery={preloadedQuery}
              memory={chat.memory}
              refreshMemory={chat.refreshMemory}
              resetMemory={chat.resetMemory}
              note={chat.note}
              noteLoading={chat.noteLoading}
              makeNote={chat.makeNote}
              clearNote={chat.clearNote}
            />
          ) : mode === "surface" ? (
            <CareGapDashboard
              role={role}
              dashboard={dashboard.dashboard}
              loading={dashboard.loading}
              onSelectGap={handleSelectGap}
              onGoToAsk={() => setMode("ask")}
              onSwitchRole={() => handleRoleChange("care_coordinator")}
            />
          ) : (
            <AuditDashboard audit={audit.audit} loading={audit.loading} onRefresh={audit.refresh} />
          )}
        </div>
        <div className="grid content-start gap-4">
          <ToolTransparency tools={chat.lastTools} loading={chat.loading} />
          <section className="soft-panel rounded-lg p-4">
            <h2 className="text-sm font-semibold text-ink">Demo path</h2>
            <div className="mt-3 grid gap-2 text-sm text-slate-600">
              <button className="rounded-md bg-slate-50 p-3 text-left hover:bg-blue-50" onClick={() => setMode("ask")}>PT-001 diabetes management</button>
              <button className="rounded-md bg-slate-50 p-3 text-left hover:bg-blue-50" onClick={() => setMode("surface")}>Surface care gap dashboard</button>
              <button className="rounded-md bg-slate-50 p-3 text-left hover:bg-blue-50" onClick={() => setMode("audit")}>Audit dashboard</button>
              <button className="rounded-md bg-slate-50 p-3 text-left hover:bg-blue-50" onClick={() => { setRole("clinician"); setMode("ask"); setPreloadedQuery("Show me the care gap dashboard"); }}>RBAC role switch</button>
            </div>
          </section>
        </div>
      </main>
      <AlertFeed />
    </div>
  );
}
