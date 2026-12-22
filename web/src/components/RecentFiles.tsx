import { FileText } from "lucide-react";
import type { RecentFileEntry } from "../types";
import { EmptyState } from "./EmptyState";
import { FileRow } from "./FileRow";

interface RecentFilesProps {
  heading?: string;
  entries: RecentFileEntry[];
  loading: boolean;
  onOpen: (id: string) => void;
  onDelete: (id: string) => void;
}

export function RecentFiles({
  heading = "Recent files",
  entries,
  loading,
  onOpen,
  onDelete,
}: RecentFilesProps) {
  return (
    <section className="home-section" aria-labelledby="recent-files-heading">
      <div className="section-header">
        <h2 id="recent-files-heading" className="section-title">
          {heading}
        </h2>
      </div>

      <div className="files-table-card">
        {loading ? (
          <div className="files-loading">Loading local workspaces…</div>
        ) : entries.length === 0 ? (
          <EmptyState
            icon={<FileText size={24} strokeWidth={1.7} />}
            title="No recent files yet"
            description="Drop a PDF or image above to start your first local workspace."
          />
        ) : (
          <table className="files-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Last opened</th>
                <th>Size</th>
                <th aria-label="Actions" />
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => (
                <FileRow
                  key={entry.id}
                  entry={entry}
                  onOpen={onOpen}
                  onDelete={onDelete}
                />
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
