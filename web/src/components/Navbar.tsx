import { useEffect, useRef, useState } from "react";
import type { AppView, Capabilities } from "../types";
import { PDFuseLogo } from "./PDFuseLogo";
import { SettingsMenu } from "./SettingsMenu";

interface NavbarProps {
  activeView: AppView;
  onNavigate: (view: AppView) => void;
  capabilities: Capabilities | null;
  onOpenHelp: () => void;
}

export function Navbar({ activeView, onNavigate, capabilities, onOpenHelp }: NavbarProps) {
  const [profileOpen, setProfileOpen] = useState(false);
  const profileRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!profileOpen) return;
    function onDocClick(e: MouseEvent) {
      if (profileRef.current && !profileRef.current.contains(e.target as Node)) {
        setProfileOpen(false);
      }
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") setProfileOpen(false);
    }
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [profileOpen]);

  const toolsActive = activeView === "home" || activeView === "workspace" || activeView === "all-tools";
  const filesActive = activeView === "files";

  return (
    <header className="navbar">
      <div className="navbar__inner">
        <div className="navbar__left">
          <PDFuseLogo onClick={() => onNavigate("home")} />

          <nav className="navbar__links" aria-label="Primary">
            <button
              type="button"
              className={`nav-link ${toolsActive ? "is-active" : ""}`}
              onClick={() => onNavigate("home")}
              aria-current={toolsActive ? "page" : undefined}
            >
              Tools
            </button>
            <button
              type="button"
              className={`nav-link ${filesActive ? "is-active" : ""}`}
              onClick={() => onNavigate("files")}
              aria-current={filesActive ? "page" : undefined}
            >
              My files
            </button>
          </nav>
        </div>

        <div className="navbar__right">
          <SettingsMenu capabilities={capabilities} onOpenHelp={onOpenHelp} />

          <div className="popover-wrap" ref={profileRef}>
            <button
              type="button"
              className="nav-avatar"
              aria-label="Local workspace profile DP"
              aria-expanded={profileOpen}
              onClick={() => setProfileOpen((v) => !v)}
            >
              DP
            </button>

            {profileOpen && (
              <div className="popover popover--right popover--compact" role="dialog" aria-label="Local profile">
                <div className="popover__profile-name">Darshil Patel</div>
                <div className="popover__profile-sub">Local device · Offline ready</div>
                <div className="popover__note">
                  No account or cloud login required. All workspaces stay stored locally on this laptop.
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
