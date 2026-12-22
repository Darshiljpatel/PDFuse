import { useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import {
  ArrowLeft,
  ArrowRight,
  Copy,
  GripVertical,
  RotateCw,
  Trash2,
} from "lucide-react";
import type { PlacedPage } from "../types";

interface PageCardProps {
  page: PlacedPage;
  index: number;
  total: number;
  selected: boolean;
  onSelect: () => void;
  onRotate: () => void;
  onDuplicate: () => void;
  onRemove: () => void;
  onMoveLeft: () => void;
  onMoveRight: () => void;
}

export function PageCard({
  page,
  index,
  total,
  selected,
  onSelect,
  onRotate,
  onDuplicate,
  onRemove,
  onMoveLeft,
  onMoveRight,
}: PageCardProps) {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: page.instance_id });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
  };

  const thumbUrl = `/sources/${encodeURIComponent(page.source_id)}/pages/${page.source_page_index}/thumb?w=260`;
  const crop = page.crop ?? { top: 0, right: 0, bottom: 0, left: 0 };
  const isCropped =
    crop.top > 0.001 || crop.right > 0.001 || crop.bottom > 0.001 || crop.left > 0.001;
  const clipStyle = isCropped
    ? `inset(${crop.top * 100}% ${crop.right * 100}% ${crop.bottom * 100}% ${crop.left * 100}%)`
    : undefined;

  return (
    <article
      ref={setNodeRef}
      style={style}
      className={`page-card ${selected ? "is-selected" : ""} ${isDragging ? "is-dragging" : ""}`}
      onClick={onSelect}
      tabIndex={0}
      aria-label={`Page ${index + 1}, from ${page.source_display_name} page ${page.display_page_number}${page.rotation ? `, rotated ${page.rotation} degrees` : ""}`}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onSelect();
        } else if (e.altKey && e.key === "ArrowLeft" && index > 0) {
          e.preventDefault();
          onMoveLeft();
        } else if (e.altKey && e.key === "ArrowRight" && index < total - 1) {
          e.preventDefault();
          onMoveRight();
        } else if (e.key.toLowerCase() === "r") {
          e.preventDefault();
          onRotate();
        } else if (e.key === "Delete" || e.key === "Backspace") {
          e.preventDefault();
          onRemove();
        }
      }}
    >
      <div className="page-card__top">
        <span className="page-badge">{index + 1}</span>
        {page.rotation !== 0 && (
          <span className="rot-badge" title="Clockwise rotation applied on export">
            {page.rotation}°
          </span>
        )}
        {isCropped && (
          <span className="crop-badge" title="Visible boundary crop applied on export">
            Crop
          </span>
        )}
        <button
          type="button"
          className="drag-handle"
          aria-label={`Drag page ${index + 1}`}
          title="Drag to reorder"
          {...attributes}
          {...listeners}
          onClick={(e) => e.stopPropagation()}
        >
          <GripVertical size={14} />
        </button>
      </div>

      <div className="page-card__preview">
        <img
          src={thumbUrl}
          alt={`${page.source_display_name} page ${page.display_page_number}`}
          loading="lazy"
          draggable={false}
          style={{
            transform: page.rotation ? `rotate(${page.rotation}deg)` : undefined,
            clipPath: clipStyle,
          }}
        />
      </div>

      <div className="page-card__meta">
        <div className="page-card__source" title={page.source_display_name}>
          {page.source_display_name}
        </div>
        <div className="page-card__sub">
          <span>
            {page.source_detected_type.toUpperCase()} · p.{page.display_page_number}
          </span>
          {page.has_text && <span className="text-chip">TXT</span>}
        </div>
      </div>

      <div className="page-card__actions" onClick={(e) => e.stopPropagation()}>
        <button
          type="button"
          className="icon-btn"
          title="Move left (Alt+←)"
          aria-label={`Move page ${index + 1} left`}
          disabled={index === 0}
          onClick={onMoveLeft}
        >
          <ArrowLeft size={13} />
        </button>
        <button
          type="button"
          className="icon-btn"
          title="Move right (Alt+→)"
          aria-label={`Move page ${index + 1} right`}
          disabled={index === total - 1}
          onClick={onMoveRight}
        >
          <ArrowRight size={13} />
        </button>
        <button
          type="button"
          className="icon-btn"
          title="Rotate 90° clockwise (R)"
          aria-label={`Rotate page ${index + 1} clockwise`}
          onClick={onRotate}
        >
          <RotateCw size={13} />
        </button>
        <button
          type="button"
          className="icon-btn"
          title="Duplicate page"
          aria-label={`Duplicate page ${index + 1}`}
          onClick={onDuplicate}
        >
          <Copy size={13} />
        </button>
        <button
          type="button"
          className="icon-btn is-danger"
          title="Remove page (Delete)"
          aria-label={`Remove page ${index + 1}`}
          onClick={onRemove}
        >
          <Trash2 size={13} />
        </button>
      </div>
    </article>
  );
}
