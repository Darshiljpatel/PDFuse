"""Pydantic request/response schemas aligned with StudyPDF/PDFuse spec section 08."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


class CropBox(BaseModel):
    top: float = Field(default=0.0, ge=0.0, le=0.45)
    right: float = Field(default=0.0, ge=0.0, le=0.45)
    bottom: float = Field(default=0.0, ge=0.0, le=0.45)
    left: float = Field(default=0.0, ge=0.0, le=0.45)


class CleanupOptions(BaseModel):
    grayscale: bool = False
    contrast: float = Field(default=1.0, ge=0.6, le=2.2)
    shadow_reduction: float = Field(default=0.0, ge=0.0, le=1.0)


class PlacedPageIn(BaseModel):
    instance_id: str = Field(min_length=1, max_length=64)
    source_id: str = Field(min_length=1, max_length=64)
    source_page_index: int = Field(ge=0)
    rotation: int = Field(default=0)
    crop: CropBox = Field(default_factory=CropBox)
    cleanup: CleanupOptions = Field(default_factory=CleanupOptions)

    @field_validator("rotation")
    @classmethod
    def check_rotation(cls, v: int) -> int:
        if v % 90 != 0:
            raise ValueError("rotation must be a multiple of 90 degrees")
        return v % 360


class PlacedPageOut(BaseModel):
    instance_id: str
    source_id: str
    source_display_name: str
    source_detected_type: str
    source_page_index: int  # 0-based internal
    display_page_number: int  # 1-based user-facing original page
    position: int  # 0-based order in assembled plan
    rotation: int
    crop: CropBox = Field(default_factory=CropBox)
    cleanup: CleanupOptions = Field(default_factory=CleanupOptions)
    has_text: bool = False
    width_pt: float = 0.0
    height_pt: float = 0.0


class SourceOut(BaseModel):
    id: str
    project_id: str
    display_name: str
    detected_type: str
    mime_type: str
    byte_count: int
    page_count: int
    sha256: str
    has_text: bool
    warnings: list[str] = Field(default_factory=list)
    created_at: str


class SourceUploadError(BaseModel):
    display_name: str
    error: str


class SourceUploadResponse(BaseModel):
    sources: list[SourceOut]
    added_pages: list[PlacedPageOut]
    errors: list[SourceUploadError]
    project_revision: int


class ProjectCreate(BaseModel):
    title: str = Field(default="Untitled Workspace", min_length=1, max_length=120)


class ProjectUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=120)
    expected_revision: int = Field(ge=1)
    pages: list[PlacedPageIn]


class ProjectSummary(BaseModel):
    id: str
    title: str
    revision: int
    source_count: int
    page_count: int
    created_at: str
    updated_at: str


class ProjectDetail(BaseModel):
    id: str
    title: str
    revision: int
    created_at: str
    updated_at: str
    sources: list[SourceOut]
    pages: list[PlacedPageOut]


class PageNumbersOptions(BaseModel):
    enabled: bool = False
    position: Literal["bottom-center", "bottom-right", "bottom-left"] = "bottom-center"
    format: Literal["number", "page_of_total", "page_label"] = "page_of_total"
    start_number: int = Field(default=1, ge=1, le=9999)
    skip_first: bool = False


class SplitSectionIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    ranges: str = Field(min_length=1, max_length=200)


class JobCreate(BaseModel):
    project_id: str = Field(min_length=1, max_length=64)
    revision: int = Field(ge=1)
    request_id: str = Field(min_length=1, max_length=128)
    operation: Literal["export", "split", "images", "nup", "compress", "ocr"] = "export"
    filename: Optional[str] = Field(default="pdfuse-export", max_length=160)
    page_size: Literal["a4", "preserve"] = "a4"
    # Step 2 options
    page_numbers: Optional[PageNumbersOptions] = None
    pages_per_sheet: Literal[1, 2, 4, 6] = 1
    notes_margin: bool = False
    split_sections: Optional[list[SplitSectionIn]] = None
    image_format: Literal["png", "jpg"] = "png"
    image_dpi: int = Field(default=150, ge=72, le=300)
    page_ranges: Optional[str] = Field(default=None, max_length=200)
    # Step 3 compression options (decimal bytes: 2 MB = 2,000,000)
    target_bytes: int = Field(default=2_000_000, ge=10_000, le=500_000_000)
    strict_under_limit: bool = True
    # Step 4 OCR options
    ocr_languages: Optional[list[str]] = None
    ocr_deskew: bool = True


class OutputInfo(BaseModel):
    id: str
    filename: str
    mime_type: str
    byte_count: int
    page_count: int
    has_searchable_text: bool
    verified: bool
    sha256: str
    download_url: str
    meta: dict = Field(default_factory=dict)


class SubmissionCheckRequest(BaseModel):
    max_bytes: Optional[int] = Field(default=2_000_000, ge=10_000)
    strict_under_limit: bool = True
    min_pages: Optional[int] = Field(default=None, ge=1)
    max_pages: Optional[int] = Field(default=None, ge=1)
    last_export_bytes: Optional[int] = Field(default=None, ge=0)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)


class PresetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    config: dict = Field(default_factory=dict)


class JobOut(BaseModel):
    id: str
    project_id: str
    project_revision: int
    request_id: str
    operation: str
    status: Literal["queued", "running", "completed", "failed", "cancelled"]
    progress: int
    warnings: list[str] = Field(default_factory=list)
    error: Optional[str] = None
    output: Optional[OutputInfo] = None
    created_at: str
    updated_at: str
