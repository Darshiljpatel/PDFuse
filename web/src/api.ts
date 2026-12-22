import type {
  Capabilities,
  ClassifyResult,
  JobOut,
  JobRequestPayload,
  PlacedPage,
  PresetItem,
  ProjectDetail,
  ProjectSummary,
  SearchResult,
  SubmissionCheckResult,
  UploadResponse,
} from "./types";

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        message = data.detail;
      } else if (typeof data?.detail?.message === "string") {
        message = data.detail.message;
      }
    } catch {
      // Keep status fallback
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export async function getCapabilities(): Promise<Capabilities> {
  return handleJson(await fetch("/capabilities"));
}

export async function listProjects(): Promise<ProjectSummary[]> {
  return handleJson(await fetch("/projects"));
}

export async function createProject(title = "Untitled Workspace"): Promise<ProjectDetail> {
  return handleJson(
    await fetch("/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title }),
    }),
  );
}

export async function getProject(projectId: string): Promise<ProjectDetail> {
  return handleJson(await fetch(`/projects/${encodeURIComponent(projectId)}`));
}

export async function deleteProject(projectId: string): Promise<void> {
  const res = await fetch(`/projects/${encodeURIComponent(projectId)}`, {
    method: "DELETE",
  });
  if (!res.ok && res.status !== 204) {
    throw new Error(`Could not delete workspace (${res.status})`);
  }
}

export async function saveProjectPlan(
  projectId: string,
  expectedRevision: number,
  pages: PlacedPage[],
  title?: string,
): Promise<ProjectDetail> {
  return handleJson(
    await fetch(`/projects/${encodeURIComponent(projectId)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title,
        expected_revision: expectedRevision,
        pages: pages.map((p) => ({
          instance_id: p.instance_id,
          source_id: p.source_id,
          source_page_index: p.source_page_index,
          rotation: p.rotation,
          crop: p.crop ?? { top: 0, right: 0, bottom: 0, left: 0 },
          cleanup: p.cleanup ?? { grayscale: false, contrast: 1.0, shadow_reduction: 0.0 },
        })),
      }),
    }),
  );
}

export async function insertBlankPage(projectId: string): Promise<UploadResponse> {
  return handleJson(
    await fetch(`/projects/${encodeURIComponent(projectId)}/blank`, {
      method: "POST",
    }),
  );
}

export async function uploadSources(projectId: string, files: File[]): Promise<UploadResponse> {
  const form = new FormData();
  for (const file of files) {
    form.append("files", file);
  }
  return handleJson(
    await fetch(`/projects/${encodeURIComponent(projectId)}/sources`, {
      method: "POST",
      body: form,
    }),
  );
}

export function createRequestId(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `req-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export async function submitJob(payload: JobRequestPayload): Promise<JobOut> {
  return handleJson(
    await fetch("/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  );
}

export async function getJob(jobId: string): Promise<JobOut> {
  return handleJson(await fetch(`/jobs/${encodeURIComponent(jobId)}`));
}

export async function cancelJob(jobId: string): Promise<JobOut> {
  return handleJson(
    await fetch(`/jobs/${encodeURIComponent(jobId)}`, {
      method: "DELETE",
    }),
  );
}

export async function runSubmissionCheck(
  projectId: string,
  payload: {
    max_bytes?: number;
    strict_under_limit?: boolean;
    min_pages?: number;
    max_pages?: number;
    last_export_bytes?: number;
  },
): Promise<SubmissionCheckResult> {
  return handleJson(
    await fetch(`/projects/${encodeURIComponent(projectId)}/check`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  );
}

export async function classifyProjectPages(projectId: string): Promise<ClassifyResult> {
  return handleJson(await fetch(`/projects/${encodeURIComponent(projectId)}/classify`));
}

export async function searchProjectText(projectId: string, query: string): Promise<SearchResult> {
  return handleJson(
    await fetch(`/projects/${encodeURIComponent(projectId)}/search`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    }),
  );
}

export async function listPresets(): Promise<PresetItem[]> {
  return handleJson(await fetch("/presets"));
}

export async function createPreset(name: string, config: Record<string, unknown>): Promise<PresetItem> {
  return handleJson(
    await fetch("/presets", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, config }),
    }),
  );
}

export function formatBytes(bytes: number): string {
  const exact = bytes.toLocaleString("en-US");
  const mb = (bytes / 1_000_000).toFixed(2);
  const mib = (bytes / (1024 * 1024)).toFixed(2);
  return `${exact} B (${mb} MB / ${mib} MiB)`;
}

export function formatShortBytes(bytes: number): string {
  if (bytes <= 0) return "0 KB";
  if (bytes < 1000) return `${bytes} B`;
  if (bytes < 1_000_000) return `${Math.round(bytes / 1000)} KB`;
  return `${(bytes / 1_000_000).toFixed(1)} MB`;
}

export function formatRelativeDate(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  const now = new Date();
  const timeStr = dt.toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
  });
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const startOfDate = new Date(dt.getFullYear(), dt.getMonth(), dt.getDate()).getTime();
  const diffDays = Math.round((startOfToday - startOfDate) / 86_400_000);
  if (diffDays === 0) return `Today, ${timeStr}`;
  if (diffDays === 1) return `Yesterday, ${timeStr}`;
  const dateStr = dt.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
  });
  return `${dateStr}, ${timeStr}`;
}

export function newInstanceId(): string {
  const rand =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID().replace(/-/g, "").slice(0, 16)
      : `${Date.now().toString(16)}${Math.random().toString(16).slice(2, 10)}`;
  return `pg_${rand}`;
}
