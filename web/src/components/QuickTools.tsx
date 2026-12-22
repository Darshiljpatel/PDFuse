import { ArrowRight } from "lucide-react";
import { QUICK_TOOLS, ToolCard, type ToolDefinition } from "./ToolCard";

interface QuickToolsProps {
  onSelectTool: (tool: ToolDefinition) => void;
  onViewAll: () => void;
}

export function QuickTools({ onSelectTool, onViewAll }: QuickToolsProps) {
  return (
    <section className="home-section" aria-labelledby="quick-tools-heading">
      <div className="section-header">
        <h2 id="quick-tools-heading" className="section-title">
          Quick tools
        </h2>
        <button type="button" className="all-tools-link" onClick={onViewAll}>
          <span>All tools</span>
          <ArrowRight size={17} strokeWidth={2.2} className="all-tools-link__arrow" />
        </button>
      </div>

      <div className="tools-grid">
        {QUICK_TOOLS.map((tool) => (
          <ToolCard key={tool.id} tool={tool} onSelect={onSelectTool} />
        ))}
      </div>
    </section>
  );
}
