import { useEffect } from "react";
import { HelpCircle, Keyboard, Shield, Terminal, X } from "lucide-react";

interface HelpModalProps {
  open: boolean;
  onClose: () => void;
}

const SHORTCUTS = [
  { keys: "Alt + ← / →", desc: "Move selected page left or right" },
  { keys: "R", desc: "Rotate selected page 90° clockwise" },
  { keys: "Delete / Backspace", desc: "Remove selected page from plan" },
  { keys: "Ctrl + Z", desc: "Undo last workspace change" },
  { keys: "Ctrl + Y / Ctrl + Shift + Z", desc: "Redo change" },
  { keys: "?", desc: "Open or close this help window" },
  { keys: "Esc", desc: "Close open dialogs and menus" },
];

export function HelpModal({ open, onClose }: HelpModalProps) {
  useEffect(() => {
    if (!open) return;
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="help-modal-title"
      onClick={onClose}
    >
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <div className="modal-head__title">
            <HelpCircle size={20} />
            <h2 id="help-modal-title">Help &amp; shortcuts</h2>
          </div>
          <button type="button" className="popover__close" aria-label="Close help" onClick={onClose}>
            <X size={18} />
          </button>
        </div>

        <div className="modal-section">
          <h3>
            <Keyboard size={15} /> Keyboard shortcuts
          </h3>
          <div className="shortcut-list">
            {SHORTCUTS.map((s) => (
              <div key={s.keys} className="shortcut-row">
                <kbd className="kbd">{s.keys}</kbd>
                <span>{s.desc}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="modal-section">
          <h3>
            <Shield size={15} /> Local-first &amp; zero cost
          </h3>
          <p className="modal-text">
            PDFuse runs strictly on <code>127.0.0.1</code> with no paid APIs, no cloud uploads,
            and no external font CDNs. Original source files remain immutable in local storage.
          </p>
        </div>

        <div className="modal-section">
          <h3>
            <Terminal size={15} /> Optional local engines
          </h3>
          <ul className="modal-list">
            <li>
              <strong>OCR (printed scans):</strong>{" "}
              <code>winget install UB-Mannheim.TesseractOCR</code> and{" "}
              <code>pip install ocrmypdf</code> (or WSL2).
            </li>
            <li>
              <strong>Office conversions:</strong> Install LibreOffice locally for DOCX/PPTX/XLSX
              to PDF.
            </li>
            <li>
              <strong>Study assistant AI:</strong> Install Ollama and pull a local model such as{" "}
              <code>ollama pull llama3.2:1b</code>.
            </li>
          </ul>
        </div>
      </div>
    </div>
  );
}
