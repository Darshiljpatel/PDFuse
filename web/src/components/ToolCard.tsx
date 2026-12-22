import type { ReactNode } from "react";
import type { ToolId } from "../types";

export interface ToolDefinition {
  id: ToolId;
  title: string;
  color: string;
  available: boolean;
  stepLabel: string;
  summary: string;
}

export const QUICK_TOOLS: ToolDefinition[] = [
  {
    id: "merge",
    title: "Merge PDF",
    color: "#ED4949",
    available: true,
    stepLabel: "Step 1",
    summary: "Combine PDFs and photos, reorder, rotate, duplicate, remove and export.",
  },
  {
    id: "split",
    title: "Split PDF",
    color: "#285795",
    available: true,
    stepLabel: "Step 2",
    summary: "Split documents by page ranges into separate files or a ZIP archive with manifest.",
  },
  {
    id: "compress",
    title: "Compress",
    color: "#608A50",
    available: true,
    stepLabel: "Step 3",
    summary: "Optimize PDFs toward a real upload byte limit while preserving legibility.",
  },
  {
    id: "edit",
    title: "Edit PDF",
    color: "#74538D",
    available: false,
    stepLabel: "Coming soon · Advanced",
    summary: "Annotations, fillable forms, visual signatures and true redaction.",
  },
  {
    id: "convert",
    title: "Convert",
    color: "#ED9700",
    available: false,
    stepLabel: "Coming soon · Advanced",
    summary: "Local Office, image, table and PDF/A conversions via free engines.",
  },
  {
    id: "ocr",
    title: "Scan & OCR",
    color: "#287C7C",
    available: true,
    stepLabel: "Step 4",
    summary: "Classify pages, search text, export TXT, and run local Tesseract/OCRmyPDF when installed.",
  },
];

function ToolIcon({ id, color }: { id: ToolId; color: string }): ReactNode {
  switch (id) {
    case "merge":
      return (
        <svg width="58" height="58" viewBox="0 0 64 64" fill="none" aria-hidden="true">
          <rect
            x="14"
            y="10"
            width="28"
            height="32"
            rx="5"
            stroke={color}
            strokeWidth="3.2"
            strokeLinejoin="round"
          />
          <rect
            x="23"
            y="21"
            width="28"
            height="33"
            rx="5"
            fill="#FFFFFF"
            stroke={color}
            strokeWidth="3.2"
            strokeLinejoin="round"
          />
          <path
            d="M37 30V45M29.5 37.5H44.5"
            stroke={color}
            strokeWidth="3.2"
            strokeLinecap="round"
          />
        </svg>
      );

    case "split":
      return (
        <svg width="58" height="58" viewBox="0 0 64 64" fill="none" aria-hidden="true">
          <circle cx="20" cy="43" r="6.5" stroke={color} strokeWidth="3.2" />
          <circle cx="44" cy="43" r="6.5" stroke={color} strokeWidth="3.2" />
          <path
            d="M24.6 38.4L44 13M39.4 38.4L20 13"
            stroke={color}
            strokeWidth="3.2"
            strokeLinecap="round"
          />
        </svg>
      );

    case "compress":
      return (
        <svg width="58" height="58" viewBox="0 0 64 64" fill="none" aria-hidden="true">
          <path
            d="M15 28H49M15 36H49"
            stroke={color}
            strokeWidth="3.2"
            strokeLinecap="round"
          />
          <path
            d="M32 10V23M25.5 16.8L32 23.3L38.5 16.8"
            stroke={color}
            strokeWidth="3.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M32 54V41M25.5 47.2L32 40.7L38.5 47.2"
            stroke={color}
            strokeWidth="3.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );

    case "edit":
      return (
        <svg width="58" height="58" viewBox="0 0 64 64" fill="none" aria-hidden="true">
          <path
            d="M38 52H18C14.7 52 12 49.3 12 46V16C12 12.7 14.7 10 18 10H38C41.3 10 44 12.7 44 16V26"
            stroke={color}
            strokeWidth="3.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M20 20H34M20 29H32M20 38H27"
            stroke={color}
            strokeWidth="3.2"
            strokeLinecap="round"
          />
          <path
            d="M34.5 50.5L36.5 42.5L48.8 30.2C50.1 28.9 52.2 28.9 53.5 30.2L54.8 31.5C56.1 32.8 56.1 34.9 54.8 36.2L42.5 48.5L34.5 50.5Z"
            fill="#FFFFFF"
            stroke={color}
            strokeWidth="3.2"
            strokeLinejoin="round"
          />
        </svg>
      );

    case "convert":
      return (
        <svg width="58" height="58" viewBox="0 0 64 64" fill="none" aria-hidden="true">
          <path
            d="M14 27C14 22.6 17.6 19 22 19H49"
            stroke={color}
            strokeWidth="3.4"
            strokeLinecap="round"
          />
          <path
            d="M42.5 12.5L49.5 19L42.5 25.5"
            stroke={color}
            strokeWidth="3.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M50 37C50 41.4 46.4 45 42 45H15"
            stroke={color}
            strokeWidth="3.4"
            strokeLinecap="round"
          />
          <path
            d="M21.5 38.5L14.5 45L21.5 51.5"
            stroke={color}
            strokeWidth="3.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );

    case "ocr":
      return (
        <svg width="58" height="58" viewBox="0 0 64 64" fill="none" aria-hidden="true">
          <path
            d="M12 22V17C12 13.7 14.7 11 18 11H24M40 11H46C49.3 11 52 13.7 52 17V22M52 42V47C52 50.3 49.3 53 46 53H40M24 53H18C14.7 53 12 50.3 12 47V42"
            stroke={color}
            strokeWidth="3.2"
            strokeLinecap="round"
          />
          <path
            d="M22 24H42M22 32H42M22 40H35"
            stroke={color}
            strokeWidth="3.2"
            strokeLinecap="round"
          />
        </svg>
      );
  }
}

interface ToolCardProps {
  tool: ToolDefinition;
  onSelect: (tool: ToolDefinition) => void;
}

export function ToolCard({ tool, onSelect }: ToolCardProps) {
  return (
    <button
      type="button"
      className={`tool-card ${tool.available ? "is-available" : "is-upcoming"}`}
      onClick={() => onSelect(tool)}
      title={tool.available ? tool.title : `${tool.title} — ${tool.stepLabel}`}
      aria-label={tool.available ? tool.title : `${tool.title}, coming soon`}
    >
      <div className="tool-card__icon">
        <ToolIcon id={tool.id} color={tool.color} />
      </div>
      <span className="tool-card__title">{tool.title}</span>
      {!tool.available && (
        <span className="tool-card__tooltip" aria-hidden="true">
          Coming soon
        </span>
      )}
    </button>
  );
}
