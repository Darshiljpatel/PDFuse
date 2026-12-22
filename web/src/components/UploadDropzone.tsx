import { useRef, useState } from "react";
import { AlertCircle } from "lucide-react";
import type { UploadError } from "../types";
import { DocumentIllustration } from "./DocumentIllustration";
import { PrimaryButton } from "./PrimaryButton";

interface UploadDropzoneProps {
  isUploading: boolean;
  errors: UploadError[];
  onDismissErrors: () => void;
  onFilesSelected: (files: FileList | File[]) => void;
}

export function UploadDropzone({
  isUploading,
  errors,
  onDismissErrors,
  onFilesSelected,
}: UploadDropzoneProps) {
  const [dragActive, setDragActive] = useState(false);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const openPicker = () => {
    if (!isUploading) {
      inputRef.current?.click();
    }
  };

  return (
    <div className="upload-section">
      <div
        className={`upload-dropzone ${dragActive ? "is-drag-active" : ""}`}
        role="region"
        aria-label="File upload drop zone"
        onDragOver={(e) => {
          e.preventDefault();
          if (!dragActive) setDragActive(true);
        }}
        onDragLeave={(e) => {
          if (e.currentTarget === e.target || !e.currentTarget.contains(e.relatedTarget as Node)) {
            setDragActive(false);
          }
        }}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          if (e.dataTransfer.files?.length) {
            onFilesSelected(e.dataTransfer.files);
          }
        }}
      >
        <input
          ref={inputRef}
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

        <div className="upload-dropzone__left">
          <DocumentIllustration />
          <div className="upload-dropzone__copy">
            <h2 className="upload-dropzone__title">
              {isUploading ? "Importing files…" : "Drop your files here"}
            </h2>
            <p className="upload-dropzone__subtitle">
              PDF, JPG, PNG or WebP
            </p>
          </div>
        </div>

        <PrimaryButton
          size="lg"
          onClick={openPicker}
          disabled={isUploading}
          className="upload-dropzone__cta"
        >
          {isUploading ? "Importing…" : "Choose files"}
        </PrimaryButton>
      </div>

      {errors.length > 0 && (
        <div className="inline-alert inline-alert--error" role="alert">
          <AlertCircle size={17} />
          <div className="inline-alert__body">
            <strong>Some files could not be imported:</strong>{" "}
            {errors.map((e) => `${e.display_name} (${e.error})`).join(" · ")}
          </div>
          <button type="button" className="inline-alert__close" onClick={onDismissErrors}>
            Dismiss
          </button>
        </div>
      )}
    </div>
  );
}
