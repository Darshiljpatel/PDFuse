import { useEffect, useRef, useState } from "react";
import { Check, HelpCircle, Settings, X } from "lucide-react";
import type { Capabilities } from "../types";

interface SettingsMenuProps {
  capabilities: Capabilities | null;
  onOpenHelp: () => void;
}

export function SettingsMenu({ capabilities, onOpenHelp }: SettingsMenuProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    function onDocClick(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const engines = capabilities ? Object.entries(capabilities.engines) : [];

  return (
    <div className="popover-wrap" ref={containerRef}>
      <button
        type="button"
        className="nav-circle-btn"
        aria-label="Settings and local engine status"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        <Settings size={19} strokeWidth={1.7} />
      </button>

      {open && (
        <div className="popover popover--right" role="dialog" aria-label="Settings">
          <div className="popover__head">
            <span>Local settings</span>
            <button
              type="button"
              className="popover__close"
              aria-label="Close settings"
              onClick={() => setOpen(false)}
            >
              <X size={15} />
            </button>
          </div>
          <div className="popover__note">
            100% local &amp; zero-cost. Files never leave this device.
          </div>
          <div className="popover__section-title">Installed engines</div>
          <div className="engine-list">
            {engines.length === 0 ? (
              <div className="engine-row muted">Checking local engines…</div>
            ) : (
              engines.map(([name, info]) => (
                <div key={name} className="engine-row">
                  <span className={`engine-dot ${info.available ? "is-ready" : ""}`} />
                  <span className="engine-name">{name}</span>
                  <span className="engine-lic">
                    {info.available ? <Check size={12} /> : null}
                    {info.license}
                  </span>
                </div>
              ))
            )}
          </div>
          <button
            type="button"
            className="ghost-btn ghost-btn--full"
            style={{ marginTop: 12 }}
            onClick={() => {
              setOpen(false);
              onOpenHelp();
            }}
          >
            <HelpCircle size={15} /> Help &amp; shortcuts (?)
          </button>
        </div>
      )}
    </div>
  );
}
