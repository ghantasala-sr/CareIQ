import { Download, X } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { NoteResponse } from "../../types";

interface NotePanelProps {
  note: NoteResponse;
  onClose: () => void;
}

export default function NotePanel({ note, onClose }: NotePanelProps) {
  function download() {
    const blob = new Blob([note.content], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${note.note_type}_${note.patient_id ?? "careiq"}.md`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4" onClick={onClose}>
      <div
        className="flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden rounded-lg bg-white shadow-xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-line p-4">
          <div>
            <h3 className="text-lg font-semibold text-ink">{note.title}</h3>
            <p className="text-xs text-slate-500">
              {note.patient_id ? `${note.patient_id} · ` : ""}AI-drafted · requires clinician review
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={download}
              className="inline-flex items-center gap-2 rounded-md bg-ocean px-3 py-2 text-sm font-medium text-white hover:bg-blue-700"
            >
              <Download size={15} /> Download
            </button>
            <button type="button" onClick={onClose} aria-label="Close" className="rounded-md p-2 text-slate-500 hover:bg-slate-100">
              <X size={18} />
            </button>
          </div>
        </div>
        <div className="prose-careiq overflow-y-auto p-5 leading-7 text-slate-800">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{note.content}</ReactMarkdown>
        </div>
      </div>
    </div>
  );
}
