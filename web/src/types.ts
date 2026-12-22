export interface CropBox {
  top: number;
  right: number;
  bottom: number;
  left: number;
}

export interface CleanupOptions {
  grayscale: boolean;
  contrast: number;
  shadow_reduction: number;
}

export interface PlacedPage {
  instance_id: string;
  source_id: string;
  source_display_name: string;
  source_detected_type: string;
  source_page_index: number; // 0-based internal
  display_page_number: number; // 1-based original page
  position: number;
  rotation: number;
  crop: CropBox;
  cleanup: CleanupOptions;
  has_text: boolean;
  width_pt: number;
  height_pt: number;
}

export interface ProjectSummary {
  id: string;
  title: string;
  revision: number;
  source_count: number;
  page_count: number;
  created_at: string;
  updated_at: string;
}

export interface RecentFileEntry {
  id: string;
  title: string;
  updated_at: string;
  source_count: number;
  page_count: number;
  total_bytes: number;
}

export interface ProjectDetail {
  id: string;
  title: string;
  revision: number;
  created_at: string;
  updated_at: string;
  sources: SourceItem[];
  pages: PlacedPage[];
}

export interface UploadError {
  display_name: string;
  error: string;
}

export interface UploadResponse {
  sources: SourceItem[];
  added_pages: PlacedPage[];
  errors: UploadError[];
  project_revision: number;
}

export interface PageNumbersOptions {
  enabled: boolean;
  position: "bottom-center" | "bottom-right" | "bottom-left";
  format: "number" | "page_of_total" | "page_label";
  start_number: number;
  skip_first: boolean;
}

export interface SplitSectionInput {
  id: string;
  name: string;
  ranges: string;
}

export interface SourceItem {
  id: string;
  project_id: string;
  display_name: string;
  detected_type: string;
  mime_type: string;
  byte_count: number;
  page_count: number;
  sha256: string;
  has_text: boolean;
  warnings: string[];
  created_at: string;
}

export interface SubmissionWarning {
  code: string;
  severity: "info" | "warning" | "error";
  page: number | null;
  message: string;
}

export interface SubmissionCheckResult {
  page_count: number;
  max_bytes: number | null;
  strict_under_limit: boolean;
  last_export_bytes: number | null;
  error_count: number;
  warning_count: number;
  ok: boolean;
  warnings: SubmissionWarning[];
}

export interface CompressionCandidate {
  profile_id: string;
  label: string;
  dpi: number | null;
  quality: number | null;
  byte_count: number;
  mib: number;
  meets_limit: boolean;
  readable: boolean;
}

export interface ClassifiedPage {
  page_number: number;
  instance_id: string;
  source_display_name: string;
  classification: "digital_text" | "image_only_scan" | "mixed" | "blank";
  word_count: number;
  image_coverage: number;
  needs_ocr: boolean;
}

export interface ClassifyResult {
  ocr_engine_ready: boolean;
  tesseract_installed: boolean;
  ocrmypdf_installed: boolean;
  pages: ClassifiedPage[];
}

export interface SearchMatch {
  page_number: number;
  instance_id: string;
  source_display_name: string;
  source_page: number;
  snippet: string;
}

export interface SearchResult {
  query: string;
  match_count: number;
  matches: SearchMatch[];
}

export interface PresetItem {
  id: string;
  name: string;
  config: Record<string, unknown>;
  created_at: string;
}

export interface JobRequestPayload {
  project_id: string;
  revision: number;
  request_id: string;
  operation: "export" | "split" | "images" | "nup" | "compress" | "ocr";
  filename?: string;
  page_size?: "a4" | "preserve";
  page_numbers?: PageNumbersOptions;
  pages_per_sheet?: 1 | 2 | 4 | 6;
  notes_margin?: boolean;
  split_sections?: Array<{ name: string; ranges: string }>;
  image_format?: "png" | "jpg";
  image_dpi?: number;
  page_ranges?: string;
  target_bytes?: number;
  strict_under_limit?: boolean;
  ocr_languages?: string[];
  ocr_deskew?: boolean;
}

export interface OutputInfo {
  id: string;
  filename: string;
  mime_type: string;
  byte_count: number;
  page_count: number;
  has_searchable_text: boolean;
  verified: boolean;
  sha256: string;
  download_url: string;
  meta?: {
    selected_profile?: string;
    target_bytes?: number;
    strict_under_limit?: boolean;
    meets_limit?: boolean;
    candidates?: CompressionCandidate[];
  };
}

export interface JobOut {
  id: string;
  project_id: string;
  project_revision: number;
  request_id: string;
  operation: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  progress: number;
  warnings: string[];
  error: string | null;
  output: OutputInfo | null;
  created_at: string;
  updated_at: string;
}

export interface Capabilities {
  zero_cost_local: boolean;
  offline_core_ready: boolean;
  features: Record<string, { available: boolean; step: number; reason: string | null }>;
  engines: Record<string, { available: boolean; version?: string | null; languages?: string[]; license: string }>;
}

export type AppView = "home" | "files" | "workspace" | "all-tools";
export type ToolId = "merge" | "split" | "compress" | "edit" | "convert" | "ocr";
export type WorkspaceTab = "export" | "split" | "images" | "compress" | "ocr";

export const EMPTY_CROP: CropBox = { top: 0, right: 0, bottom: 0, left: 0 };
export const DEFAULT_CLEANUP: CleanupOptions = {
  grayscale: false,
  contrast: 1.0,
  shadow_reduction: 0.0,
};
