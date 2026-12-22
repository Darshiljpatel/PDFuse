import { useMemo, useRef, useState } from "react";
import {
  DndContext,
  KeyboardSensor,
  PointerSensor,
  closestCenter,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import {
  SortableContext,
  rectSortingStrategy,
  sortableKeyboardCoordinates,
} from "@dnd-kit/sortable";
import {
  ArrowLeft,
  ArrowUpDown,
  CheckCircle2,
  Crop,
  Download,
  FileImage,
  FilePlus2,
  FileText,
  FolderPlus,
  Image as ImageIcon,
  Minimize2,
  Plus,
  Redo2,
  RefreshCw,
  RotateCw,
  ScanText,
  Scissors,
  Search,
  ShieldCheck,
  SlidersHorizontal,
  Trash2,
  Undo2,
  Upload,
  X,
} from "lucide-react";
import { formatBytes, formatShortBytes } from "../api";
import {
  DEFAULT_CLEANUP,
  EMPTY_CROP,
  type ClassifyResult,
  type CleanupOptions,
  type CropBox,
  type JobOut,
  type PageNumbersOptions,
  type PlacedPage,
  type PresetItem,
  type SearchResult,
  type SourceItem,
  type SplitSectionInput,
  type SubmissionCheckResult,
  type UploadError,
  type WorkspaceTab,
} from "../types";
import { PageCard } from "./PageCard";
import { PrimaryButton } from "./PrimaryButton";

interface WorkspaceViewProps {
  title: string;
  onTitleChange: (title: string) => void;
  onTitleBlur: () => void;
  revision: number;
  sources: SourceItem[];
  pages: PlacedPage[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  canUndo: boolean;
  canRedo: boolean;
  onUndo: () => void;
  onRedo: () => void;
  onBackHome: () => void;
  onNewProject: () => void;
  onFilesSelected: (files: FileList | File[]) => void;
  onInsertBlank: () => void;
  onReversePages: () => void;
  onDragEnd: (event: DragEndEvent) => void;
  onRotatePage: (instanceId: string) => void;
  onDuplicatePage: (instanceId: string) => void;
  onRemovePage: (instanceId: string) => void;
  onMovePageBy: (instanceId: string, offset: number) => void;
  onUpdateCrop: (instanceId: string, crop: CropBox) => void;
  onUpdateCleanup: (instanceId: string, cleanup: CleanupOptions) => void;
  uploadErrors: UploadError[];
  isUploading: boolean;
  isSaving: boolean;
  activeTab: WorkspaceTab;
  onTabChange: (tab: WorkspaceTab) => void;
  // Export PDF / N-Up
  exportFilename: string;
  onExportFilenameChange: (name: string) => void;
  pageSizeMode: "a4" | "preserve";
  onPageSizeModeChange: (mode: "a4" | "preserve") => void;
  pageNumbers: PageNumbersOptions;
  onPageNumbersChange: (next: PageNumbersOptions) => void;
  pagesPerSheet: 1 | 2 | 4 | 6;
  onPagesPerSheetChange: (v: 1 | 2 | 4 | 6) => void;
  notesMargin: boolean;
  onNotesMarginChange: (v: boolean) => void;
  onExportPdf: () => void;
  // Split ZIP
  splitSections: SplitSectionInput[];
  onSplitSectionsChange: (sections: SplitSectionInput[]) => void;
  onExportSplit: () => void;
  // Images ZIP
  imageFormat: "png" | "jpg";
  onImageFormatChange: (fmt: "png" | "jpg") => void;
  imageDpi: number;
  onImageDpiChange: (dpi: number) => void;
  imageRanges: string;
  onImageRangesChange: (ranges: string) => void;
  onExportImages: () => void;
  // Step 3: Submission Checker & Adaptive Compression
  presets: PresetItem[];
  onApplyPreset: (preset: PresetItem) => void;
  targetBytes: number;
  onTargetBytesChange: (bytes: number) => void;
  strictUnderLimit: boolean;
  onStrictUnderLimitChange: (v: boolean) => void;
  checkResult: SubmissionCheckResult | null;
  onRunCheck: () => void;
  onCompressPdf: () => void;
  courseCode: string;
  rollNo: string;
  assignmentName: string;
  onCourseChange: (v: string) => void;
  onRollChange: (v: string) => void;
  onAssignmentChange: (v: string) => void;
  onApplySafeName: () => void;
  // Step 4: OCR & Search
  projectId: string | null;
  classifyResult: ClassifyResult | null;
  onRefreshClassify: () => void;
  searchQuery: string;
  onSearchQueryChange: (q: string) => void;
  searchResult: SearchResult | null;
  onRunSearch: () => void;
  onRunOcr: () => void;
  // Job state
  activeJob: JobOut | null;
  onCancelJob: (jobId: string) => void;
  onRetryJob: () => void;
}

export function WorkspaceView({
  title,
  onTitleChange,
  onTitleBlur,
  revision,
  sources,
  pages,
  selectedId,
  onSelect,
  canUndo,
  canRedo,
  onUndo,
  onRedo,
  onBackHome,
  onNewProject,
  onFilesSelected,
  onInsertBlank,
  onReversePages,
  onDragEnd,
  onRotatePage,
  onDuplicatePage,
  onRemovePage,
  onMovePageBy,
  onUpdateCrop,
  onUpdateCleanup,
  uploadErrors,
  isUploading,
  isSaving,
  activeTab,
  onTabChange,
  exportFilename,
  onExportFilenameChange,
  pageSizeMode,
  onPageSizeModeChange,
  pageNumbers,
  onPageNumbersChange,
  pagesPerSheet,
  onPagesPerSheetChange,
  notesMargin,
  onNotesMarginChange,
  onExportPdf,
  splitSections,
  onSplitSectionsChange,
  onExportSplit,
  imageFormat,
  onImageFormatChange,
  imageDpi,
  onImageDpiChange,
  imageRanges,
  onImageRangesChange,
  onExportImages,
  presets,
  onApplyPreset,
  targetBytes,
  onTargetBytesChange,
  strictUnderLimit,
  onStrictUnderLimitChange,
  checkResult,
  onRunCheck,
  onCompressPdf,
  courseCode,
  rollNo,
  assignmentName,
  onCourseChange,
  onRollChange,
  onAssignmentChange,
  onApplySafeName,
  projectId,
  classifyResult,
  onRefreshClassify,
  searchQuery,
  onSearchQueryChange,
  searchResult,
  onRunSearch,
  onRunOcr,
  activeJob,
  onCancelJob,
  onRetryJob,
}: WorkspaceViewProps) {
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  const selectedPage = useMemo(
    () => pages.find((p) => p.instance_id === selectedId) ?? null,
    [pages, selectedId],
  );
  const selectedIndex = useMemo(
    () => pages.findIndex((p) => p.instance_id === selectedId),
    [pages, selectedId],
  );

  const jobBusy = activeJob?.status === "queued" || activeJob?.status === "running";
  const selectedCrop = selectedPage?.crop ?? EMPTY_CROP;
  const selectedCleanup = selectedPage?.cleanup ?? DEFAULT_CLEANUP;
  const previewThumbUrl = selectedPage
    ? `/sources/${encodeURIComponent(selectedPage.source_id)}/pages/${selectedPage.source_page_index}/thumb?w=560&grayscale=${selectedCleanup.grayscale}&contrast=${selectedCleanup.contrast}&shadow=${selectedCleanup.shadow_reduction}`
    : "";
  const selectedClip =
    selectedCrop.top > 0.001 ||
    selectedCrop.right > 0.001 ||
    selectedCrop.bottom > 0.001 ||
    selectedCrop.left > 0.001
      ? `inset(${selectedCrop.top * 100}% ${selectedCrop.right * 100}% ${selectedCrop.bottom * 100}% ${selectedCrop.left * 100}%)`
      : undefined;

  const setCropEdge = (edge: keyof CropBox, pct: number) => {
    if (!selectedPage) return;
    const clamped = Math.max(0, Math.min(0.45, pct / 100));
    onUpdateCrop(selectedPage.instance_id, {
      ...selectedCrop,
      [edge]: clamped,
    });
  };

  const addSplitRow = () => {
    const nextNum = splitSections.length + 1;
    onSplitSectionsChange([
      ...splitSections,
      { id: `sec_${Date.now()}_${nextNum}`, name: `Part ${nextNum}`, ranges: "" },
    ]);
  };

  const activeToolMeta: Record<WorkspaceTab, { label: string; color: string }> = {
    export: { label: "Merge PDF", color: "#ED4949" },
    split: { label: "Split PDF", color: "#285795" },
    images: { label: "Images", color: "#ED9700" },
    compress: { label: "Compress", color: "#608A50" },
    ocr: { label: "Scan & OCR", color: "#287C7C" },
  };
  const currentTool = activeToolMeta[activeTab];

  return (
    <div
      className="ws-shell"
      onDragOver={(e) => {
        if (e.dataTransfer.types.includes("Files")) {
          e.preventDefault();
          setDragActive(true);
        }
      }}
      onDragLeave={(e) => {
        if (e.currentTarget === e.target) setDragActive(false);
      }}
      onDrop={(e) => {
        if (e.dataTransfer.files?.length) {
          e.preventDefault();
          setDragActive(false);
          onFilesSelected(e.dataTransfer.files);
        }
      }}
    >
      <div className="ws-toolbar">
        <div className="ws-toolbar__inner">
        <div className="ws-toolbar__left">
          <button type="button" className="back-link back-link--inline" onClick={onBackHome}>
            <ArrowLeft size={16} /> Back
          </button>
          <span className="ws-divider" />
          <span className="ws-tool-badge">
            <span className="ws-tool-dot" style={{ background: currentTool.color }} />
            {currentTool.label}
          </span>
          <input
            type="text"
            className="ws-title-input"
            aria-label="Workspace title"
            value={title}
            onChange={(e) => onTitleChange(e.target.value)}
            onBlur={onTitleBlur}
          />
          <span className="ws-meta-tag">rev {revision}</span>
          <span className="ws-meta-tag ws-meta-tag--strong">
            {pages.length} {pages.length === 1 ? "page" : "pages"}
          </span>
        </div>

        <div className="ws-toolbar__right">
          <button
            type="button"
            className="ghost-btn"
            onClick={onInsertBlank}
            disabled={isUploading || isSaving}
            title="Insert blank A4 page"
          >
            <Plus size={14} /> Blank
          </button>
          <button
            type="button"
            className="ghost-btn"
            onClick={onReversePages}
            disabled={pages.length < 2 || isSaving}
            title="Reverse page order"
          >
            <ArrowUpDown size={14} /> Reverse
          </button>
          <button type="button" className="ghost-btn" onClick={onUndo} disabled={!canUndo} title="Undo">
            <Undo2 size={15} /> Undo
          </button>
          <button type="button" className="ghost-btn" onClick={onRedo} disabled={!canRedo} title="Redo">
            <Redo2 size={15} /> Redo
          </button>
          <button type="button" className="ghost-btn" onClick={onNewProject} title="Create new empty workspace">
            <FolderPlus size={15} /> New
          </button>
          <PrimaryButton
            size="md"
            disabled={pages.length === 0 || jobBusy || isSaving}
            onClick={() => {
              if (activeTab === "split") onExportSplit();
              else if (activeTab === "images") onExportImages();
              else if (activeTab === "compress") onCompressPdf();
              else if (activeTab === "ocr") onRunOcr();
              else onExportPdf();
            }}
          >
            <Download size={15} />
            <span>
              {jobBusy
                ? "Processing…"
                : activeTab === "split"
                  ? "Split ZIP"
                  : activeTab === "images"
                    ? "Images ZIP"
                    : activeTab === "compress"
                      ? "Compress PDF"
                      : activeTab === "ocr"
                        ? "Run OCR"
                        : "Export PDF"}
            </span>
          </PrimaryButton>
        </div>
        </div>
      </div>

      <div className="ws-grid">
        {/* Left: Sources */}
        <aside className="ws-panel ws-panel--left">
          <div className="ws-panel__head">
            <h2>Sources</h2>
            <span className="ws-muted">{sources.length} files</span>
          </div>

          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf,.jpg,.jpeg,.png,.webp,application/pdf,image/jpeg,image/png,image/webp"
            className="sr-only"
            onChange={(e) => {
              if (e.target.files?.length) {
                onFilesSelected(e.target.files);
                e.target.value = "";
              }
            }}
          />

          <button
            type="button"
            className={`ws-drop ${dragActive ? "is-drag-active" : ""}`}
            onClick={() => fileInputRef.current?.click()}
            disabled={isUploading}
          >
            <Upload size={20} />
            <strong>{isUploading ? "Importing…" : "Add PDFs or photos"}</strong>
            <span>PDF, JPG, PNG or WebP</span>
          </button>

          {uploadErrors.length > 0 && (
            <div className="ws-error-box" role="alert">
              <div className="ws-error-box__title">Skipped unreadable files</div>
              {uploadErrors.map((err, idx) => (
                <div key={`${err.display_name}-${idx}`} className="ws-error-box__item">
                  <strong>{err.display_name}</strong>: {err.error}
                </div>
              ))}
            </div>
          )}

          <div className="ws-source-list">
            {sources.length === 0 ? (
              <p className="ws-hint">
                Original files stay immutable in local app storage. Reordering, rotating,
                cropping, duplicating, and removing pages only updates this workspace plan.
              </p>
            ) : (
              sources.map((src) => (
                <div key={src.id} className="ws-source-card">
                  <div className="ws-source-icon">
                    {src.detected_type === "pdf" ? <FileText size={16} /> : <FileImage size={16} />}
                  </div>
                  <div className="ws-source-info">
                    <div className="ws-source-name" title={src.display_name}>
                      {src.display_name}
                    </div>
                    <div className="ws-source-meta">
                      {src.detected_type.toUpperCase()} · {src.page_count}p · {formatShortBytes(src.byte_count)}
                      {src.has_text ? " · searchable" : ""}
                    </div>
                    {src.warnings.length > 0 && (
                      <div className="ws-source-warn">{src.warnings.slice(0, 2).join(" · ")}</div>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </aside>

        {/* Center: Page Grid */}
        <section className="ws-panel ws-panel--center" aria-label="Assembled page plan">
          <div className="ws-panel__head">
            <h2>Page plan</h2>
            <span className="ws-muted">Drag handles · Alt+←/→ move · R rotate · Del remove</span>
          </div>

          {pages.length === 0 ? (
            <div className="ws-empty">
              <FilePlus2 size={36} strokeWidth={1.5} />
              <h3>Add files to organize</h3>
              <p>
                Import PDFs and images, reorder, rotate, crop, split by ranges, add page
                numbers, or export as images and A4 handouts.
              </p>
              <PrimaryButton size="md" onClick={() => fileInputRef.current?.click()}>
                <Upload size={15} /> Choose files
              </PrimaryButton>
            </div>
          ) : (
            <DndContext
              sensors={sensors}
              collisionDetection={closestCenter}
              onDragEnd={onDragEnd}
            >
              <SortableContext
                items={pages.map((p) => p.instance_id)}
                strategy={rectSortingStrategy}
              >
                <div className="page-grid">
                  {pages.map((page, index) => (
                    <PageCard
                      key={page.instance_id}
                      page={page}
                      index={index}
                      total={pages.length}
                      selected={page.instance_id === selectedId}
                      onSelect={() => onSelect(page.instance_id)}
                      onRotate={() => onRotatePage(page.instance_id)}
                      onDuplicate={() => onDuplicatePage(page.instance_id)}
                      onRemove={() => onRemovePage(page.instance_id)}
                      onMoveLeft={() => onMovePageBy(page.instance_id, -1)}
                      onMoveRight={() => onMovePageBy(page.instance_id, 1)}
                    />
                  ))}
                </div>
              </SortableContext>
            </DndContext>
          )}
        </section>

        {/* Right: Inspector & Step 2 Export Tabs */}
        <aside className="ws-panel ws-panel--right">
          <div className="ws-panel__head">
            <h2>Inspector &amp; export</h2>
            {selectedIndex >= 0 && <span className="ws-muted">Page {selectedIndex + 1}</span>}
          </div>

          {selectedPage && (
            <div className="ws-card">
              <div className="ws-large-preview">
                <img
                  src={previewThumbUrl}
                  alt={`Preview of page ${selectedIndex + 1}`}
                  style={{
                    transform: selectedPage.rotation ? `rotate(${selectedPage.rotation}deg)` : undefined,
                    clipPath: selectedClip,
                  }}
                />
              </div>
              <dl className="kv-list">
                <div>
                  <dt>Source</dt>
                  <dd title={selectedPage.source_display_name}>{selectedPage.source_display_name}</dd>
                </div>
                <div>
                  <dt>Original page</dt>
                  <dd>
                    {selectedPage.display_page_number} (index {selectedPage.source_page_index})
                  </dd>
                </div>
                <div>
                  <dt>Rotation</dt>
                  <dd>{selectedPage.rotation}° CW</dd>
                </div>
              </dl>
              <button
                type="button"
                className="ghost-btn ghost-btn--full"
                onClick={() => onRotatePage(selectedPage.instance_id)}
              >
                <RotateCw size={14} /> Rotate 90° clockwise
              </button>

              <div className="crop-block">
                <div className="crop-block__head">
                  <span>
                    <Crop size={13} /> Visible crop
                  </span>
                  <button
                    type="button"
                    className="link-mini"
                    onClick={() => onUpdateCrop(selectedPage.instance_id, EMPTY_CROP)}
                  >
                    Reset
                  </button>
                </div>
                <div className="crop-sliders">
                  {(["top", "right", "bottom", "left"] as const).map((edge) => (
                    <label key={edge} className="crop-slider">
                      <span>
                        {edge} {Math.round(selectedCrop[edge] * 100)}%
                      </span>
                      <input
                        type="range"
                        min={0}
                        max={40}
                        step={1}
                        value={Math.round(selectedCrop[edge] * 100)}
                        onChange={(e) => setCropEdge(edge, Number(e.target.value))}
                      />
                    </label>
                  ))}
                </div>
                <p className="crop-note">
                  Visible boundary change on PDF pages; source file stays untouched.
                </p>
              </div>

              <div className="crop-block">
                <div className="crop-block__head">
                  <span>
                    <SlidersHorizontal size={13} /> Photo cleanup
                  </span>
                  <button
                    type="button"
                    className="link-mini"
                    onClick={() => onUpdateCleanup(selectedPage.instance_id, DEFAULT_CLEANUP)}
                  >
                    Reset
                  </button>
                </div>
                <label className="check-row">
                  <input
                    type="checkbox"
                    checked={selectedCleanup.grayscale}
                    onChange={(e) =>
                      onUpdateCleanup(selectedPage.instance_id, {
                        ...selectedCleanup,
                        grayscale: e.target.checked,
                      })
                    }
                  />
                  <span>Grayscale (preserves pencil marks)</span>
                </label>
                <div className="crop-sliders">
                  <label className="crop-slider">
                    <span>Contrast {Math.round(selectedCleanup.contrast * 100)}%</span>
                    <input
                      type="range"
                      min={60}
                      max={200}
                      step={5}
                      value={Math.round(selectedCleanup.contrast * 100)}
                      onChange={(e) =>
                        onUpdateCleanup(selectedPage.instance_id, {
                          ...selectedCleanup,
                          contrast: Number(e.target.value) / 100,
                        })
                      }
                    />
                  </label>
                  <label className="crop-slider">
                    <span>Shadow fix {Math.round(selectedCleanup.shadow_reduction * 100)}%</span>
                    <input
                      type="range"
                      min={0}
                      max={100}
                      step={5}
                      value={Math.round(selectedCleanup.shadow_reduction * 100)}
                      onChange={(e) =>
                        onUpdateCleanup(selectedPage.instance_id, {
                          ...selectedCleanup,
                          shadow_reduction: Number(e.target.value) / 100,
                        })
                      }
                    />
                  </label>
                </div>
              </div>
            </div>
          )}

          {/* Export / Split / Images Tabs */}
          <div className="ws-card">
            <div className="ws-tabs ws-tabs--five" role="tablist" aria-label="Export mode">
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "export"}
                className={`ws-tab ${activeTab === "export" ? "is-active" : ""}`}
                onClick={() => onTabChange("export")}
              >
                <FileText size={13} /> PDF
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "split"}
                className={`ws-tab ${activeTab === "split" ? "is-active" : ""}`}
                onClick={() => onTabChange("split")}
              >
                <Scissors size={13} /> Split
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "images"}
                className={`ws-tab ${activeTab === "images" ? "is-active" : ""}`}
                onClick={() => onTabChange("images")}
              >
                <ImageIcon size={13} /> Img
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "compress"}
                className={`ws-tab ${activeTab === "compress" ? "is-active" : ""}`}
                onClick={() => onTabChange("compress")}
              >
                <Minimize2 size={13} /> Size
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "ocr"}
                className={`ws-tab ${activeTab === "ocr" ? "is-active" : ""}`}
                onClick={() => onTabChange("ocr")}
              >
                <ScanText size={13} /> OCR
              </button>
            </div>

            <label className="field">
              <span>Output filename</span>
              <input
                type="text"
                value={exportFilename}
                onChange={(e) => onExportFilenameChange(e.target.value)}
                placeholder="pdfuse-submission"
              />
            </label>

            {activeTab === "export" && (
              <>
                <label className="field">
                  <span>Photo page sizing</span>
                  <select
                    value={pageSizeMode}
                    onChange={(e) => onPageSizeModeChange(e.target.value as "a4" | "preserve")}
                  >
                    <option value="a4">Fit photos to A4 (preserve ratio)</option>
                    <option value="preserve">Preserve source image size</option>
                  </select>
                </label>

                <label className="field">
                  <span>A4 print layout</span>
                  <select
                    value={pagesPerSheet}
                    onChange={(e) => onPagesPerSheetChange(Number(e.target.value) as 1 | 2 | 4 | 6)}
                  >
                    <option value={1}>1 page per sheet (normal)</option>
                    <option value={2}>2 pages per A4 sheet</option>
                    <option value={4}>4 slides per A4 sheet (2×2)</option>
                    <option value={6}>6 slides per A4 sheet (3×2)</option>
                  </select>
                </label>

                {pagesPerSheet > 1 && (
                  <label className="check-row">
                    <input
                      type="checkbox"
                      checked={notesMargin}
                      onChange={(e) => onNotesMarginChange(e.target.checked)}
                    />
                    <span>Add ruled note margin</span>
                  </label>
                )}

                <div className="sub-group">
                  <label className="check-row">
                    <input
                      type="checkbox"
                      checked={pageNumbers.enabled}
                      onChange={(e) =>
                        onPageNumbersChange({ ...pageNumbers, enabled: e.target.checked })
                      }
                    />
                    <span>Add page numbers</span>
                  </label>

                  {pageNumbers.enabled && (
                    <div className="sub-fields">
                      <label className="field">
                        <span>Format</span>
                        <select
                          value={pageNumbers.format}
                          onChange={(e) =>
                            onPageNumbersChange({
                              ...pageNumbers,
                              format: e.target.value as PageNumbersOptions["format"],
                            })
                          }
                        >
                          <option value="page_of_total">1 / N</option>
                          <option value="number">1, 2, 3</option>
                          <option value="page_label">Page 1 of N</option>
                        </select>
                      </label>
                      <label className="field">
                        <span>Position</span>
                        <select
                          value={pageNumbers.position}
                          onChange={(e) =>
                            onPageNumbersChange({
                              ...pageNumbers,
                              position: e.target.value as PageNumbersOptions["position"],
                            })
                          }
                        >
                          <option value="bottom-center">Bottom center</option>
                          <option value="bottom-right">Bottom right</option>
                          <option value="bottom-left">Bottom left</option>
                        </select>
                      </label>
                      <label className="check-row">
                        <input
                          type="checkbox"
                          checked={pageNumbers.skip_first}
                          onChange={(e) =>
                            onPageNumbersChange({ ...pageNumbers, skip_first: e.target.checked })
                          }
                        />
                        <span>Skip page 1 (cover sheet)</span>
                      </label>
                    </div>
                  )}
                </div>

                <PrimaryButton
                  size="md"
                  fullWidth
                  disabled={pages.length === 0 || jobBusy || isSaving}
                  onClick={onExportPdf}
                >
                  <Download size={15} />
                  <span>
                    {jobBusy
                      ? "Processing…"
                      : pagesPerSheet > 1
                        ? `Export ${pagesPerSheet}-up A4 PDF`
                        : `Export ${pages.length}-page PDF`}
                  </span>
                </PrimaryButton>
              </>
            )}

            {activeTab === "split" && (
              <>
                <p className="ws-hint">
                  Enter 1-based ranges like <strong>1-2, 4</strong> (max {pages.length || 0} pages).
                  Outputs a ZIP with separate PDFs and <code>manifest.json</code>.
                </p>

                <div className="split-list">
                  {splitSections.map((sec, idx) => (
                    <div key={sec.id} className="split-row">
                      <input
                        type="text"
                        className="split-name"
                        placeholder={`Part ${idx + 1}`}
                        value={sec.name}
                        aria-label={`Section ${idx + 1} name`}
                        onChange={(e) => {
                          const next = [...splitSections];
                          next[idx] = { ...sec, name: e.target.value };
                          onSplitSectionsChange(next);
                        }}
                      />
                      <input
                        type="text"
                        className="split-range"
                        placeholder="1-2"
                        value={sec.ranges}
                        aria-label={`Section ${idx + 1} page ranges`}
                        onChange={(e) => {
                          const next = [...splitSections];
                          next[idx] = { ...sec, ranges: e.target.value };
                          onSplitSectionsChange(next);
                        }}
                      />
                      <button
                        type="button"
                        className="icon-btn is-danger"
                        title="Remove section"
                        disabled={splitSections.length <= 1}
                        onClick={() =>
                          onSplitSectionsChange(splitSections.filter((s) => s.id !== sec.id))
                        }
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  ))}
                </div>

                <button type="button" className="ghost-btn ghost-btn--full" onClick={addSplitRow}>
                  <Plus size={14} /> Add section
                </button>

                <PrimaryButton
                  size="md"
                  fullWidth
                  disabled={pages.length === 0 || jobBusy || isSaving}
                  onClick={onExportSplit}
                >
                  <Scissors size={15} />
                  <span>{jobBusy ? "Splitting…" : "Export Split ZIP"}</span>
                </PrimaryButton>
              </>
            )}

            {activeTab === "images" && (
              <>
                <label className="field">
                  <span>Image format</span>
                  <select
                    value={imageFormat}
                    onChange={(e) => onImageFormatChange(e.target.value as "png" | "jpg")}
                  >
                    <option value="png">PNG (sharp text &amp; diagrams)</option>
                    <option value="jpg">JPG (smaller photos)</option>
                  </select>
                </label>

                <label className="field">
                  <span>Resolution (DPI)</span>
                  <select
                    value={imageDpi}
                    onChange={(e) => onImageDpiChange(Number(e.target.value))}
                  >
                    <option value={72}>72 DPI (compact preview)</option>
                    <option value={150}>150 DPI (balanced)</option>
                    <option value={200}>200 DPI (crisp print)</option>
                    <option value={300}>300 DPI (high detail)</option>
                  </select>
                </label>

                <label className="field">
                  <span>Pages (blank = all {pages.length} pages)</span>
                  <input
                    type="text"
                    value={imageRanges}
                    onChange={(e) => onImageRangesChange(e.target.value)}
                    placeholder={pages.length ? `1-${pages.length}` : "e.g. 1-3, 5"}
                  />
                </label>

                <PrimaryButton
                  size="md"
                  fullWidth
                  disabled={pages.length === 0 || jobBusy || isSaving}
                  onClick={onExportImages}
                >
                  <ImageIcon size={15} />
                  <span>{jobBusy ? "Rendering…" : "Export Images ZIP"}</span>
                </PrimaryButton>
              </>
            )}

            {activeTab === "compress" && (
              <>
                {presets.length > 0 && (
                  <div className="preset-row">
                    {presets.map((pr) => (
                      <button
                        key={pr.id}
                        type="button"
                        className="preset-chip"
                        onClick={() => onApplyPreset(pr)}
                      >
                        {pr.name}
                      </button>
                    ))}
                  </div>
                )}

                <div className="sub-group">
                  <div className="crop-block__head">
                    <span>Submission filename builder</span>
                    <button type="button" className="link-mini" onClick={onApplySafeName}>
                      Apply
                    </button>
                  </div>
                  <div className="name-builder-grid">
                    <input
                      type="text"
                      className="split-name"
                      placeholder="Course (e.g. CS101)"
                      value={courseCode}
                      onChange={(e) => onCourseChange(e.target.value)}
                    />
                    <input
                      type="text"
                      className="split-name"
                      placeholder="Roll No"
                      value={rollNo}
                      onChange={(e) => onRollChange(e.target.value)}
                    />
                  </div>
                  <input
                    type="text"
                    className="split-name"
                    placeholder="Assignment title"
                    value={assignmentName}
                    onChange={(e) => onAssignmentChange(e.target.value)}
                  />
                </div>

                <label className="field">
                  <span>
                    Target limit in decimal bytes ({(targetBytes / (1024 * 1024)).toFixed(2)} MiB)
                  </span>
                  <input
                    type="number"
                    min={10000}
                    step={100000}
                    value={targetBytes}
                    onChange={(e) => onTargetBytesChange(Math.max(10000, Number(e.target.value) || 2_000_000))}
                  />
                </label>

                <label className="check-row">
                  <input
                    type="checkbox"
                    checked={strictUnderLimit}
                    onChange={(e) => onStrictUnderLimitChange(e.target.checked)}
                  />
                  <span>Require strictly under limit (&lt; bytes)</span>
                </label>

                <div className="btn-pair">
                  <button
                    type="button"
                    className="ghost-btn"
                    disabled={pages.length === 0}
                    onClick={onRunCheck}
                  >
                    <CheckCircle2 size={14} /> Check plan
                  </button>
                  <PrimaryButton
                    size="md"
                    disabled={pages.length === 0 || jobBusy || isSaving}
                    onClick={onCompressPdf}
                  >
                    <Minimize2 size={14} />
                    <span>{jobBusy ? "Working…" : "Compress"}</span>
                  </PrimaryButton>
                </div>

                {checkResult && (
                  <div className={`checker-box ${checkResult.ok ? "is-ok" : "is-warn"}`}>
                    <div className="checker-box__head">
                      {checkResult.error_count === 0 && checkResult.warning_count === 0
                        ? "All submission checks passed"
                        : `${checkResult.error_count} error(s), ${checkResult.warning_count} warning(s)`}
                    </div>
                    {checkResult.warnings.length > 0 && (
                      <ul className="checker-list">
                        {checkResult.warnings.map((w, idx) => (
                          <li key={`${w.code}-${idx}`} className={`sev-${w.severity}`}>
                            {w.message}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}

                {activeJob?.output?.meta?.candidates && (
                  <div className="cand-box">
                    <div className="cand-box__title">Compression candidates</div>
                    {activeJob.output.meta.candidates.map((c) => (
                      <div
                        key={c.profile_id}
                        className={`cand-row ${c.profile_id === activeJob.output?.meta?.selected_profile ? "is-picked" : ""}`}
                      >
                        <span>{c.label}</span>
                        <span className="mono">
                          {c.byte_count.toLocaleString("en-US")} B{" "}
                          {c.meets_limit ? "✓" : "×"}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}

            {activeTab === "ocr" && (
              <>
                <div className="ocr-status-card">
                  <div className="ocr-status-card__head">
                    <span>OCR Engine Status</span>
                    <button type="button" className="link-mini" onClick={onRefreshClassify}>
                      <RefreshCw size={12} /> Refresh
                    </button>
                  </div>
                  {classifyResult?.ocr_engine_ready ? (
                    <p className="ocr-note is-ok">
                      Tesseract &amp; OCRmyPDF detected locally. Ready for offline OCR.
                    </p>
                  ) : (
                    <p className="ocr-note">
                      Tesseract / OCRmyPDF are not installed yet. Install optionally via{" "}
                      <code>winget install UB-Mannheim.TesseractOCR</code> +{" "}
                      <code>pip install ocrmypdf</code> (or WSL2). Page classification, search &amp;
                      TXT export still work 100% locally.
                    </p>
                  )}
                </div>

                {classifyResult && (
                  <div className="cls-list">
                    {classifyResult.pages.map((cp) => (
                      <button
                        key={cp.instance_id}
                        type="button"
                        className="cls-row"
                        onClick={() => onSelect(cp.instance_id)}
                      >
                        <span>p.{cp.page_number}</span>
                        <span className={`cls-badge cls-${cp.classification}`}>
                          {cp.classification.replace(/_/g, " ")}
                        </span>
                        <span className="ws-muted">{cp.word_count}w</span>
                      </button>
                    ))}
                  </div>
                )}

                <div className="sub-group">
                  <label className="field">
                    <span>Search text across workspace</span>
                    <div className="search-row">
                      <input
                        type="text"
                        placeholder="e.g. conflict serializability"
                        value={searchQuery}
                        onChange={(e) => onSearchQueryChange(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") onRunSearch();
                        }}
                      />
                      <button type="button" className="ghost-btn" onClick={onRunSearch} aria-label="Search">
                        <Search size={14} />
                      </button>
                    </div>
                  </label>

                  {searchResult && (
                    <div className="search-hits">
                      {searchResult.match_count === 0 ? (
                        <p className="ws-hint">No matches for &ldquo;{searchResult.query}&rdquo;.</p>
                      ) : (
                        searchResult.matches.map((m) => (
                          <button
                            key={`${m.instance_id}-${m.page_number}`}
                            type="button"
                            className="hit-row"
                            onClick={() => onSelect(m.instance_id)}
                          >
                            <strong>
                              Page {m.page_number} · {m.source_display_name}
                            </strong>
                            <span>{m.snippet}</span>
                          </button>
                        ))
                      )}
                    </div>
                  )}
                </div>

                <div className="btn-pair">
                  {projectId && (
                    <a
                      href={`/projects/${encodeURIComponent(projectId)}/text`}
                      className="ghost-btn"
                      download="pdfuse-transcript.txt"
                    >
                      <Download size={14} /> TXT
                    </a>
                  )}
                  <PrimaryButton
                    size="md"
                    disabled={
                      pages.length === 0 ||
                      jobBusy ||
                      !classifyResult?.ocr_engine_ready
                    }
                    onClick={onRunOcr}
                    title={
                      classifyResult?.ocr_engine_ready
                        ? "Run local OCRmyPDF"
                        : "Install Tesseract + OCRmyPDF to run OCR"
                    }
                  >
                    <ScanText size={14} />
                    <span>{jobBusy ? "Running…" : "Run OCR"}</span>
                  </PrimaryButton>
                </div>
              </>
            )}

            {/* Background Worker Progress / Cancel / Retry / Verified Output */}
            {activeJob && (jobBusy || activeJob.status === "failed" || activeJob.status === "cancelled") && (
              <div className={`job-card job-card--${activeJob.status}`}>
                <div className="job-card__head">
                  <span>
                    {activeJob.status === "queued"
                      ? "Queued locally…"
                      : activeJob.status === "running"
                        ? `Processing… ${activeJob.progress}%`
                        : activeJob.status === "cancelled"
                          ? "Job cancelled"
                          : "Job failed"}
                  </span>
                  {jobBusy ? (
                    <button
                      type="button"
                      className="link-mini"
                      onClick={() => onCancelJob(activeJob.id)}
                    >
                      <X size={13} /> Cancel
                    </button>
                  ) : (
                    <button type="button" className="link-mini" onClick={onRetryJob}>
                      <RefreshCw size={13} /> Retry
                    </button>
                  )}
                </div>
                {jobBusy && (
                  <div className="progress-track">
                    <div className="progress-fill" style={{ width: `${Math.max(8, activeJob.progress)}%` }} />
                  </div>
                )}
                {activeJob.error && <p className="job-card__err">{activeJob.error}</p>}
              </div>
            )}

            {activeJob?.status === "completed" && activeJob.output && (
              <div className="ws-result-card">
                <div className="ws-result-card__title">
                  <ShieldCheck size={16} /> Verified local export
                </div>
                <div className="ws-result-row">
                  <span>Filename</span>
                  <strong title={activeJob.output.filename}>{activeJob.output.filename}</strong>
                </div>
                <div className="ws-result-row">
                  <span>Exact size</span>
                  <strong className="mono">{formatBytes(activeJob.output.byte_count)}</strong>
                </div>
                <div className="ws-result-row">
                  <span>Output pages</span>
                  <strong>{activeJob.output.page_count}</strong>
                </div>
                {activeJob.output.mime_type === "application/pdf" && (
                  <div className="ws-result-row">
                    <span>Searchable text</span>
                    <strong>
                      {activeJob.output.has_searchable_text ? "Preserved" : "None detected"}
                    </strong>
                  </div>
                )}
                <a
                  href={activeJob.output.download_url}
                  download={activeJob.output.filename}
                  className="ws-download-btn"
                >
                  <Download size={15} /> Download {activeJob.output.mime_type === "application/zip" ? "ZIP" : "PDF"}
                </a>
              </div>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}
