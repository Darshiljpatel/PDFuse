import { formatRelativeDate, formatShortBytes } from "../api";
import type { RecentFileEntry } from "../types";
import { FileActionMenu } from "./FileActionMenu";

function PdfFileIcon() {
  return (
    <svg
      width="28"
      height="32"
      viewBox="0 0 28 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className="pdf-row-icon"
    >
      <path
        d="M4 2H17.5L24 8.5V28C24 29.1 23.1 30 22 30H4C2.9 30 2 29.1 2 28V4C2 2.9 2.9 2 4 2Z"
        fill="#F34F4F"
      />
      <path d="M17.5 2V7.5C17.5 8.3 18.2 9 19 9H24" fill="#F99A9A" />
      <text
        x="13"
        y="22.5"
        textAnchor="middle"
        fill="#FFFFFF"
        fontSize="8.5"
        fontWeight="700"
        fontFamily="Inter Variable, Inter, Segoe UI, sans-serif"
        letterSpacing="0.02em"
      >
        PDF
      </text>
    </svg>
  );
}

interface FileRowProps {
  entry: RecentFileEntry;
  onOpen: (id: string) => void;
  onDelete: (id: string) => void;
}

export function FileRow({ entry, onOpen, onDelete }: FileRowProps) {
  return (
    <tr className="file-row" onClick={() => onOpen(entry.id)}>
      <td className="file-row__name">
        <div className="file-name-cell">
          <PdfFileIcon />
          <div className="file-name-stack">
            <span className="file-name-text" title={entry.title}>
              {entry.title}
            </span>
            <span className="file-mobile-meta">
              {formatRelativeDate(entry.updated_at)} · {formatShortBytes(entry.total_bytes)}
            </span>
          </div>
        </div>
      </td>
      <td className="file-row__date">{formatRelativeDate(entry.updated_at)}</td>
      <td className="file-row__size">{formatShortBytes(entry.total_bytes)}</td>
      <td className="file-row__actions">
        <FileActionMenu
          title={entry.title}
          onOpen={() => onOpen(entry.id)}
          onDelete={() => onDelete(entry.id)}
        />
      </td>
    </tr>
  );
}
