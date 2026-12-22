import { ArrowLeft, CheckCircle2, Clock } from "lucide-react";
import { QUICK_TOOLS, type ToolDefinition } from "./ToolCard";

interface AllToolsViewProps {
  onBack: () => void;
  onSelectTool: (tool: ToolDefinition) => void;
}

export function AllToolsView({ onBack, onSelectTool }: AllToolsViewProps) {
  const ready = QUICK_TOOLS.filter((t) => t.available);
  const upcoming = QUICK_TOOLS.filter((t) => !t.available);

  return (
    <div className="page-container">
      <button type="button" className="back-link" onClick={onBack}>
        <ArrowLeft size={16} /> Back to Tools
      </button>

      <h1 className="hero-heading">All tools</h1>
      <p className="page-lead">
        Zero-cost local tools built step by step. Unfinished tools remain disabled until verified.
      </p>

      <section className="home-section">
        <div className="section-header">
          <h2 className="section-title">Available now</h2>
        </div>
        <div className="all-tools-list">
          {ready.map((tool) => (
            <button
              key={tool.id}
              type="button"
              className="all-tool-row is-ready"
              onClick={() => onSelectTool(tool)}
            >
              <span className="all-tool-swatch" style={{ background: tool.color }} />
              <div className="all-tool-meta">
                <strong>{tool.title}</strong>
                <span>{tool.summary}</span>
              </div>
              <span className="status-tag status-tag--ready">
                <CheckCircle2 size={14} /> Ready
              </span>
            </button>
          ))}
        </div>
      </section>

      <section className="home-section">
        <div className="section-header">
          <h2 className="section-title">Planned next</h2>
        </div>
        <div className="all-tools-list">
          {upcoming.map((tool) => (
            <button
              key={tool.id}
              type="button"
              className="all-tool-row is-upcoming"
              onClick={() => onSelectTool(tool)}
            >
              <span className="all-tool-swatch" style={{ background: tool.color }} />
              <div className="all-tool-meta">
                <strong>{tool.title}</strong>
                <span>{tool.summary}</span>
              </div>
              <span className="status-tag">
                <Clock size={14} /> {tool.stepLabel}
              </span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
