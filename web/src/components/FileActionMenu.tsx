import { useEffect, useRef, useState } from "react";
import { FolderOpen, MoreHorizontal, Trash2 } from "lucide-react";

interface FileActionMenuProps {
  title: string;
  onOpen: () => void;
  onDelete: () => void;
}

export function FileActionMenu({ title, onOpen, onDelete }: FileActionMenuProps) {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    function onDocClick(e: MouseEvent) {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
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

  return (
    <div
      className="popover-wrap"
      ref={wrapRef}
      onClick={(e) => e.stopPropagation()}
    >
      <button
        type="button"
        className="dots-btn"
        aria-label={`Actions for ${title}`}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        <MoreHorizontal size={20} strokeWidth={2.2} />
      </button>

      {open && (
        <div className="action-menu" role="menu">
          <button
            type="button"
            role="menuitem"
            className="action-menu__item"
            onClick={() => {
              setOpen(false);
              onOpen();
            }}
          >
            <FolderOpen size={15} />
            <span>Open workspace</span>
          </button>
          <button
            type="button"
            role="menuitem"
            className="action-menu__item is-danger"
            onClick={() => {
              setOpen(false);
              onDelete();
            }}
          >
            <Trash2 size={15} />
            <span>Delete</span>
          </button>
        </div>
      )}
    </div>
  );
}
