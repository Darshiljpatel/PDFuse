import { useCallback, useEffect, useRef, useState } from "react";
import type { DragEndEvent } from "@dnd-kit/core";
import { arrayMove } from "@dnd-kit/sortable";
import { AlertCircle, CheckCircle2, FolderPlus } from "lucide-react";
import {
  cancelJob,
  classifyProjectPages,
  createProject,
  createRequestId,
  deleteProject,
  getCapabilities,
  getJob,
  getProject,
  insertBlankPage,
  listPresets,
  listProjects,
  newInstanceId,
  runSubmissionCheck,
  saveProjectPlan,
  searchProjectText,
  submitJob,
  uploadSources,
} from "./api";
import { AllToolsView } from "./components/AllToolsView";
import { HelpModal } from "./components/HelpModal";
import { Navbar } from "./components/Navbar";
import { PrimaryButton } from "./components/PrimaryButton";
import { QuickTools } from "./components/QuickTools";
import { RecentFiles } from "./components/RecentFiles";
import type { ToolDefinition } from "./components/ToolCard";
import { UploadDropzone } from "./components/UploadDropzone";
import { WorkspaceView } from "./components/WorkspaceView";
import {
  DEFAULT_CLEANUP,
  EMPTY_CROP,
  type AppView,
  type Capabilities,
  type ClassifyResult,
  type CleanupOptions,
  type CropBox,
  type JobOut,
  type JobRequestPayload,
  type PageNumbersOptions,
  type PlacedPage,
  type PresetItem,
  type ProjectDetail,
  type RecentFileEntry,
  type SearchResult,
  type SourceItem,
  type SplitSectionInput,
  type SubmissionCheckResult,
  type UploadError,
  type WorkspaceTab,
} from "./types";

const STORAGE_PROJECT_KEY = "pdfuse.activeProjectId";

export function App() {
  const [view, setView] = useState<AppView>("home");
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null);
  const [helpOpen, setHelpOpen] = useState(false);

  const [recentFiles, setRecentFiles] = useState<RecentFileEntry[]>([]);
  const [loadingRecents, setLoadingRecents] = useState(true);

  const [projectId, setProjectId] = useState<string | null>(null);
  const [title, setTitle] = useState("Untitled Workspace");
  const [revision, setRevision] = useState(1);
  const [sources, setSources] = useState<SourceItem[]>([]);
  const [pages, setPages] = useState<PlacedPage[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const [past, setPast] = useState<PlacedPage[][]>([]);
  const [future, setFuture] = useState<PlacedPage[][]>([]);

  const [uploadErrors, setUploadErrors] = useState<UploadError[]>([]);
  const [notice, setNotice] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

  // Step 2 workspace controls
  const [workspaceTab, setWorkspaceTab] = useState<WorkspaceTab>("export");
  const [exportFilename, setExportFilename] = useState("pdfuse-submission");
  const [pageSizeMode, setPageSizeMode] = useState<"a4" | "preserve">("a4");
  const [pageNumbers, setPageNumbers] = useState<PageNumbersOptions>({
    enabled: false,
    position: "bottom-center",
    format: "page_of_total",
    start_number: 1,
    skip_first: false,
  });
  const [pagesPerSheet, setPagesPerSheet] = useState<1 | 2 | 4 | 6>(1);
  const [notesMargin, setNotesMargin] = useState(false);
  const [splitSections, setSplitSections] = useState<SplitSectionInput[]>([
    { id: "sec_1", name: "Part 1", ranges: "1-2" },
    { id: "sec_2", name: "Part 2", ranges: "3" },
  ]);
  const [imageFormat, setImageFormat] = useState<"png" | "jpg">("png");
  const [imageDpi, setImageDpi] = useState(150);
  const [imageRanges, setImageRanges] = useState("");

  // Step 3: Presets, Submission Checker & Adaptive Compression
  const [presets, setPresets] = useState<PresetItem[]>([]);
  const [targetBytes, setTargetBytes] = useState(2_000_000);
  const [strictUnderLimit, setStrictUnderLimit] = useState(true);
  const [checkResult, setCheckResult] = useState<SubmissionCheckResult | null>(null);
  const [courseCode, setCourseCode] = useState("");
  const [rollNo, setRollNo] = useState("");
  const [assignmentName, setAssignmentName] = useState("");

  // Step 4: OCR Classification & Local Search
  const [classifyResult, setClassifyResult] = useState<ClassifyResult | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResult, setSearchResult] = useState<SearchResult | null>(null);

  // Async background job tracking
  const [activeJob, setActiveJob] = useState<JobOut | null>(null);
  const lastJobPayloadRef = useRef<Omit<JobRequestPayload, "request_id" | "revision"> | null>(null);
  const pollTimerRef = useRef<number | null>(null);

  const revisionRef = useRef(revision);
  revisionRef.current = revision;

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current !== null) {
      window.clearTimeout(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  useEffect(() => () => stopPolling(), [stopPolling]);

  const pollJob = useCallback(
    (jobId: string) => {
      stopPolling();
      const tick = async () => {
        try {
          const job = await getJob(jobId);
          setActiveJob(job);
          if (job.status === "queued" || job.status === "running") {
            pollTimerRef.current = window.setTimeout(() => void tick(), 250);
          } else if (job.status === "completed" && job.output) {
            setNotice({
              kind: "ok",
              text: `Verified export ready: ${job.output.page_count} page${job.output.page_count === 1 ? "" : "s"}, ${job.output.byte_count.toLocaleString("en-US")} bytes.`,
            });
          } else if (job.status === "cancelled") {
            setNotice({ kind: "ok", text: "Job cancelled. Original sources remain intact." });
          } else if (job.status === "failed") {
            setNotice({ kind: "error", text: job.error || "Job failed. You can retry." });
          }
        } catch {
          pollTimerRef.current = window.setTimeout(() => void tick(), 600);
        }
      };
      pollTimerRef.current = window.setTimeout(() => void tick(), 180);
    },
    [stopPolling],
  );

  const hydrateProject = useCallback(
    (proj: ProjectDetail) => {
      stopPolling();
      setProjectId(proj.id);
      setTitle(proj.title);
      setRevision(proj.revision);
      setSources(proj.sources);
      setPages(
        proj.pages.map((p) => ({
          ...p,
          crop: p.crop ?? { ...EMPTY_CROP },
          cleanup: p.cleanup ?? { ...DEFAULT_CLEANUP },
        })),
      );
      setSelectedId(proj.pages[0]?.instance_id ?? null);
      setPast([]);
      setFuture([]);
      setActiveJob(null);
      setCheckResult(null);
      setClassifyResult(null);
      setSearchResult(null);
      setUploadErrors([]);
      localStorage.setItem(STORAGE_PROJECT_KEY, proj.id);
      if (proj.pages.length >= 2) {
        const mid = Math.ceil(proj.pages.length / 2);
        setSplitSections([
          { id: "sec_1", name: "Part 1", ranges: `1-${mid}` },
          {
            id: "sec_2",
            name: "Part 2",
            ranges: mid + 1 === proj.pages.length ? `${proj.pages.length}` : `${mid + 1}-${proj.pages.length}`,
          },
        ]);
      } else if (proj.pages.length === 1) {
        setSplitSections([{ id: "sec_1", name: "Part 1", ranges: "1" }]);
      }
    },
    [stopPolling],
  );

  const refreshRecentFiles = useCallback(async () => {
    setLoadingRecents(true);
    try {
      const summaries = await listProjects();
      const nonEmpty = summaries.filter((s) => s.source_count > 0 || s.page_count > 0);
      const top = nonEmpty.slice(0, 12);
      const details = await Promise.all(
        top.map(async (s) => {
          try {
            const d = await getProject(s.id);
            const totalBytes = d.sources.reduce((acc, src) => acc + src.byte_count, 0);
            return {
              id: d.id,
              title: d.title,
              updated_at: d.updated_at,
              source_count: d.sources.length,
              page_count: d.pages.length,
              total_bytes: totalBytes,
            } satisfies RecentFileEntry;
          } catch {
            return null;
          }
        }),
      );
      setRecentFiles(details.filter((item): item is RecentFileEntry => item !== null));
    } catch {
      setRecentFiles([]);
    } finally {
      setLoadingRecents(false);
    }
  }, []);

  useEffect(() => {
    void getCapabilities().then(setCapabilities).catch(() => {});
    void listPresets().then(setPresets).catch(() => {});
    void refreshRecentFiles();
  }, [refreshRecentFiles]);

  const ensureWorkspace = useCallback(
    async (preferredTitle?: string): Promise<string> => {
      if (projectId) return projectId;
      const savedId = localStorage.getItem(STORAGE_PROJECT_KEY);
      if (savedId) {
        try {
          const existing = await getProject(savedId);
          hydrateProject(existing);
          return existing.id;
        } catch {
          localStorage.removeItem(STORAGE_PROJECT_KEY);
        }
      }
      const created = await createProject(preferredTitle || "Untitled Workspace");
      hydrateProject(created);
      return created.id;
    },
    [hydrateProject, projectId],
  );

  const openExistingProject = useCallback(
    async (id: string) => {
      setNotice(null);
      try {
        const proj = await getProject(id);
        hydrateProject(proj);
        setWorkspaceTab("export");
        setView("workspace");
      } catch (err) {
        setNotice({
          kind: "error",
          text: err instanceof Error ? err.message : "Could not open workspace.",
        });
      }
    },
    [hydrateProject],
  );

  const handleNewProject = useCallback(async () => {
    setNotice(null);
    try {
      const proj = await createProject("New Workspace");
      hydrateProject(proj);
      setWorkspaceTab("export");
      setView("workspace");
      setNotice({ kind: "ok", text: "Created a fresh local workspace." });
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not create workspace.",
      });
    }
  }, [hydrateProject]);

  const handleDeleteProject = useCallback(
    async (id: string) => {
      try {
        await deleteProject(id);
        if (projectId === id) {
          stopPolling();
          setProjectId(null);
          setSources([]);
          setPages([]);
          setSelectedId(null);
          setActiveJob(null);
          localStorage.removeItem(STORAGE_PROJECT_KEY);
        }
        await refreshRecentFiles();
        setNotice({ kind: "ok", text: "Deleted local workspace." });
      } catch (err) {
        setNotice({
          kind: "error",
          text: err instanceof Error ? err.message : "Could not delete workspace.",
        });
      }
    },
    [projectId, refreshRecentFiles, stopPolling],
  );

  const persistPlan = useCallback(
    async (pid: string, nextPages: PlacedPage[], nextTitle?: string) => {
      setIsSaving(true);
      try {
        const updated = await saveProjectPlan(pid, revisionRef.current, nextPages, nextTitle);
        setRevision(updated.revision);
        setPages(
          updated.pages.map((p) => ({
            ...p,
            crop: p.crop ?? { ...EMPTY_CROP },
            cleanup: p.cleanup ?? { ...DEFAULT_CLEANUP },
          })),
        );
        return updated;
      } catch (err) {
        setNotice({
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to save page order.",
        });
        return null;
      } finally {
        setIsSaving(false);
      }
    },
    [],
  );

  const commitPages = useCallback(
    (nextPages: PlacedPage[], note?: string) => {
      if (!projectId) return;
      const reindexed = nextPages.map((p, idx) => ({ ...p, position: idx }));
      setPast((prev) => [...prev.slice(-29), pages]);
      setFuture([]);
      setPages(reindexed);
      setActiveJob(null);
      if (note) setNotice({ kind: "ok", text: note });
      void persistPlan(projectId, reindexed);
    },
    [pages, persistPlan, projectId],
  );

  const handleUndo = useCallback(() => {
    if (!projectId || past.length === 0) return;
    const previous = past[past.length - 1];
    setPast((p) => p.slice(0, -1));
    setFuture((f) => [pages, ...f.slice(0, 29)]);
    setPages(previous);
    setActiveJob(null);
    setNotice({ kind: "ok", text: "Undid last change." });
    void persistPlan(projectId, previous);
  }, [pages, past, persistPlan, projectId]);

  const handleRedo = useCallback(() => {
    if (!projectId || future.length === 0) return;
    const next = future[0];
    setFuture((f) => f.slice(1));
    setPast((p) => [...p.slice(-29), pages]);
    setPages(next);
    setActiveJob(null);
    setNotice({ kind: "ok", text: "Redid change." });
    void persistPlan(projectId, next);
  }, [future, pages, persistPlan, projectId]);

  const handleFilesSelected = useCallback(
    async (fileList: FileList | File[], createFreshIfFromHome = false) => {
      const files = Array.from(fileList);
      if (files.length === 0) return;

      setIsUploading(true);
      setNotice(null);
      setUploadErrors([]);

      try {
        let targetId: string;
        let currentPages = pages;
        if (createFreshIfFromHome) {
          const suggested = files[0].name.replace(/\.[^.]+$/, "") || "Untitled Workspace";
          const proj = await createProject(suggested.slice(0, 80));
          hydrateProject(proj);
          targetId = proj.id;
          currentPages = [];
        } else {
          targetId = await ensureWorkspace();
        }

        const res = await uploadSources(targetId, files);
        setRevision(res.project_revision);

        if (res.sources.length > 0) {
          const normalizedAdded = res.added_pages.map((p) => ({
            ...p,
            crop: p.crop ?? { ...EMPTY_CROP },
            cleanup: p.cleanup ?? { ...DEFAULT_CLEANUP },
          }));
          setSources((prev) => (createFreshIfFromHome ? res.sources : [...prev, ...res.sources]));
          setPast((prev) => [...prev.slice(-29), currentPages]);
          setFuture([]);
          const mergedCount = createFreshIfFromHome
            ? normalizedAdded.length
            : currentPages.length + normalizedAdded.length;
          setPages((prev) =>
            createFreshIfFromHome ? normalizedAdded : [...prev, ...normalizedAdded],
          );
          if (createFreshIfFromHome || !selectedId) {
            setSelectedId(normalizedAdded[0]?.instance_id ?? null);
          }
          if (createFreshIfFromHome && mergedCount >= 2) {
            const mid = Math.ceil(mergedCount / 2);
            setSplitSections([
              { id: "sec_1", name: "Part 1", ranges: `1-${mid}` },
              {
                id: "sec_2",
                name: "Part 2",
                ranges: mid + 1 === mergedCount ? `${mergedCount}` : `${mid + 1}-${mergedCount}`,
              },
            ]);
          }
          setActiveJob(null);
          setView("workspace");
          setNotice({
            kind: "ok",
            text: `Imported ${res.sources.length} file${res.sources.length === 1 ? "" : "s"} (${normalizedAdded.length} page${normalizedAdded.length === 1 ? "" : "s"}).`,
          });
          void refreshRecentFiles();
        }

        if (res.errors.length > 0) {
          setUploadErrors(res.errors);
        }
      } catch (err) {
        setNotice({
          kind: "error",
          text: err instanceof Error ? err.message : "Upload failed.",
        });
      } finally {
        setIsUploading(false);
      }
    },
    [ensureWorkspace, hydrateProject, pages, refreshRecentFiles, selectedId],
  );

  const handleInsertBlank = useCallback(async () => {
    try {
      const targetId = await ensureWorkspace("Untitled Workspace");
      const res = await insertBlankPage(targetId);
      setRevision(res.project_revision);
      const added = res.added_pages.map((p) => ({
        ...p,
        crop: p.crop ?? { ...EMPTY_CROP },
        cleanup: p.cleanup ?? { ...DEFAULT_CLEANUP },
      }));
      setSources((prev) => [...prev, ...res.sources]);
      setPast((prev) => [...prev.slice(-29), pages]);
      setFuture([]);
      setPages((prev) => [...prev, ...added]);
      setSelectedId(added[0]?.instance_id ?? selectedId);
      setActiveJob(null);
      setNotice({ kind: "ok", text: "Inserted blank A4 page." });
      void refreshRecentFiles();
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not insert blank page.",
      });
    }
  }, [ensureWorkspace, pages, refreshRecentFiles, selectedId]);

  const handleReversePages = useCallback(() => {
    if (pages.length < 2) return;
    commitPages([...pages].reverse(), "Reversed page order.");
  }, [commitPages, pages]);

  const handleSelectTool = useCallback(
    async (tool: ToolDefinition) => {
      if (tool.available) {
        setNotice(null);
        const tabMap: Record<string, WorkspaceTab> = {
          merge: "export",
          split: "split",
          compress: "compress",
          ocr: "ocr",
        };
        const pid = await ensureWorkspace(
          tool.id === "split"
            ? "Split Workspace"
            : tool.id === "compress"
              ? "Compress Workspace"
              : tool.id === "ocr"
                ? "OCR Workspace"
                : "Merge Workspace",
        );
        const nextTab = tabMap[tool.id] ?? "export";
        setWorkspaceTab(nextTab);
        setView("workspace");
        if (nextTab === "ocr") {
          void classifyProjectPages(pid).then(setClassifyResult).catch(() => {});
        }
        return;
      }
      setNotice({
        kind: "ok",
        text: `${tool.title} is scheduled for a future milestone (${tool.stepLabel}).`,
      });
    },
    [ensureWorkspace],
  );

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    if (!over || active.id === over.id) return;
    const oldIndex = pages.findIndex((p) => p.instance_id === active.id);
    const newIndex = pages.findIndex((p) => p.instance_id === over.id);
    if (oldIndex < 0 || newIndex < 0) return;
    commitPages(
      arrayMove(pages, oldIndex, newIndex),
      `Moved page ${oldIndex + 1} to position ${newIndex + 1}.`,
    );
  };

  const rotatePage = (instanceId: string) => {
    const next = pages.map((p) =>
      p.instance_id === instanceId ? { ...p, rotation: (p.rotation + 90) % 360 } : p,
    );
    commitPages(next, "Rotated page 90° clockwise.");
  };

  const updateCrop = (instanceId: string, crop: CropBox) => {
    const next = pages.map((p) => (p.instance_id === instanceId ? { ...p, crop } : p));
    commitPages(next);
  };

  const updateCleanup = (instanceId: string, cleanup: CleanupOptions) => {
    const next = pages.map((p) => (p.instance_id === instanceId ? { ...p, cleanup } : p));
    commitPages(next);
  };

  const handleApplyPreset = (preset: PresetItem) => {
    const cfg = preset.config || {};
    if (typeof cfg.max_bytes === "number") setTargetBytes(cfg.max_bytes);
    if (typeof cfg.strict_under_limit === "boolean") setStrictUnderLimit(cfg.strict_under_limit);
    if (cfg.page_size === "a4" || cfg.page_size === "preserve") setPageSizeMode(cfg.page_size);
    if (cfg.pages_per_sheet === 2 || cfg.pages_per_sheet === 4 || cfg.pages_per_sheet === 6) {
      setPagesPerSheet(cfg.pages_per_sheet);
    }
    if (typeof cfg.notes_margin === "boolean") setNotesMargin(cfg.notes_margin);
    if (typeof cfg.page_numbers === "boolean") {
      setPageNumbers((prev) => ({ ...prev, enabled: Boolean(cfg.page_numbers) }));
    }
    setNotice({ kind: "ok", text: `Applied preset: ${preset.name}.` });
  };

  const handleApplySafeName = () => {
    const parts = [courseCode, rollNo, assignmentName]
      .map((s) => s.trim().replace(/\s+/g, "_"))
      .filter(Boolean);
    if (parts.length > 0) {
      setExportFilename(parts.join("_"));
      setNotice({ kind: "ok", text: `Updated filename to ${parts.join("_")}.pdf` });
    }
  };

  const handleRunCheck = async () => {
    if (!projectId) return;
    try {
      const res = await runSubmissionCheck(projectId, {
        max_bytes: targetBytes,
        strict_under_limit: strictUnderLimit,
        last_export_bytes: activeJob?.output?.byte_count,
      });
      setCheckResult(res);
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not run submission check.",
      });
    }
  };

  const handleCompressPdf = () => {
    if (!projectId || pages.length === 0) return;
    void launchJob({
      project_id: projectId,
      operation: "compress",
      filename: exportFilename || `${title}-compressed`,
      page_size: pageSizeMode,
      target_bytes: targetBytes,
      strict_under_limit: strictUnderLimit,
    });
  };

  const handleRefreshClassify = async () => {
    if (!projectId) return;
    try {
      setClassifyResult(await classifyProjectPages(projectId));
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not classify pages.",
      });
    }
  };

  const handleRunSearch = async () => {
    if (!projectId || !searchQuery.trim()) return;
    try {
      setSearchResult(await searchProjectText(projectId, searchQuery));
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof Error ? err.message : "Search failed.",
      });
    }
  };

  const handleRunOcr = () => {
    if (!projectId || pages.length === 0) return;
    void launchJob({
      project_id: projectId,
      operation: "ocr",
      filename: exportFilename || `${title}-ocr`,
      page_size: pageSizeMode,
      ocr_languages: ["eng"],
      ocr_deskew: true,
    });
  };

  const duplicatePage = (instanceId: string) => {
    const idx = pages.findIndex((p) => p.instance_id === instanceId);
    if (idx < 0) return;
    const orig = pages[idx];
    const copy: PlacedPage = {
      ...orig,
      crop: { ...(orig.crop ?? EMPTY_CROP) },
      instance_id: newInstanceId(),
      position: idx + 1,
    };
    const next = [...pages.slice(0, idx + 1), copy, ...pages.slice(idx + 1)];
    setSelectedId(copy.instance_id);
    commitPages(next, `Duplicated page ${idx + 1}. Copy rotates and crops independently.`);
  };

  const removePage = (instanceId: string) => {
    const idx = pages.findIndex((p) => p.instance_id === instanceId);
    if (idx < 0) return;
    const next = pages.filter((p) => p.instance_id !== instanceId);
    if (selectedId === instanceId) {
      setSelectedId(next[Math.min(idx, next.length - 1)]?.instance_id ?? null);
    }
    commitPages(next, `Removed page ${idx + 1} from export plan.`);
  };

  const movePageBy = (instanceId: string, offset: number) => {
    const idx = pages.findIndex((p) => p.instance_id === instanceId);
    const target = idx + offset;
    if (idx < 0 || target < 0 || target >= pages.length) return;
    commitPages(
      arrayMove(pages, idx, target),
      `Moved page ${idx + 1} to position ${target + 1}.`,
    );
  };

  const launchJob = useCallback(
    async (basePayload: Omit<JobRequestPayload, "request_id" | "revision">) => {
      stopPolling();
      setNotice(null);
      lastJobPayloadRef.current = basePayload;
      try {
        const job = await submitJob({
          ...basePayload,
          revision: revisionRef.current,
          request_id: createRequestId(),
        });
        setActiveJob(job);
        if (job.status === "queued" || job.status === "running") {
          pollJob(job.id);
        }
      } catch (err) {
        setNotice({
          kind: "error",
          text: err instanceof Error ? err.message : "Could not start job.",
        });
      }
    },
    [pollJob, stopPolling],
  );

  const handleExportPdf = () => {
    if (!projectId || pages.length === 0) return;
    void launchJob({
      project_id: projectId,
      operation: pagesPerSheet > 1 ? "nup" : "export",
      filename: exportFilename || title,
      page_size: pageSizeMode,
      page_numbers: pageNumbers,
      pages_per_sheet: pagesPerSheet,
      notes_margin: notesMargin,
    });
  };

  const handleExportSplit = () => {
    if (!projectId || pages.length === 0) return;
    void launchJob({
      project_id: projectId,
      operation: "split",
      filename: exportFilename || `${title}-split`,
      page_size: pageSizeMode,
      page_numbers: pageNumbers,
      split_sections: splitSections.map((s) => ({ name: s.name, ranges: s.ranges })),
    });
  };

  const handleExportImages = () => {
    if (!projectId || pages.length === 0) return;
    void launchJob({
      project_id: projectId,
      operation: "images",
      filename: exportFilename || `${title}-images`,
      image_format: imageFormat,
      image_dpi: imageDpi,
      page_ranges: imageRanges.trim() || undefined,
    });
  };

  const handleCancelJob = async (jobId: string) => {
    try {
      const updated = await cancelJob(jobId);
      setActiveJob(updated);
      stopPolling();
      setNotice({ kind: "ok", text: "Cancellation requested. Original sources stay intact." });
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not cancel job.",
      });
    }
  };

  const handleRetryJob = () => {
    if (lastJobPayloadRef.current) {
      void launchJob(lastJobPayloadRef.current);
    }
  };

  const handleNavigate = (next: AppView) => {
    setNotice(null);
    if (next === "home" || next === "files") {
      void refreshRecentFiles();
    }
    setView(next);
  };

  // Global keyboard shortcuts (Ctrl+Z Undo, Ctrl+Y / Ctrl+Shift+Z Redo, ? Help)
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null;
      const tag = target?.tagName?.toLowerCase();
      const typing = tag === "input" || tag === "textarea" || tag === "select" || target?.isContentEditable;
      if (typing) return;

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z" && !e.shiftKey) {
        if (view === "workspace" && past.length > 0) {
          e.preventDefault();
          handleUndo();
        }
      } else if (
        (e.ctrlKey || e.metaKey) &&
        (e.key.toLowerCase() === "y" || (e.key.toLowerCase() === "z" && e.shiftKey))
      ) {
        if (view === "workspace" && future.length > 0) {
          e.preventDefault();
          handleRedo();
        }
      } else if (e.key === "?" && !e.ctrlKey && !e.metaKey && !e.altKey) {
        e.preventDefault();
        setHelpOpen((v) => !v);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [future.length, handleRedo, handleUndo, past.length, view]);

  return (
    <div className="app-root">
      <Navbar
        activeView={view}
        onNavigate={handleNavigate}
        capabilities={capabilities}
        onOpenHelp={() => setHelpOpen(true)}
      />
      <HelpModal open={helpOpen} onClose={() => setHelpOpen(false)} />

      {notice && (
        <div className={`toast-bar toast-bar--${notice.kind}`} role="status">
          <div className="toast-bar__inner">
            {notice.kind === "ok" ? <CheckCircle2 size={16} /> : <AlertCircle size={16} />}
            <span>{notice.text}</span>
            <button type="button" className="toast-bar__close" onClick={() => setNotice(null)}>
              Dismiss
            </button>
          </div>
        </div>
      )}

      <main className="app-main">
        {view === "home" && (
          <div className="page-container view-fade">
            <h1 className="hero-heading">What do you want to do?</h1>

            <UploadDropzone
              isUploading={isUploading}
              errors={uploadErrors}
              onDismissErrors={() => setUploadErrors([])}
              onFilesSelected={(files) => void handleFilesSelected(files, true)}
            />

            <QuickTools
              onSelectTool={(tool) => void handleSelectTool(tool)}
              onViewAll={() => handleNavigate("all-tools")}
            />

            <RecentFiles
              heading="Recent files"
              entries={recentFiles.slice(0, 5)}
              loading={loadingRecents}
              onOpen={(id) => void openExistingProject(id)}
              onDelete={(id) => void handleDeleteProject(id)}
            />
          </div>
        )}

        {view === "files" && (
          <div className="page-container view-fade">
            <div className="page-title-row">
              <h1 className="hero-heading">My files</h1>
              <PrimaryButton size="md" onClick={() => void handleNewProject()}>
                <FolderPlus size={16} />
                <span>New workspace</span>
              </PrimaryButton>
            </div>

            <RecentFiles
              heading="Local workspaces"
              entries={recentFiles}
              loading={loadingRecents}
              onOpen={(id) => void openExistingProject(id)}
              onDelete={(id) => void handleDeleteProject(id)}
            />
          </div>
        )}

        {view === "all-tools" && (
          <div className="view-fade">
            <AllToolsView
              onBack={() => handleNavigate("home")}
              onSelectTool={(tool) => void handleSelectTool(tool)}
            />
          </div>
        )}

        {view === "workspace" && (
          <div className="view-fade ws-wrap">
            <WorkspaceView
              title={title}
              onTitleChange={setTitle}
              onTitleBlur={() => {
                if (projectId) {
                  void persistPlan(projectId, pages, title.trim() || "Untitled Workspace").then(() =>
                    refreshRecentFiles(),
                  );
                }
              }}
              revision={revision}
              sources={sources}
              pages={pages}
              selectedId={selectedId}
              onSelect={setSelectedId}
              canUndo={past.length > 0}
              canRedo={future.length > 0}
              onUndo={handleUndo}
              onRedo={handleRedo}
              onBackHome={() => handleNavigate("home")}
              onNewProject={() => void handleNewProject()}
              onFilesSelected={(files) => void handleFilesSelected(files, false)}
              onInsertBlank={() => void handleInsertBlank()}
              onReversePages={handleReversePages}
              onDragEnd={handleDragEnd}
              onRotatePage={rotatePage}
              onDuplicatePage={duplicatePage}
              onRemovePage={removePage}
              onMovePageBy={movePageBy}
              onUpdateCrop={updateCrop}
              onUpdateCleanup={updateCleanup}
              uploadErrors={uploadErrors}
              isUploading={isUploading}
              isSaving={isSaving}
              activeTab={workspaceTab}
              onTabChange={(t) => {
                setWorkspaceTab(t);
                if (t === "ocr" && projectId) {
                  void handleRefreshClassify();
                }
              }}
              exportFilename={exportFilename}
              onExportFilenameChange={setExportFilename}
              pageSizeMode={pageSizeMode}
              onPageSizeModeChange={setPageSizeMode}
              pageNumbers={pageNumbers}
              onPageNumbersChange={setPageNumbers}
              pagesPerSheet={pagesPerSheet}
              onPagesPerSheetChange={setPagesPerSheet}
              notesMargin={notesMargin}
              onNotesMarginChange={setNotesMargin}
              onExportPdf={handleExportPdf}
              splitSections={splitSections}
              onSplitSectionsChange={setSplitSections}
              onExportSplit={handleExportSplit}
              imageFormat={imageFormat}
              onImageFormatChange={setImageFormat}
              imageDpi={imageDpi}
              onImageDpiChange={setImageDpi}
              imageRanges={imageRanges}
              onImageRangesChange={setImageRanges}
              onExportImages={handleExportImages}
              presets={presets}
              onApplyPreset={handleApplyPreset}
              targetBytes={targetBytes}
              onTargetBytesChange={setTargetBytes}
              strictUnderLimit={strictUnderLimit}
              onStrictUnderLimitChange={setStrictUnderLimit}
              checkResult={checkResult}
              onRunCheck={() => void handleRunCheck()}
              onCompressPdf={handleCompressPdf}
              courseCode={courseCode}
              rollNo={rollNo}
              assignmentName={assignmentName}
              onCourseChange={setCourseCode}
              onRollChange={setRollNo}
              onAssignmentChange={setAssignmentName}
              onApplySafeName={handleApplySafeName}
              projectId={projectId}
              classifyResult={classifyResult}
              onRefreshClassify={() => void handleRefreshClassify()}
              searchQuery={searchQuery}
              onSearchQueryChange={setSearchQuery}
              searchResult={searchResult}
              onRunSearch={() => void handleRunSearch()}
              onRunOcr={handleRunOcr}
              activeJob={activeJob}
              onCancelJob={(id) => void handleCancelJob(id)}
              onRetryJob={handleRetryJob}
            />
          </div>
        )}
      </main>
    </div>
  );
}
